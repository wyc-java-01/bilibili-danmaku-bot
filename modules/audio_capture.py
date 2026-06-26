"""
B站直播间直播流音频/视频捕获模块
使用 FFmpeg 从直播流中提取实时音频和视频
"""
import subprocess
import threading
import numpy as np
import logging
import time
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class AudioCapture:
    """从直播流中实时捕获音频"""

    def __init__(self, stream_url: str, sample_rate: int = 16000, channels: int = 1):
        self.stream_url = stream_url
        self.sample_rate = sample_rate
        self.channels = channels
        self.process: Optional[subprocess.Popen] = None
        self._running = False
        self._callbacks: list[Callable] = []
        self._thread: Optional[threading.Thread] = None

        # 每帧大小：1秒的样本数
        self.frame_size = sample_rate * channels  # 16000 samples = 1 second

    def add_callback(self, callback: Callable[[np.ndarray, float], None]):
        """
        注册音频回调
        callback(audio_data: np.ndarray, timestamp: float) -> None
        audio_data: float32, shape=(samples,)
        """
        self._callbacks.append(callback)

    def start(self):
        """启动音频捕获"""
        if self._running:
            logger.warning("音频捕获已在运行")
            return

        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        logger.info(f"音频捕获已启动: {self.stream_url}")

    def stop(self):
        """停止音频捕获"""
        self._running = False
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=5)
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("音频捕获已停止")

    def _start_ffmpeg(self) -> subprocess.Popen:
        """启动 FFmpeg 进程"""
        cmd = [
            "ffmpeg",
            "-i", self.stream_url,
            "-vn",                              # 不要视频
            "-acodec", "pcm_s16le",             # PCM 16bit
            "-ar", str(self.sample_rate),        # 采样率
            "-ac", str(self.channels),           # 声道数
            "-f", "s16le",                       # 原始 PCM
            "-loglevel", "error",                # 静默输出
            "pipe:1",                            # 输出到 stdout
        ]
        return subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=self.frame_size * 2 * 4,  # 缓冲4帧
        )

    def _capture_loop(self):
        """音频捕获主循环"""
        retry_count = 0
        max_retries = 5

        while self._running:
            try:
                logger.info("正在连接直播流...")
                self.process = self._start_ffmpeg()
                retry_count = 0
                logger.info("直播流连接成功")

                bytes_per_sample = 2  # 16bit = 2 bytes
                frame_bytes = self.frame_size * bytes_per_sample

                while self._running:
                    raw = self.process.stdout.read(frame_bytes)
                    if not raw or len(raw) < frame_bytes:
                        logger.warning("直播流读取结束或数据不足")
                        break

                    # 转换为 float32 归一化
                    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                    timestamp = time.time()

                    for callback in self._callbacks:
                        try:
                            callback(audio, timestamp)
                        except Exception as e:
                            logger.error(f"音频回调出错: {e}")

            except Exception as e:
                logger.error(f"音频捕获异常: {e}")
                retry_count += 1
                if retry_count >= max_retries:
                    logger.error(f"重试次数耗尽，停止捕获")
                    break
                wait = min(retry_count * 5, 30)
                logger.info(f"将在 {wait}s 后重连...")
                time.sleep(wait)
            finally:
                if self.process:
                    self.process.terminate()
                    self.process = None


