"""
歌曲识别模块
支持 ACRCloud API 进行听歌识曲
"""
import hashlib
import hmac
import time
import base64
import json
import logging
import numpy as np
from typing import Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SongInfo:
    """歌曲信息"""
    title: str = ""         # 歌名
    artist: str = ""        # 歌手
    album: str = ""         # 专辑
    score: float = 0.0      # 匹配置信度
    raw: dict = None        # API 原始返回

    def __str__(self):
        if self.artist:
            return f"《{self.title}》- {self.artist}"
        return f"《{self.title}》"

    def __eq__(self, other):
        if not isinstance(other, SongInfo):
            return False
        return self.title == other.title and self.artist == other.artist


class ACRCloudRecognizer:
    """
    ACRCloud 听歌识曲
    注册: https://www.acrcloud.com/ (免费额度够用)
    """

    def __init__(self, host: str, access_key: str, access_secret: str,
                 cooldown: int = 15, max_retries: int = 3):
        self.host = host
        self.access_key = access_key
        self.access_secret = access_secret
        self._last_result: Optional[SongInfo] = None
        self._last_time: float = 0
        self._cooldown = cooldown
        self._max_retries = max_retries

        # 缓存最近识别的歌曲，避免重复识别
        self._song_cache: dict[str, SongInfo] = {}
        self._cache_max_size = 100

        # 统计
        self._total_queries = 0
        self._successful_queries = 0
        self._failed_queries = 0

    def recognize(self, audio: np.ndarray, sample_rate: int = 16000) -> Optional[SongInfo]:
        """
        识别音频中的歌曲
        audio: float32 归一化音频（建议 5-10 秒）
        返回: SongInfo 或 None
        """
        if not self.host or not self.access_key:
            logger.debug("ACRCloud 未配置，跳过歌曲识别")
            return None

        # 冷却检查
        now = time.time()
        if now - self._last_time < self._cooldown:
            return self._last_result

        self._total_queries += 1

        try:
            # 转换为 int16 PCM
            audio_int16 = (audio * 32768).astype(np.int16)
            audio_bytes = audio_int16.tobytes()

            # 重试机制
            result = None
            for attempt in range(self._max_retries):
                try:
                    result = self._query_api(audio_bytes, sample_rate)
                    break
                except Exception as e:
                    if attempt < self._max_retries - 1:
                        logger.warning(f"歌曲识别重试 {attempt + 1}/{self._max_retries}: {e}")
                        time.sleep(1)
                    else:
                        raise

            self._last_time = now

            if result:
                self._last_result = result
                self._successful_queries += 1
                # 缓存结果
                cache_key = f"{result.title}_{result.artist}"
                self._song_cache[cache_key] = result
                # 清理过期缓存
                if len(self._song_cache) > self._cache_max_size:
                    oldest_key = next(iter(self._song_cache))
                    del self._song_cache[oldest_key]
                logger.info(f"识别到歌曲: {result}")
            else:
                self._last_result = None

            return self._last_result

        except Exception as e:
            self._failed_queries += 1
            logger.error(f"歌曲识别失败: {e}")
            return None

    def get_stats(self) -> dict:
        """获取识别统计"""
        return {
            "total_queries": self._total_queries,
            "successful_queries": self._successful_queries,
            "failed_queries": self._failed_queries,
            "success_rate": self._successful_queries / max(1, self._total_queries),
            "cache_size": len(self._song_cache),
        }

    def _query_api(self, audio_data: bytes, sample_rate: int) -> Optional[SongInfo]:
        """调用 ACRCloud API"""
        import http.client
        import urllib.parse

        # 构建签名
        http_method = "POST"
        http_uri = "/v1/identify"
        data_type = "audio"
        signature_version = "1"
        timestamp = str(int(time.time()))

        string_to_sign = (http_method + "\n"
                          + http_uri + "\n"
                          + self.access_key + "\n"
                          + data_type + "\n"
                          + signature_version + "\n"
                          + timestamp)

        sign = base64.b64encode(
            hmac.new(
                self.access_secret.encode("ascii"),
                string_to_sign.encode("ascii"),
                digestmod=hashlib.sha1
            ).digest()
        ).decode("ascii")

        # 构建 multipart 请求
        boundary = "----HermesBoundary"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="sample_bytes"\r\n\r\n'
            f"{len(audio_data)}\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="sample"; filename="audio.raw"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n"
        ).encode() + audio_data + (
            f"\r\n--{boundary}\r\n"
            f'Content-Disposition: form-data; name="access_key"\r\n\r\n'
            f"{self.access_key}\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="data_type"\r\n\r\n'
            f"audio\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="signature_version"\r\n\r\n'
            f"1\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="signature"\r\n\r\n'
            f"{sign}\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="timestamp"\r\n\r\n'
            f"{timestamp}\r\n"
            f"--{boundary}--\r\n"
        ).encode()

        # 发送请求
        conn = http.client.HTTPSConnection(self.host, timeout=10)
        conn.request(
            "POST", "/v1/identify",
            body=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
        )
        response = conn.getresponse()
        resp_data = response.read().decode("utf-8")
        conn.close()

        return self._parse_response(resp_data)

    def _parse_response(self, resp: str) -> Optional[SongInfo]:
        """解析 ACRCloud 返回"""
        try:
            data = json.loads(resp)
            status = data.get("status", {})
            if status.get("code") != 0:
                logger.debug(f"ACRCloud 未匹配: {status.get('msg', 'unknown')}")
                return None

            metadata = data.get("metadata", {})
            music = metadata.get("music", [])
            if not music:
                return None

            best = music[0]
            return SongInfo(
                title=best.get("title", "未知"),
                artist=", ".join(a.get("name", "") for a in best.get("artists", [])),
                album=best.get("album", {}).get("name", ""),
                score=best.get("score", 0),
                raw=best,
            )
        except Exception as e:
            logger.error(f"解析 ACRCloud 响应失败: {e}")
            return None


class MockSongRecognizer:
    """
    模拟歌曲识别（用于测试）
    可加载本地歌曲库做简单匹配
    """

    def __init__(self):
        self.song_db: dict[str, SongInfo] = {}
        self._last_result: Optional[SongInfo] = None
        self._last_time: float = 0
        self._cooldown = 15

    def add_song(self, fingerprint: str, info: SongInfo):
        """添加歌曲到本地库"""
        self.song_db[fingerprint] = info

    def recognize(self, audio: np.ndarray, sample_rate: int = 16000) -> Optional[SongInfo]:
        """模拟识别（始终返回 None，除非手动添加匹配）"""
        now = time.time()
        if now - self._last_time < self._cooldown:
            return self._last_result
        self._last_time = now
        return None


def create_recognizer(mode: str = "acrcloud", **kwargs):
    """
    工厂函数：创建歌曲识别器
    mode: "acrcloud" 或 "mock"
    """
    if mode == "acrcloud":
        return ACRCloudRecognizer(**kwargs)
    return MockSongRecognizer()
