"""
窗口选择工具
提供窗口查找、预览、选择功能
支持自动查找和手动选择两种模式
"""
import logging
import time
import json
import os
from typing import Optional, List, Tuple
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)


@dataclass
class WindowInfo:
    """窗口信息"""
    hwnd: int
    title: str
    left: int
    top: int
    width: int
    height: int
    process_name: str = ""
    is_visible: bool = True

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def rect(self) -> Tuple[int, int, int, int]:
        return (self.left, self.top, self.width, self.height)

    @property
    def center(self) -> Tuple[int, int]:
        return (self.left + self.width // 2, self.top + self.height // 2)


class WindowSelector:
    """
    窗口选择器
    提供窗口查找、预览、选择功能
    """

    # 常见浏览器关键词
    BROWSER_KEYWORDS = [
        "chrome", "firefox", "edge", "safari", "opera",
        "brave", "vivaldi", "maxthon", "搜狗", "360",
        "qq浏览器", "uc浏览器", "哔哩哔哩", "bilibili",
    ]

    # 直播平台关键词
    LIVE_PLATFORM_KEYWORDS = [
        "哔哩哔哩", "bilibili", "斗鱼", "虎牙", "抖音",
        "快手", "yy", "花椒", "映客", "b站",
    ]

    def __init__(self):
        self._windows: List[WindowInfo] = []
        self._selected_window: Optional[WindowInfo] = None

    def find_all_windows(self) -> List[WindowInfo]:
        """
        查找所有可见窗口

        Returns:
            窗口信息列表
        """
        try:
            import win32gui
            import win32process
            import psutil

            self._windows = []

            def callback(hwnd, _):
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd)
                    if not title:
                        return

                    try:
                        rect = win32gui.GetWindowRect(hwnd)
                        _, pid = win32process.GetWindowThreadProcessId(hwnd)
                        process = psutil.Process(pid)
                        process_name = process.name()
                    except:
                        process_name = "unknown"

                    window = WindowInfo(
                        hwnd=hwnd,
                        title=title,
                        left=rect[0],
                        top=rect[1],
                        width=rect[2] - rect[0],
                        height=rect[3] - rect[1],
                        process_name=process_name,
                        is_visible=True,
                    )
                    self._windows.append(window)

            win32gui.EnumWindows(callback, None)
            logger.info(f"找到 {len(self._windows)} 个可见窗口")
            return self._windows

        except ImportError:
            logger.error("未安装 pywin32 或 psutil")
            return []
        except Exception as e:
            logger.error(f"查找窗口失败: {e}")
            return []

    def find_browser_windows(self) -> List[WindowInfo]:
        """
        查找所有浏览器窗口

        Returns:
            浏览器窗口列表
        """
        if not self._windows:
            self.find_all_windows()

        browser_windows = []
        for window in self._windows:
            title_lower = window.title.lower()
            process_lower = window.process_name.lower()

            for keyword in self.BROWSER_KEYWORDS:
                if keyword.lower() in title_lower or keyword.lower() in process_lower:
                    browser_windows.append(window)
                    break

        logger.info(f"找到 {len(browser_windows)} 个浏览器窗口")
        return browser_windows

    def find_live_windows(self) -> List[WindowInfo]:
        """
        查找所有直播平台窗口

        Returns:
            直播平台窗口列表
        """
        if not self._windows:
            self.find_all_windows()

        live_windows = []
        for window in self._windows:
            title_lower = window.title.lower()

            for keyword in self.LIVE_PLATFORM_KEYWORDS:
                if keyword.lower() in title_lower:
                    live_windows.append(window)
                    break

        logger.info(f"找到 {len(live_windows)} 个直播平台窗口")
        return live_windows

    def find_window_by_title(self, keyword: str) -> Optional[WindowInfo]:
        """
        根据标题关键词查找窗口

        Args:
            keyword: 窗口标题关键词

        Returns:
            窗口信息，或None
        """
        if not self._windows:
            self.find_all_windows()

        keyword_lower = keyword.lower()
        for window in self._windows:
            if keyword_lower in window.title.lower():
                logger.info(f"找到窗口: {window.title}")
                self._selected_window = window
                return window

        logger.warning(f"未找到包含 '{keyword}' 的窗口")
        return None

    def find_window_by_process(self, process_name: str) -> Optional[WindowInfo]:
        """
        根据进程名查找窗口

        Args:
            process_name: 进程名

        Returns:
            窗口信息，或None
        """
        if not self._windows:
            self.find_all_windows()

        process_lower = process_name.lower()
        for window in self._windows:
            if process_lower in window.process_name.lower():
                logger.info(f"找到窗口: {window.title} (进程: {window.process_name})")
                self._selected_window = window
                return window

        logger.warning(f"未找到进程 '{process_name}' 的窗口")
        return None

    def select_window_interactive(self) -> Optional[WindowInfo]:
        """
        交互式选择窗口（在终端中列出窗口供选择）

        Returns:
            选择的窗口信息，或None
        """
        if not self._windows:
            self.find_all_windows()

        if not self._windows:
            logger.error("未找到任何窗口")
            return None

        # 按标题排序
        sorted_windows = sorted(self._windows, key=lambda w: w.title)

        print("\n" + "=" * 60)
        print("  可用窗口列表")
        print("=" * 60)

        for i, window in enumerate(sorted_windows):
            # 截断过长的标题
            title = window.title[:50] + "..." if len(window.title) > 50 else window.title
            print(f"  [{i:2d}] {title}")
            print(f"       进程: {window.process_name}")
            print(f"       位置: ({window.left}, {window.top}) 大小: {window.width}x{window.height}")

        print("\n" + "=" * 60)

        while True:
            try:
                choice = input("请输入窗口编号 (或 'q' 取消): ").strip()

                if choice.lower() == 'q':
                    return None

                idx = int(choice)
                if 0 <= idx < len(sorted_windows):
                    self._selected_window = sorted_windows[idx]
                    logger.info(f"已选择窗口: {self._selected_window.title}")
                    return self._selected_window
                else:
                    print(f"无效编号，请输入 0-{len(sorted_windows)-1}")
            except ValueError:
                print("请输入有效的数字")
            except KeyboardInterrupt:
                return None

    def select_region_interactive(self, window: Optional[WindowInfo] = None) -> Optional[dict]:
        """
        交互式选择窗口内的区域

        Args:
            window: 窗口信息，如果为None则使用已选择的窗口

        Returns:
            区域字典 {left, top, width, height}，或None
        """
        try:
            import cv2
            import mss
            import numpy as np

            if not window:
                window = self._selected_window

            if not window:
                logger.error("未选择窗口")
                return None

            logger.info(f"请在窗口 '{window.title}' 中框选区域")

            # 截取窗口
            with mss.mss() as sct:
                region = {
                    "left": window.left,
                    "top": window.top,
                    "width": window.width,
                    "height": window.height,
                }
                screenshot = sct.grab(region)
                frame = np.array(screenshot)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

            # 缩放显示
            scale = min(1.0, 1200 / frame.shape[1], 800 / frame.shape[0])
            display = cv2.resize(frame, None, fx=scale, fy=scale)

            # 选择区域
            roi = cv2.selectROI("框选直播间区域", display, fromCenter=False, showCrosshair=True)
            cv2.destroyAllWindows()

            if roi[2] > 0 and roi[3] > 0:
                # 转换回窗口坐标
                selected_region = {
                    "left": window.left + int(roi[0] / scale),
                    "top": window.top + int(roi[1] / scale),
                    "width": int(roi[2] / scale),
                    "height": int(roi[3] / scale),
                }
                logger.info(f"选择区域: {selected_region}")
                return selected_region
            else:
                logger.warning("未选择区域")
                return None

        except ImportError:
            logger.error("未安装 opencv-python 或 mss")
            return None
        except Exception as e:
            logger.error(f"选择区域失败: {e}")
            return None

    def get_window_preview(self, window: Optional[WindowInfo] = None,
                          save_path: Optional[str] = None) -> Optional[np.ndarray]:
        """
        获取窗口预览图

        Args:
            window: 窗口信息
            save_path: 保存路径（可选）

        Returns:
            预览图（BGR格式），或None
        """
        try:
            import cv2
            import mss
            import numpy as np

            if not window:
                window = self._selected_window

            if not window:
                return None

            with mss.mss() as sct:
                region = {
                    "left": window.left,
                    "top": window.top,
                    "width": window.width,
                    "height": window.height,
                }
                screenshot = sct.grab(region)
                frame = np.array(screenshot)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

            if save_path:
                cv2.imwrite(save_path, frame)
                logger.info(f"预览图已保存到: {save_path}")

            return frame

        except Exception as e:
            logger.error(f"获取预览失败: {e}")
            return None

    def save_selection(self, filename: str):
        """保存选择的窗口和区域配置"""
        if not self._selected_window:
            logger.warning("未选择窗口")
            return

        data = {
            "window": self._selected_window.to_dict(),
            "timestamp": time.time(),
        }

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        logger.info(f"选择配置已保存到: {filename}")

    def load_selection(self, filename: str) -> Optional[WindowInfo]:
        """加载窗口选择配置"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)

            window_data = data.get("window", {})
            window = WindowInfo(**window_data)

            # 验证窗口是否仍然存在
            try:
                import win32gui
                if win32gui.IsWindow(window.hwnd):
                    self._selected_window = window
                    logger.info(f"已加载窗口配置: {window.title}")
                    return window
                else:
                    logger.warning("配置的窗口已不存在")
                    return None
            except:
                self._selected_window = window
                return window

        except Exception as e:
            logger.error(f"加载配置失败: {e}")
            return None


def find_bilibili_window() -> Optional[WindowInfo]:
    """
    快速查找B站直播间窗口

    Returns:
        窗口信息，或None
    """
    selector = WindowSelector()

    # 先尝试查找B站相关窗口
    keywords = ["哔哩哔哩", "bilibili", "b站直播"]
    for keyword in keywords:
        window = selector.find_window_by_title(keyword)
        if window:
            return window

    # 如果没找到，查找所有浏览器窗口
    browser_windows = selector.find_browser_windows()
    if browser_windows:
        # 返回第一个浏览器窗口
        return browser_windows[0]

    return None


def select_window_and_region() -> Tuple[Optional[WindowInfo], Optional[dict]]:
    """
    交互式选择窗口和区域

    Returns:
        (窗口信息, 区域字典)
    """
    selector = WindowSelector()

    # 选择窗口
    window = selector.select_window_interactive()
    if not window:
        return None, None

    # 选择区域
    region = selector.select_region_interactive(window)

    return window, region


def create_window_selector() -> WindowSelector:
    """创建窗口选择器实例"""
    return WindowSelector()
