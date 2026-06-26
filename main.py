"""
B站直播间弹幕AI机器人 - 主入口
"""
import asyncio
import logging
import signal
import sys
import time
import argparse

from config.settings import *
from config.settings import validate_config, get_acrcloud_config, is_acrcloud_configured
from modules.audio_capture import AudioCapture, AudioBuffer, AudioVideoCapture
from modules.scene_detector import create_detector, SceneResult
from modules.song_recognizer import create_recognizer, SongInfo
from modules.danmaku_engine import DanmakuEngine
from modules.live_connector import BiliLiveConnector, SimpleStreamUrlGetter

# ==================== 日志配置 ====================
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("bot")


class DanmakuBot:
    """弹幕AI机器人主类"""

    def __init__(self, room_id: int, stream_url: str = ""):
        self.room_id = room_id
        self.stream_url = stream_url
        self._running = False

        # 验证配置
        is_valid, warnings, errors = validate_config()
        for w in warnings:
            logger.warning(f"⚠️  {w}")
        for e in errors:
            logger.error(f"❌ {e}")
        if not is_valid:
            raise RuntimeError("配置验证失败，请修复错误后重试")

        # 初始化各模块
        self.connector = BiliLiveConnector(
            room_id=room_id,
            sessdata=SESSDATA,
            bili_jct=BILI_JCT,
            buvid3=BUVID3,
        )
        self.audio_capture: AudioCapture = None
        self.audio_buffer = AudioBuffer(buffer_seconds=3.0, sample_rate=AUDIO_SAMPLE_RATE)

        # 场景检测器（支持AI模式）
        if VIDEO_ANALYSIS_ENABLED:
            try:
                self.scene_detector = create_detector("yamnet")
                logger.info("✅ 使用 YAMNet AI 场景检测器")
            except Exception as e:
                logger.warning(f"YAMNet 加载失败，回退到简易模式: {e}")
                self.scene_detector = create_detector("simple",
                    energy_threshold=ENERGY_THRESHOLD,
                    singing_threshold=SINGING_THRESHOLD,
                    instrument_threshold=INSTRUMENT_THRESHOLD,
                )
        else:
            self.scene_detector = create_detector("simple",
                energy_threshold=ENERGY_THRESHOLD,
                singing_threshold=SINGING_THRESHOLD,
                instrument_threshold=INSTRUMENT_THRESHOLD,
            )

        # 歌曲识别器（自动检测ACRCloud配置）
        if is_acrcloud_configured():
            config = get_acrcloud_config()
            self.song_recognizer = create_recognizer("acrcloud", **config)
            logger.info("✅ ACRCloud 歌曲识别已启用")
        else:
            self.song_recognizer = create_recognizer("mock")
            logger.info("ℹ️  歌曲识别未配置（使用Mock模式）")

        # 视频分析器（可选）
        self.video_analyzer = None
        if VIDEO_ANALYSIS_ENABLED:
            try:
                from modules.video_analyzer import VideoAnalyzer
                self.video_analyzer = VideoAnalyzer(
                    model_complexity=VIDEO_MODEL_COMPLEXITY
                )
                logger.info("✅ 视频姿态分析已启用")
            except Exception as e:
                logger.warning(f"视频分析模块加载失败: {e}")

        # 视频捕获
        self.video_capture = None
        self._last_pose = None
        self._video_capture_mode = VIDEO_CAPTURE_MODE

        self.danmaku_engine = DanmakuEngine(
            cooldown=DANMAKU_COOLDOWN,
            max_length=DANMAKU_MAX_LENGTH,
            enabled=SEND_ENABLED,
        )

        # 设置弹幕发送回调
        self.danmaku_engine.set_send_callback(self._send_danmaku_sync)

        # 统计
        self._frame_count = 0
        self._last_stats_time = 0

    def _send_danmaku_sync(self, text: str):
        """同步方式发送弹幕（在回调中使用）"""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # 如果事件循环已在运行，创建任务
                asyncio.ensure_future(self.connector.send_danmaku(text))
            else:
                loop.run_until_complete(self.connector.send_danmaku(text))
        except Exception as e:
            logger.error(f"发送弹幕异常: {e}")

    def _on_video_frame(self, frame, timestamp):
        """视频帧回调"""
        if not self.video_analyzer:
            return

        try:
            # 分析姿态
            pose_result = self.video_analyzer.analyze_frame(frame)
            self._last_pose = pose_result

            # 记录姿态变化
            if pose_result.action.value != "unknown":
                logger.debug(f"🎥 姿态: {pose_result}")

        except Exception as e:
            logger.debug(f"视频分析错误: {e}")

    def _on_audio_frame(self, audio, timestamp):
        """音频帧回调"""
        # 更新缓冲区
        self.audio_buffer.push(audio)
        self._frame_count += 1

        # 计算能量
        energy = self.audio_buffer.energy()

        # 静音跳过
        if energy < ENERGY_THRESHOLD:
            return

        # 场景检测
        scene_result = self.scene_detector.detect(audio, energy)

        # 仅在有活动声音时尝试歌曲识别
        song_info = None
        if scene_result.scene in ("singing", "music") and energy > 500:
            buffer_audio = self.audio_buffer.get()
            song_info = self.song_recognizer.recognize(buffer_audio, AUDIO_SAMPLE_RATE)

        # 获取姿态信息
        pose_action = None
        if self._last_pose and self._last_pose.action.value != "unknown":
            pose_action = self._last_pose.action.value

        # 弹幕决策（传递姿态信息）
        message = self.danmaku_engine.process(scene_result, song_info, pose_action)

        # 输出日志
        if message:
            logger.info(f"🎵 {scene_result} → 弹幕: {message.text}")
        elif scene_result.scene not in ("silence",):
            logger.debug(f"📊 {scene_result}")

        # 定期输出统计
        if timestamp - self._last_stats_time > 30:
            self._print_stats()
            self._last_stats_time = timestamp

    def _print_stats(self):
        """输出运行统计"""
        status = self.danmaku_engine.get_status()
        logger.info(
            f"📈 统计: 帧数={self._frame_count} | "
            f"场景={status['last_scene']} | "
            f"歌曲={status['last_song'] or '无'} | "
            f"冷却={status['cooldown_remaining']:.1f}s"
        )

    def get_stream_url(self) -> str:
        """获取直播流地址"""
        if self.stream_url:
            return self.stream_url

        logger.info(f"正在获取直播间 {self.room_id} 的直播流地址...")
        url = SimpleStreamUrlGetter.get_stream_url(self.room_id)
        if url:
            return url

        # 尝试 bilibili-api
        url = self.connector.get_stream_url_ffmpeg()
        if url:
            return url

        raise RuntimeError(f"无法获取直播流地址，请检查房间号 {self.room_id} 是否正确")

    def run(self):
        """启动机器人"""
        logger.info("=" * 50)
        logger.info("🤖 B站直播间弹幕AI机器人")
        logger.info(f"   直播间: {self.room_id}")
        logger.info(f"   发送弹幕: {'开启' if SEND_ENABLED else '关闭（调试模式）'}")
        logger.info(f"   视频捕获: {self._video_capture_mode}")
        logger.info("=" * 50)

        # 获取直播流地址
        try:
            stream_url = self.get_stream_url()
            logger.info(f"直播流: {stream_url[:80]}...")
        except RuntimeError as e:
            logger.error(str(e))
            logger.info("提示: 可以在 config/settings.py 中手动设置 STREAM_URL")
            return

        # 根据模式启动捕获
        if self._video_capture_mode == "ffmpeg" and FFMPEG_VIDEO_ENABLED:
            # FFmpeg模式：同时捕获音视频
            self._start_av_capture(stream_url)
        else:
            # 屏幕捕获模式或仅音频模式
            self._start_audio_capture(stream_url)
            if VIDEO_ANALYSIS_ENABLED and self._video_capture_mode == "screen":
                self._start_screen_capture()

        logger.info("✅ 机器人已启动，按 Ctrl+C 停止")
        logger.info("-" * 50)

        self._running = True
        self._last_stats_time = time.time()

        try:
            while self._running:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("\n收到停止信号...")
        finally:
            self.stop()

    def _start_audio_capture(self, stream_url: str):
        """启动音频捕获"""
        self.audio_capture = AudioCapture(
            stream_url=stream_url,
            sample_rate=AUDIO_SAMPLE_RATE,
            channels=AUDIO_CHANNELS,
        )
        self.audio_capture.add_callback(self._on_audio_frame)
        self.audio_capture.start()

    def _start_av_capture(self, stream_url: str):
        """启动音视频同步捕获"""
        self.av_capture = AudioVideoCapture(
            stream_url=stream_url,
            sample_rate=AUDIO_SAMPLE_RATE,
            channels=AUDIO_CHANNELS,
            video_fps=VIDEO_FPS,
            video_width=FFMPEG_VIDEO_WIDTH,
            video_height=FFMPEG_VIDEO_HEIGHT,
        )
        self.av_capture.add_audio_callback(self._on_audio_frame)
        self.av_capture.add_video_callback(self._on_video_frame)
        self.av_capture.start()
        logger.info("✅ 音视频同步捕获已启动")

    def _start_screen_capture(self):
        """启动屏幕捕获"""
        try:
            from modules.screen_capture import ScreenCapture, ScreenRegion, find_window_by_title, load_region

            self.video_capture = ScreenCapture(fps=VIDEO_FPS)

            # 尝试加载保存的区域配置
            region = None
            if SCREEN_REGION_FILE:
                region = load_region(SCREEN_REGION_FILE)

            # 如果没有保存的配置，尝试自动查找窗口
            if not region and SCREEN_AUTO_FIND:
                window = find_window_by_title(SCREEN_WINDOW_TITLE)
                if window:
                    region = ScreenRegion(
                        left=window["left"],
                        top=window["top"],
                        width=window["width"],
                        height=window["height"],
                    )

            # 使用配置的区域
            if not region and SCREEN_REGION:
                region = ScreenRegion.from_dict(SCREEN_REGION)

            if region:
                self.video_capture.add_callback(self._on_video_frame)
                self.video_capture.start(region)
                logger.info(f"✅ 屏幕捕获已启动: {region.to_dict()}")
            else:
                logger.warning("⚠️  未配置屏幕捕获区域，视频分析将不可用")

        except Exception as e:
            logger.error(f"屏幕捕获启动失败: {e}")

    def run_demo(self, audio_file: str):
        """
        演示模式：使用本地音频文件测试
        无需直播流，直接分析音频文件
        """
        import subprocess
        import numpy as np

        logger.info("=" * 50)
        logger.info("🎵 演示模式 - 本地音频分析")
        logger.info(f"   文件: {audio_file}")
        logger.info("=" * 50)

        # FFmpeg 解码音频
        cmd = [
            "ffmpeg", "-i", audio_file,
            "-vn", "-acodec", "pcm_s16le",
            "-ar", str(AUDIO_SAMPLE_RATE),
            "-ac", str(AUDIO_CHANNELS),
            "-f", "s16le", "-loglevel", "error",
            "pipe:1",
        ]

        try:
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except FileNotFoundError:
            logger.error("FFmpeg 未安装，请先安装: sudo apt install ffmpeg")
            return

        frame_size = AUDIO_SAMPLE_RATE * AUDIO_CHANNELS  # 1秒
        bytes_per_sample = 2
        frame_bytes = frame_size * bytes_per_sample

        frame_count = 0
        logger.info("开始分析...")

        while True:
            raw = process.stdout.read(frame_bytes)
            if not raw or len(raw) < frame_bytes:
                break

            audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            frame_count += 1
            timestamp = time.time()

            self._on_audio_frame(audio, timestamp)

            # 输出进度
            if frame_count % 10 == 0:
                logger.info(f"已分析 {frame_count} 秒音频...")

        process.wait()
        self._print_stats()
        logger.info(f"✅ 分析完成，共处理 {frame_count} 秒音频")

    def stop(self):
        """停止机器人"""
        self._running = False

        # 停止音频捕获
        if self.audio_capture:
            self.audio_capture.stop()

        # 停止视频捕获
        if self.video_capture:
            self.video_capture.stop()

        # 停止音视频捕获
        if hasattr(self, 'av_capture'):
            self.av_capture.stop()

        # 释放视频分析器
        if self.video_analyzer:
            self.video_analyzer.release()

        self._print_stats()
        logger.info("🤖 机器人已停止")


