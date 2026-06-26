"""
B站直播间连接模块
- 获取直播流地址
- 连接弹幕 WebSocket
- 发送弹幕
"""
import asyncio
import logging
import subprocess
import json
import re
from typing import Optional, Callable

logger = logging.getLogger(__name__)


class BiliLiveConnector:
    """
    B站直播间连接器
    使用 bilibili-api-python 库
    """

    def __init__(self, room_id: int, sessdata: str = "", bili_jct: str = "", buvid3: str = ""):
        self.room_id = room_id
        self.sessdata = sessdata
        self.bili_jct = bili_jct
        self.buvid3 = buvid3
        self._credential = None
        self._room = None
        self._live_room = None
        self._danmaku_callbacks: list[Callable] = []
        self._connected = False

    def _init_modules(self):
        """延迟导入 bilibili-api"""
        try:
            from bilibili_api import live, Credential
            if self.sessdata and self.bili_jct:
                self._credential = Credential(
                    sessdata=self.sessdata,
                    bili_jct=self.bili_jct,
                    buvid3=self.buvid3
                )
            self._room = live.LiveDanmaku(self.room_id, credential=self._credential)
            self._live_room = live.LiveRoom(self.room_id, credential=self._credential)
            return True
        except ImportError:
            logger.error("请安装 bilibili-api-python: pip install bilibili-api-python")
            return False

    async def connect(self):
        """连接直播间弹幕"""
        if not self._init_modules():
            return False

        @self._room.on("DANMU_MSG")
        async def on_danmaku(event):
            try:
                info = event.get("data", {}).get("info", [])
                if len(info) >= 2:
                    user = info[0][15].get("user", {}).get("uname", "unknown") if len(info[0]) > 15 else "?"
                    text = info[1] if len(info) > 1 else ""
                    for cb in self._danmaku_callbacks:
                        await cb(user, text)
            except Exception as e:
                logger.debug(f"弹幕解析异常: {e}")

        try:
            await self._room.connect()
            self._connected = True
            logger.info(f"已连接到直播间 {self.room_id}")
            return True
        except Exception as e:
            logger.error(f"连接直播间失败: {e}")
            return False

    async def disconnect(self):
        """断开连接"""
        if self._room:
            await self._room.disconnect()
            self._connected = False

    def on_danmaku(self, callback: Callable):
        """注册弹幕回调"""
        self._danmaku_callbacks.append(callback)

    async def send_danmaku(self, text: str) -> bool:
        """发送弹幕"""
        if not self._live_room or not self._credential:
            logger.warning("未登录或未连接，无法发送弹幕")
            return False
        try:
            await self._live_room.send_danmaku(text)
            logger.info(f"[发送弹幕] {text}")
            return True
        except Exception as e:
            logger.error(f"发送弹幕失败: {e}")
            return False

    def get_stream_url_ffmpeg(self) -> Optional[str]:
        """
        通过 FFmpeg 获取直播流地址（备选方案）
        使用 bilibili-api 优先
        """
        try:
            from bilibili_api import live
            room = live.LiveRoom(self.room_id)
            info = asyncio.get_event_loop().run_until_complete(room.get_playurl())
            if info:
                streams = info.get("durl", [])
                if streams:
                    return streams[0].get("url")
        except Exception as e:
            logger.warning(f"获取直播流地址失败: {e}")
        return None


class SimpleStreamUrlGetter:
    """
    简易直播流地址获取
    不依赖 bilibili-api，使用 requests 直接请求
    """

    @staticmethod
    def get_stream_url(room_id: int) -> Optional[str]:
        """通过 B站 API 获取直播流地址"""
        try:
            import requests
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": f"https://live.bilibili.com/{room_id}",
            }

            # 获取真实房间号
            info_url = f"https://api.live.bilibili.com/room/v1/Room/get_info?room_id={room_id}"
            resp = requests.get(info_url, headers=headers, timeout=10)
            data = resp.json()
            real_room_id = data.get("data", {}).get("room_id", room_id)

            # 获取播放地址
            play_url = f"https://api.live.bilibili.com/room/v1/Room/playUrl?cid={real_room_id}&quality=0&platform=web"
            resp = requests.get(play_url, headers=headers, timeout=10)
            data = resp.json()
            durl = data.get("data", {}).get("durl", [])
            if durl:
                stream_url = durl[0].get("url", "")
                logger.info(f"获取到直播流地址: {stream_url[:80]}...")
                return stream_url

        except Exception as e:
            logger.error(f"获取直播流地址失败: {e}")

        return None

    @staticmethod
    def is_live(room_id: int) -> bool:
        """检查是否在直播"""
        try:
            import requests
            url = f"https://api.live.bilibili.com/room/v1/Room/get_info?room_id={room_id}"
            resp = requests.get(url, timeout=10)
            data = resp.json()
            status = data.get("data", {}).get("live_status", 0)
            return status == 1
        except Exception:
            return False