class AudioVideoCapture:
    """
    音视频同步捕获
    同时从直播流中提取音频和视频帧
    """

    def __init__(self, stream_url: str,
                 sample_rate: int = 16000,
                 channels: int = 1,
                 video_fps: int = 10,
                 video_width: int = 640,
                 video_height: int = 360):
        """
        初始化音视频捕获

        Args:
            stream_url: 直播流URL
            sample_rate: 音频采样率
            channels: 音频声道数
            video_fps: 视频帧率
            video_width: 视频宽度
            video_height: 视频高度
        """
        self.stream_url = stream_url
        self.sample_rate = sample_rate
        self.channels = channels
        self.video_fps = video_fps
        self.video_width = video_width
        self.video_height = video_height

        self.process: Optional[subprocess.Popen] = None
        self._running = False
        self._audio_thread: Optional[threading.Thread] = None
        self._video_thread: Optional[threading.Thread] = None

        # 回调
        self._audio_callbacks: list[Callable] = []
        self._video_callbacks: list[Callable] = []

        # 每帧大小：1秒的样本数
        self.frame_size = sample_rate * channels

        # 视频帧大小
        self.video_frame_size = video_width * video_height * 3  # BGR24

    def add_audio_callback(self, callback: Callable[[np.ndarray, float], None]):
        """注册音频回调"""
        self._audio_callbacks.append(callback)

    def add_video_callback(self, callback: Callable[[np.ndarray, float], None]):
        """注册视频回调"""
        self._video_callbacks.append(callback)

    def start(self):
        """启动音视频捕获"""
        if self._running:
            logger.warning("音视频捕获已在运行")
            return

        self._running = True

        # 启动FFmpeg进程
        self._start_ffmpeg_av()

        # 启动音频读取线程
        self._audio_thread = threading.Thread(target=self._audio_loop, daemon=True)
        self._audio_thread.start()

        # 启动视频读取线程
        self._video_thread = threading.Thread(target=self._video_loop, daemon=True)
        self._video_thread.start()

        logger.info(f"音视频捕获已启动: fps={self.video_fps}")

    def stop(self):
        """停止音视频捕获"""
        self._running = False

        if self._audio_thread:
            self._audio_thread.join(timeout=5)
        if self._video_thread:
            self._video_thread.join(timeout=5)
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=5)

        logger.info("音视频捕获已停止")

    def _start_ffmpeg_av(self):
        """启动FFmpeg进程（同时提取音视频）"""
        cmd = [
            "ffmpeg",
            "-i", self.stream_url,
            # 音频输出
            "-map", "0:a",
            "-acodec", "pcm_s16le",
            "-ar", str(self.sample_rate),
            "-ac", str(self.channels),
            "-f", "s16le",
            "pipe:1",
            # 视频输出
            "-map", "0:v",
            "-vf", f"fps={self.video_fps},scale={self.video_width}:{self.video_height}",
            "-f", "rawvideo",
            "-pix_fmt", "bgr24",
            "-loglevel", "error",
            "pipe:2",
        ]

        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=max(self.frame_size * 2, self.video_frame_size) * 4,
        )

    def _audio_loop(self):
        """音频读取循环"""
        bytes_per_sample = 2
        frame_bytes = self.frame_size * bytes_per_sample

        while self._running:
            try:
                if not self.process:
                    time.sleep(0.1)
                    continue

                raw = self.process.stdout.read(frame_bytes)
                if not raw or len(raw) < frame_bytes:
                    if self._running:
                        logger.warning("音频流结束")
                    break

                audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                timestamp = time.time()

                for callback in self._audio_callbacks:
                    try:
                        callback(audio, timestamp)
                    except Exception as e:
                        logger.error(f"音频回调出错: {e}")

            except Exception as e:
                if self._running:
                    logger.error(f"音频读取异常: {e}")
                break

    def _video_loop(self):
        """视频读取循环"""
        while self._running:
            try:
                if not self.process:
                    time.sleep(0.1)
                    continue

                raw = self.process.stderr.read(self.video_frame_size)
                if not raw or len(raw) < self.video_frame_size:
                    if self._running:
                        logger.warning("视频流结束")
                    break

                frame = np.frombuffer(raw, dtype=np.uint8).reshape(
                    (self.video_height, self.video_width, 3)
                )
                timestamp = time.time()

                for callback in self._video_callbacks:
                    try:
                        callback(frame, timestamp)
                    except Exception as e:
                        logger.error(f"视频回调出错: {e}")

            except Exception as e:
                if self._running:
                    logger.error(f"视频读取异常: {e}")
                break

    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "running": self._running,
            "stream_url": self.stream_url[:50] + "..." if len(self.stream_url) > 50 else self.stream_url,
            "audio_sample_rate": self.sample_rate,
            "video_fps": self.video_fps,
            "video_resolution": f"{self.video_width}x{self.video_height}",
        }


class AudioBuffer:
    """音频缓冲区，用于累积多帧音频进行分析"""

    def __init__(self, buffer_seconds: float = 3.0, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.buffer_size = int(buffer_seconds * sample_rate)
        self.buffer = np.zeros(self.buffer_size, dtype=np.float32)
        self.lock = threading.Lock()

    def push(self, audio: np.ndarray):
        """推入一帧音频，滑动窗口更新"""
        with self.lock:
            n = len(audio)
            if n >= self.buffer_size:
                self.buffer[:] = audio[-self.buffer_size:]
            else:
                self.buffer = np.roll(self.buffer, -n)
                self.buffer[-n:] = audio

    def get(self) -> np.ndarray:
        """获取当前缓冲区内容"""
        with self.lock:
            return self.buffer.copy()

    def energy(self) -> float:
        """计算当前缓冲区的RMS能量"""
        with self.lock:
            return float(np.sqrt(np.mean(self.buffer ** 2)) * 32768)