def main():
    parser = argparse.ArgumentParser(description="B站直播间弹幕AI机器人")
    parser.add_argument("--room", type=int, default=ROOM_ID, help="直播间房间号")
    parser.add_argument("--url", type=str, default=STREAM_URL, help="直播流URL（可选）")
    parser.add_argument("--demo", type=str, help="演示模式：使用本地音频文件")
    parser.add_argument("--send", action="store_true", help="启用弹幕发送（默认关闭）")

    # 视频捕获参数
    parser.add_argument("--video", choices=["screen", "ffmpeg", "none"],
                       default=VIDEO_CAPTURE_MODE,
                       help="视频捕获模式: screen(屏幕捕获), ffmpeg(直播流), none(禁用)")
    parser.add_argument("--window", type=str, help="窗口标题关键词（用于屏幕捕获）")
    parser.add_argument("--select-region", action="store_true", help="手动选择屏幕区域")
    parser.add_argument("--region", type=str, help="屏幕区域: left,top,width,height")
    parser.add_argument("--fps", type=int, default=VIDEO_FPS, help="视频帧率")

    args = parser.parse_args()

    # 更新配置（使用模块级别的变量）
    import config.settings as settings

    if args.video:
        settings.VIDEO_CAPTURE_MODE = args.video

    if args.window:
        settings.SCREEN_WINDOW_TITLE = args.window
        settings.SCREEN_AUTO_FIND = True

    if args.fps:
        settings.VIDEO_FPS = args.fps

    # 手动选择区域
    if args.select_region:
        try:
            from modules.screen_capture import select_region_interactive, save_region
            region = select_region_interactive()
            if region:
                save_region(region, settings.SCREEN_REGION_FILE)
                print(f"区域已保存到: {settings.SCREEN_REGION_FILE}")
                # 将区域转换为配置格式
                settings.SCREEN_REGION = region.to_dict()
        except Exception as e:
            print(f"选择区域失败: {e}")
            return

    # 解析区域参数
    if args.region:
        try:
            parts = args.region.split(",")
            if len(parts) == 4:
                settings.SCREEN_REGION = {
                    "left": int(parts[0]),
                    "top": int(parts[1]),
                    "width": int(parts[2]),
                    "height": int(parts[3]),
                }
        except Exception as e:
            print(f"解析区域参数失败: {e}")
            return

    # 创建并启动机器人
    bot = DanmakuBot(room_id=args.room, stream_url=args.url)

    if args.send:
        bot.danmaku_engine.send_enabled = True

    if args.demo:
        bot.run_demo(args.demo)
    else:
        bot.run()


if __name__ == "__main__":
    main()
