"""
B站直播间弹幕AI机器人 - 本地调试服务器
提供Web界面进行实时视频分析调试
"""
import asyncio
import json
import logging
import time
import sys
import os
import base64
import threading
from typing import Optional, Set
from dataclasses import dataclass, asdict
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import *
from modules.screen_capture import (
    ScreenCapture, ScreenRegion,
    find_window_by_title, find_all_browser_windows,
    select_region_interactive, save_region, load_region
)
from modules.video_analyzer import VideoAnalyzer, PoseResult, PoseAction

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("debug_server")


@dataclass
class AnalysisResult:
    """分析结果数据"""
    timestamp: float
    pose_action: str
    pose_confidence: float
    fps: float
    frame_count: int
    window_title: str
    region: dict
    status: str
    landmarks: dict = None

    def to_dict(self):
        return asdict(self)

    def to_json(self):
        return json.dumps(self.to_dict(), ensure_ascii=False)


class DebugServer:
    """
    调试服务器
    提供Web界面进行实时视频分析调试
    """

    def __init__(self, host: str = "localhost", port: int = 8080):
        self.host = host
        self.port = port

        # 组件
        self.screen_capture: Optional[ScreenCapture] = None
        self.video_analyzer: Optional[VideoAnalyzer] = None

        # 状态
        self._running = False
        self._connected_clients: Set = set()
        self._current_frame = None
        self._frame_lock = threading.Lock()

        # 统计
        self._frame_count = 0
        self._start_time = 0
        self._fps = 0
        self._fps_counter = 0
        self._fps_time = 0

        # 学习数据
        self._learning_data = {
            "samples": [],
            "corrections": {},
            "accuracy": 0.0,
        }
        self._learning_file = "learning_data.json"
        self._load_learning_data()

        # 分析结果
        self._last_result: Optional[AnalysisResult] = None
        self._result_history: list = []
        self._max_history = 100

    async def start(self):
        """启动服务器"""
        try:
            # 导入aiohttp
            from aiohttp import web

            logger.info("=" * 60)
            logger.info("  B站直播间弹幕AI机器人 - 调试服务器")
            logger.info("=" * 60)

            # 初始化组件
            self._init_components()

            # 创建Web应用
            app = web.Application()
            app.router.add_get('/', self.handle_index)
            app.router.add_get('/ws', self.handle_websocket)
            app.router.add_get('/api/status', self.handle_status)
            app.router.add_get('/api/history', self.handle_history)
            app.router.add_get('/api/learning_stats', self.handle_learning_stats)
            app.router.add_post('/api/select_window', self.handle_select_window)
            app.router.add_post('/api/select_region', self.handle_select_region)
            app.router.add_post('/api/start', self.handle_start)
            app.router.add_post('/api/stop', self.handle_stop)
            app.router.add_post('/api/correct_pose', self.handle_correct_pose)

            # 启动服务器
            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, self.host, self.port)

            logger.info(f"服务器启动在: http://{self.host}:{self.port}")
            logger.info("请在浏览器中打开上述地址")
            logger.info("-" * 60)

            await site.start()

            # 保持运行
            self._running = True
            while self._running:
                await asyncio.sleep(1)

        except ImportError:
            logger.error("未安装 aiohttp，请运行: pip install aiohttp")
            logger.info("或者使用: pip install aiohttp aiohttp-cors")
            return
        except Exception as e:
            logger.error(f"服务器启动失败: {e}")
            return

    def _init_components(self):
        """初始化组件"""
        # 初始化视频分析器
        try:
            self.video_analyzer = VideoAnalyzer(
                model_complexity=VIDEO_MODEL_COMPLEXITY
            )
            logger.info("✅ 视频分析器初始化成功")
        except Exception as e:
            logger.warning(f"视频分析器初始化失败: {e}")

        # 初始化屏幕捕获
        self.screen_capture = ScreenCapture(fps=VIDEO_FPS)
        self.screen_capture.add_callback(self._on_video_frame)
        self.screen_capture.add_error_callback(self._on_capture_error)
        logger.info("✅ 屏幕捕获初始化成功")

    def _on_video_frame(self, frame, timestamp):
        """视频帧回调"""
        with self._frame_lock:
            self._current_frame = frame
            self._frame_count += 1

        # 更新FPS
        self._fps_counter += 1
        if timestamp - self._fps_time >= 1.0:
            self._fps = self._fps_counter
            self._fps_counter = 0
            self._fps_time = timestamp

        # 视频分析
        if self.video_analyzer:
            try:
                pose_result = self.video_analyzer.analyze_frame(frame)

                # 调试日志
                if self._frame_count % 30 == 0:  # 每30帧输出一次
                    logger.info(f"帧 {self._frame_count}: 动作={pose_result.action.value}, 置信度={pose_result.confidence:.2f}")

                # 创建分析结果
                result = AnalysisResult(
                    timestamp=timestamp,
                    pose_action=pose_result.action.value,
                    pose_confidence=pose_result.confidence,
                    fps=self._fps,
                    frame_count=self._frame_count,
                    window_title=SCREEN_WINDOW_TITLE,
                    region=self.screen_capture._region.to_dict() if self.screen_capture._region else {},
                    status="analyzing",
                    landmarks=pose_result.landmarks,
                )

                self._last_result = result

                # 保存历史
                self._result_history.append(result)
                if len(self._result_history) > self._max_history:
                    self._result_history.pop(0)

                # 使用线程安全的方式推送到前端
                if self._connected_clients:
                    try:
                        loop = asyncio.get_event_loop()
                        if loop.is_running():
                            asyncio.ensure_future(self._broadcast_result(result))
                        else:
                            loop.run_until_complete(self._broadcast_result(result))
                    except RuntimeError:
                        # 如果没有事件循环，创建一个新的
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                        loop.run_until_complete(self._broadcast_result(result))

            except Exception as e:
                logger.error(f"视频分析错误: {e}")
                import traceback
                traceback.print_exc()

    def _on_capture_error(self, error_msg):
        """捕获错误回调"""
        logger.error(f"屏幕捕获错误: {error_msg}")

        # 通知前端
        if self._connected_clients:
            error_result = AnalysisResult(
                timestamp=time.time(),
                pose_action="error",
                pose_confidence=0,
                fps=self._fps,
                frame_count=self._frame_count,
                window_title=SCREEN_WINDOW_TITLE,
                region=self.screen_capture._region.to_dict() if self.screen_capture and self.screen_capture._region else {},
                status="error",
            )

            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.ensure_future(self._broadcast_result(error_result))
                else:
                    loop.run_until_complete(self._broadcast_result(error_result))
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(self._broadcast_result(error_result))

    async def _broadcast_result(self, result: AnalysisResult):
        """广播分析结果到所有连接的客户端"""
        if not self._connected_clients:
            return

        # 包装成前端期望的格式
        message = json.dumps({
            "type": "result",
            "data": result.to_dict()
        }, ensure_ascii=False)
        disconnected = set()

        for ws in self._connected_clients:
            try:
                await ws.send_str(message)
            except Exception:
                disconnected.add(ws)

        # 清理断开的连接
        self._connected_clients -= disconnected

    # ==================== HTTP 处理器 ====================

    async def handle_index(self, request):
        """处理首页"""
        html_path = os.path.join(os.path.dirname(__file__), "static", "debug.html")
        try:
            with open(html_path, 'r', encoding='utf-8') as f:
                content = f.read()
            from aiohttp import web
            return web.Response(text=content, content_type='text/html')
        except FileNotFoundError:
            from aiohttp import web
            return web.Response(text="调试页面未找到", status=404)

    async def handle_websocket(self, request):
        """处理WebSocket连接"""
        from aiohttp import web
        ws = web.WebSocketResponse()
        await ws.prepare(request)

        self._connected_clients.add(ws)
        logger.info(f"客户端已连接: {request.remote}")

        try:
            # 发送当前状态
            status = self._get_status()
            await ws.send_str(json.dumps({"type": "status", "data": status}))

            # 保持连接
            async for msg in ws:
                if msg.type == 1:  # TEXT
                    try:
                        data = json.loads(msg.data)
                        await self._handle_ws_message(ws, data)
                    except json.JSONDecodeError:
                        pass
                elif msg.type == 256:  # ERROR
                    break
        except Exception as e:
            logger.debug(f"WebSocket错误: {e}")
        finally:
            self._connected_clients.discard(ws)
            logger.info(f"客户端已断开: {request.remote}")

        return ws

    async def _handle_ws_message(self, ws, data):
        """处理WebSocket消息"""
        action = data.get("action")

        if action == "get_status":
            status = self._get_status()
            await ws.send_str(json.dumps({"type": "status", "data": status}))

        elif action == "get_frame":
            frame = self._get_current_frame()
            if frame is not None:
                # 编码为base64
                import cv2
                _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                frame_base64 = base64.b64encode(buffer).decode('utf-8')
                await ws.send_str(json.dumps({
                    "type": "frame",
                    "data": frame_base64
                }))

    async def handle_status(self, request):
        """处理状态API"""
        from aiohttp import web
        status = self._get_status()
        return web.json_response(status)

    async def handle_history(self, request):
        """处理历史API"""
        from aiohttp import web
        history = [r.to_dict() for r in self._result_history[-50:]]
        return web.json_response(history)

    async def handle_select_window(self, request):
        """处理窗口选择API"""
        from aiohttp import web
        try:
            data = await request.json()
            window_title = data.get("window_title", SCREEN_WINDOW_TITLE)

            # 查找窗口
            window = find_window_by_title(window_title)
            if window:
                region = ScreenRegion(
                    left=window["left"],
                    top=window["top"],
                    width=window["width"],
                    height=window["height"],
                )
                return web.json_response({
                    "success": True,
                    "window": window,
                    "region": region.to_dict()
                })
            else:
                return web.json_response({
                    "success": False,
                    "error": f"未找到窗口: {window_title}"
                })
        except Exception as e:
            return web.json_response({
                "success": False,
                "error": str(e)
            })

    async def handle_select_region(self, request):
        """处理区域选择API"""
        from aiohttp import web
        try:
            data = await request.json()
            region_data = data.get("region")

            if region_data:
                region = ScreenRegion.from_dict(region_data)
                save_region(region, SCREEN_REGION_FILE)
                return web.json_response({
                    "success": True,
                    "region": region.to_dict()
                })
            else:
                return web.json_response({
                    "success": False,
                    "error": "未提供区域数据"
                })
        except Exception as e:
            return web.json_response({
                "success": False,
                "error": str(e)
            })

    async def handle_start(self, request):
        """处理启动API"""
        from aiohttp import web
        try:
            data = await request.json()
            mode = data.get("mode", "auto")
            window_title = data.get("window_title", SCREEN_WINDOW_TITLE)

            # 停止当前捕获
            if self.screen_capture:
                self.screen_capture.stop()

            # 根据模式设置区域
            region = None
            if mode == "auto":
                window = find_window_by_title(window_title)
                if window:
                    region = ScreenRegion(
                        left=window["left"],
                        top=window["top"],
                        width=window["width"],
                        height=window["height"],
                    )
            elif mode == "region":
                region_data = data.get("region")
                if region_data:
                    region = ScreenRegion.from_dict(region_data)
            elif mode == "saved":
                region = load_region(SCREEN_REGION_FILE)

            if region:
                self.screen_capture.start(region)
                self._start_time = time.time()
                return web.json_response({
                    "success": True,
                    "region": region.to_dict()
                })
            else:
                return web.json_response({
                    "success": False,
                    "error": "未找到有效的捕获区域"
                })
        except Exception as e:
            return web.json_response({
                "success": False,
                "error": str(e)
            })

    async def handle_stop(self, request):
        """处理停止API"""
        from aiohttp import web
        try:
            if self.screen_capture:
                self.screen_capture.stop()
            return web.json_response({"success": True})
        except Exception as e:
            return web.json_response({
                "success": False,
                "error": str(e)
            })

    async def handle_correct_pose(self, request):
        """处理姿态纠正API"""
        from aiohttp import web
        try:
            data = await request.json()
            predicted_action = data.get("predicted_action")
            correct_action = data.get("correct_action")
            timestamp = data.get("timestamp", time.time())

            if not predicted_action or not correct_action:
                return web.json_response({
                    "success": False,
                    "error": "缺少必要参数"
                })

            # 添加学习样本
            sample = {
                "predicted": predicted_action,
                "correct": correct_action,
                "timestamp": timestamp,
                "landmarks": self._last_result.landmarks if self._last_result else None,
            }

            self._learning_data["samples"].append(sample)

            # 限制样本数量
            if len(self._learning_data["samples"]) > 1000:
                self._learning_data["samples"] = self._learning_data["samples"][-1000:]

            # 更新准确率
            self._update_learning_accuracy()

            # 保存学习数据
            self._save_learning_data()

            logger.info(f"姿态纠正: {predicted_action} -> {correct_action}")

            return web.json_response({
                "success": True,
                "sample_count": len(self._learning_data["samples"]),
                "accuracy": self._learning_data["accuracy"],
            })
        except Exception as e:
            return web.json_response({
                "success": False,
                "error": str(e)
            })

    async def handle_learning_stats(self, request):
        """处理学习统计API"""
        from aiohttp import web
        try:
            return web.json_response({
                "success": True,
                "sample_count": len(self._learning_data["samples"]),
                "accuracy": self._learning_data["accuracy"],
                "corrections": self._learning_data["corrections"],
            })
        except Exception as e:
            return web.json_response({
                "success": False,
                "error": str(e)
            })

    def _load_learning_data(self):
        """加载学习数据"""
        try:
            if os.path.exists(self._learning_file):
                with open(self._learning_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._learning_data = data
                    logger.info(f"已加载学习数据: {len(data.get('samples', []))} 个样本")
        except Exception as e:
            logger.warning(f"加载学习数据失败: {e}")

    def _save_learning_data(self):
        """保存学习数据"""
        try:
            with open(self._learning_file, 'w', encoding='utf-8') as f:
                json.dump(self._learning_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"保存学习数据失败: {e}")

    def _update_learning_accuracy(self):
        """更新学习准确率"""
        samples = self._learning_data["samples"]
        if len(samples) < 10:
            self._learning_data["accuracy"] = 0.0
            return

        # 计算最近100个样本的准确率
        recent_samples = samples[-100:]
        correct_count = sum(1 for s in recent_samples if s["predicted"] == s["correct"])
        accuracy = correct_count / len(recent_samples) * 100

        self._learning_data["accuracy"] = round(accuracy, 1)

        # 更新纠正统计
        corrections = {}
        for s in recent_samples:
            if s["predicted"] != s["correct"]:
                key = f"{s['predicted']} -> {s['correct']}"
                corrections[key] = corrections.get(key, 0) + 1

        self._learning_data["corrections"] = corrections

    def _get_status(self) -> dict:
        """获取当前状态"""
        return {
            "running": self.screen_capture._running if self.screen_capture else False,
            "fps": self._fps,
            "frame_count": self._frame_count,
            "uptime": time.time() - self._start_time if self._start_time else 0,
            "connected_clients": len(self._connected_clients),
            "window_title": SCREEN_WINDOW_TITLE,
            "region": self.screen_capture._region.to_dict() if self.screen_capture and self.screen_capture._region else None,
            "last_action": self._last_result.pose_action if self._last_result else None,
            "last_confidence": self._last_result.pose_confidence if self._last_result else 0,
        }

    def _get_current_frame(self):
        """获取当前帧"""
        with self._frame_lock:
            return self._current_frame.copy() if self._current_frame is not None else None

    def stop(self):
        """停止服务器"""
        self._running = False

        # 停止屏幕捕获
        if self.screen_capture:
            try:
                self.screen_capture.stop()
            except Exception as e:
                logger.debug(f"停止屏幕捕获时出错（可忽略）: {e}")

        # 释放视频分析器
        if self.video_analyzer:
            try:
                self.video_analyzer.release()
            except Exception as e:
                logger.debug(f"释放视频分析器时出错（可忽略）: {e}")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="B站直播间弹幕AI机器人 - 调试服务器")
    parser.add_argument("--host", type=str, default="localhost", help="服务器地址")
    parser.add_argument("--port", type=int, default=8080, help="服务器端口")
    parser.add_argument("--window", type=str, help="窗口标题关键词")
    parser.add_argument("--fps", type=int, default=VIDEO_FPS, help="视频帧率")

    args = parser.parse_args()

    # 更新配置
    import config.settings as settings
    if args.window:
        settings.SCREEN_WINDOW_TITLE = args.window
    if args.fps:
        settings.VIDEO_FPS = args.fps

    # 创建并启动服务器
    server = DebugServer(host=args.host, port=args.port)

    try:
        asyncio.run(server.start())
    except KeyboardInterrupt:
        logger.info("\n收到停止信号...")
    finally:
        server.stop()
        logger.info("调试服务器已停止")


if __name__ == "__main__":
    main()
