"""
屏幕捕获模块
支持从浏览器窗口实时捕获画面
使用 mss 进行高速屏幕捕获
"""
import logging
import time
import threading
import numpy as np
from typing import Optional, Callable, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ScreenRegion:
    """屏幕区域定义"""
    left: int = 0
    top: int = 0
    width: int = 800
    height: int = 600

    def to_dict(self) -> dict:
        return {
            "left": self.left,
            "top": self.top,
            "width": self.width,
            "height": self.height,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'ScreenRegion':
        return cls(
            left=data.get("left", 0),
            top=data.get("top", 0),
            width=data.get("width", 800),
            height=data.get("height", 600),
        )


class ScreenCapture:
    """
    屏幕捕获模块
    支持从指定区域或窗口实时捕获画面
    """

    def __init__(self, fps: int = 10):
        """
        初始化屏幕捕获

        Args:
            fps: 目标帧率（默认10fps）
        """
        self.fps = fps
        self.frame_interval = 1.0 / fps

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._callbacks: list[Callable] = []
        self._error_callbacks: list[Callable] = []
        self._region: Optional[ScreenRegion] = None
        self._sct = None

        # 统计
        self._frame_count = 0
        self._last_fps_time = 0
        self._current_fps = 0
        self._error_count = 0

    def add_callback(self, callback: Callable[[np.ndarray, float], None]):
        """
        注册视频帧回调

        Args:
            callback: 回调函数，参数为 (frame, timestamp)
                     frame: BGR格式的图像 (numpy.ndarray)
                     timestamp: 时间戳
        """
        self._callbacks.append(callback)

    def add_error_callback(self, callback: Callable[[str], None]):
        """
        注册错误回调

        Args:
            callback: 回调函数，参数为错误消息
        """
        self._error_callbacks.append(callback)

    def set_region(self, region: ScreenRegion):
        """设置捕获区域"""
        self._region = region
        logger.info(f"设置捕获区域: {region.to_dict()}")

    def start(self, region: Optional[ScreenRegion] = None):
        """
        开始屏幕捕获

        Args:
            region: 捕获区域，如果为None则使用之前设置的区域
        """
        if self._running:
            logger.warning("屏幕捕获已在运行")
            return

        if region:
            self._region = region

        if not self._region:
            logger.error("未设置捕获区域")
            return

        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

        logger.info(f"屏幕捕获已启动: fps={self.fps}, region={self._region.to_dict()}")

    def stop(self):
        """停止屏幕捕获"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        if self._sct:
            try:
                self._sct.close()
            except Exception as e:
                # 忽略Windows图形API错误
                logger.debug(f"关闭mss时出错（可忽略）: {e}")
            finally:
                self._sct = None
        logger.info("屏幕捕获已停止")

    def _capture_loop(self):
        """屏幕捕获主循环"""
        try:
            import mss
            self._sct = mss.mss()
        except ImportError:
            logger.error("未安装 mss，请运行: pip install mss")
            self._running = False
            return

        self._last_fps_time = time.time()
        frame_count = 0
        error_count = 0
        max_errors = 10

        while self._running:
            try:
                start_time = time.time()

                # 捕获屏幕
                region_dict = self._region.to_dict()

                try:
                    screenshot = self._sct.grab(region_dict)
                except Exception as e:
                    error_count += 1
                    self._error_count += 1
                    error_msg = str(e)

                    if "ReleaseDC" in error_msg or "graphics" in error_msg.lower():
                        # Windows图形API错误，重试
                        logger.warning(f"Windows图形API错误 (重试 {error_count}/{max_errors}): {e}")

                        # 调用错误回调
                        for callback in self._error_callbacks:
                            try:
                                callback(f"Windows图形API错误: {error_msg}")
                            except Exception as cb_error:
                                logger.error(f"错误回调执行失败: {cb_error}")

                        if error_count >= max_errors:
                            logger.error("连续错误次数过多，停止捕获")
                            self._running = False
                            break
                        time.sleep(0.5)
                        # 重新初始化mss
                        try:
                            self._sct.close()
                        except:
                            pass
                        self._sct = mss.mss()
                        continue
                    else:
                        raise

                # 重置错误计数
                error_count = 0

                # 转换为numpy数组
                frame = np.array(screenshot)

                # 检查帧是否有效
                if frame is None or frame.size == 0:
                    logger.warning("捕获到空帧")
                    time.sleep(0.1)
                    continue

                # 转换BGRA到BGR
                import cv2
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

                # 调用回调
                timestamp = time.time()
                for callback in self._callbacks:
                    try:
                        callback(frame, timestamp)
                    except Exception as e:
                        logger.error(f"视频帧回调出错: {e}")

                # 更新统计
                frame_count += 1
                self._frame_count += 1

                # 计算FPS
                if timestamp - self._last_fps_time >= 1.0:
                    self._current_fps = frame_count
                    frame_count = 0
                    self._last_fps_time = timestamp

                # 帧率控制
                elapsed = time.time() - start_time
                sleep_time = self.frame_interval - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)

            except Exception as e:
                logger.error(f"屏幕捕获异常: {e}")
                error_count += 1
                if error_count >= max_errors:
                    logger.error("连续错误次数过多，停止捕获")
                    self._running = False
                    break
                time.sleep(0.5)

    def get_frame(self) -> Optional[np.ndarray]:
        """
        获取一帧（同步方式）

        Returns:
            BGR格式的图像，或None
        """
        if not self._sct:
            try:
                import mss
                self._sct = mss.mss()
            except ImportError:
                return None

        if not self._region:
            return None

        try:
            region_dict = self._region.to_dict()
            screenshot = self._sct.grab(region_dict)
            frame = np.array(screenshot)

            import cv2
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            return frame
        except Exception as e:
            logger.error(f"获取帧失败: {e}")
            return None

    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "fps": self._current_fps,
            "total_frames": self._frame_count,
            "running": self._running,
            "region": self._region.to_dict() if self._region else None,
        }


def find_window_by_title(title_keyword: str) -> Optional[dict]:
    """
    根据标题关键词查找窗口

    Args:
        title_keyword: 窗口标题关键词

    Returns:
        窗口信息字典，包含 hwnd, title, rect，或None
    """
    try:
        import win32gui
        import win32con

        result = []

        def callback(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                window_text = win32gui.GetWindowText(hwnd)
                if title_keyword.lower() in window_text.lower():
                    rect = win32gui.GetWindowRect(hwnd)
                    result.append({
                        "hwnd": hwnd,
                        "title": window_text,
                        "left": rect[0],
                        "top": rect[1],
                        "width": rect[2] - rect[0],
                        "height": rect[3] - rect[1],
                    })

        win32gui.EnumWindows(callback, None)

        if result:
            # 返回第一个匹配的窗口
            window = result[0]
            logger.info(f"找到窗口: {window['title']} ({window['left']}, {window['top']}, {window['width']}, {window['height']})")
            return window
        else:
            logger.warning(f"未找到包含 '{title_keyword}' 的窗口")
            return None

    except ImportError:
        logger.error("未安装 pywin32，请运行: pip install pywin32")
        return None
    except Exception as e:
        logger.error(f"查找窗口失败: {e}")
        return None


def find_all_browser_windows() -> list[dict]:
    """
    查找所有浏览器窗口

    Returns:
        窗口信息列表
    """
    try:
        import win32gui

        browsers = ["Chrome", "Firefox", "Edge", "Safari", "Opera", "哔哩哔哩", "bilibili"]
        result = []

        def callback(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                window_text = win32gui.GetWindowText(hwnd)
                for browser in browsers:
                    if browser.lower() in window_text.lower():
                        rect = win32gui.GetWindowRect(hwnd)
                        result.append({
                            "hwnd": hwnd,
                            "title": window_text,
                            "browser": browser,
                            "left": rect[0],
                            "top": rect[1],
                            "width": rect[2] - rect[0],
                            "height": rect[3] - rect[1],
                        })
                        break

        win32gui.EnumWindows(callback, None)

        logger.info(f"找到 {len(result)} 个浏览器窗口")
        return result

    except ImportError:
        logger.error("未安装 pywin32")
        return []
    except Exception as e:
        logger.error(f"查找浏览器窗口失败: {e}")
        return []


def select_region_interactive() -> Optional[ScreenRegion]:
    """
    交互式选择屏幕区域

    Returns:
        选择的屏幕区域，或None
    """
    try:
        import cv2
        import mss

        logger.info("请在屏幕上框选区域，按 Enter 确认，按 Esc 取消")

        # 截取整个屏幕
        with mss.mss() as sct:
            monitor = sct.monitors[0]  # 主显示器
            screenshot = sct.grab(monitor)
            frame = np.array(screenshot)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

        # 缩放显示
        scale = 0.5
        display = cv2.resize(frame, None, fx=scale, fy=scale)

        # 选择区域
        roi = cv2.selectROI("选择直播间区域", display, fromCenter=False, showCrosshair=True)
        cv2.destroyAllWindows()

        if roi[2] > 0 and roi[3] > 0:
            # 转换回原始坐标
            region = ScreenRegion(
                left=int(roi[0] / scale),
                top=int(roi[1] / scale),
                width=int(roi[2] / scale),
                height=int(roi[3] / scale),
            )
            logger.info(f"选择区域: {region.to_dict()}")
            return region
        else:
            logger.warning("未选择区域")
            return None

    except ImportError:
        logger.error("未安装 opencv-python 或 mss")
        return None
    except Exception as e:
        logger.error(f"选择区域失败: {e}")
        return None


def save_region(region: ScreenRegion, filename: str):
    """保存区域配置到文件"""
    import json
    with open(filename, 'w') as f:
        json.dump(region.to_dict(), f, indent=2)
    logger.info(f"区域配置已保存到: {filename}")


def load_region(filename: str) -> Optional[ScreenRegion]:
    """从文件加载区域配置"""
    import json
    try:
        with open(filename, 'r') as f:
            data = json.load(f)
        region = ScreenRegion.from_dict(data)
        logger.info(f"已加载区域配置: {region.to_dict()}")
        return region
    except Exception as e:
        logger.error(f"加载区域配置失败: {e}")
        return None


def create_screen_capture(mode: str = "auto", **kwargs) -> Optional[ScreenCapture]:
    """
    工厂函数：创建屏幕捕获实例

    Args:
        mode: 捕获模式
              - "auto": 自动查找窗口
              - "manual": 手动选择区域
              - "region": 使用指定区域
        **kwargs: 额外参数
            - window_title: 窗口标题关键词（auto模式）
            - region: ScreenRegion实例（region模式）
            - fps: 帧率

    Returns:
        ScreenCapture实例，或None
    """
    fps = kwargs.get("fps", 10)
    capture = ScreenCapture(fps=fps)

    if mode == "auto":
        window_title = kwargs.get("window_title", "哔哩哔哩")
        window = find_window_by_title(window_title)
        if window:
            region = ScreenRegion(
                left=window["left"],
                top=window["top"],
                width=window["width"],
                height=window["height"],
            )
            capture.set_region(region)
            return capture
        else:
            logger.error(f"未找到窗口: {window_title}")
            return None

    elif mode == "manual":
        region = select_region_interactive()
        if region:
            capture.set_region(region)
            return capture
        else:
            logger.error("未选择区域")
            return None

    elif mode == "region":
        region = kwargs.get("region")
        if region:
            capture.set_region(region)
            return capture
        else:
            logger.error("未提供区域参数")
            return None

    else:
        logger.error(f"未知模式: {mode}")
        return None
