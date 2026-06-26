"""
调试服务器测试脚本
测试调试服务器的基本功能
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import json
import time
import threading
import numpy as np

def test_imports():
    """测试导入"""
    print("=" * 50)
    print("测试导入")
    print("=" * 50)

    try:
        from debug_server import DebugServer, AnalysisResult
        print("[OK] DebugServer 导入成功")
    except Exception as e:
        print(f"[FAIL] DebugServer 导入失败: {e}")
        return False

    try:
        from modules.screen_capture import ScreenCapture, ScreenRegion
        print("[OK] ScreenCapture 导入成功")
    except Exception as e:
        print(f"[FAIL] ScreenCapture 导入失败: {e}")
        return False

    try:
        from modules.video_analyzer import VideoAnalyzer
        print("[OK] VideoAnalyzer 导入成功")
    except Exception as e:
        print(f"[FAIL] VideoAnalyzer 导入失败: {e}")
        return False

    try:
        import aiohttp
        print(f"[OK] aiohttp 导入成功: {aiohttp.__version__}")
    except ImportError:
        print("[WARN] aiohttp 未安装，请运行: pip install aiohttp")
        return False

    print("[OK] 所有导入测试通过\n")
    return True


def test_analysis_result():
    """测试AnalysisResult类"""
    print("=" * 50)
    print("测试AnalysisResult类")
    print("=" * 50)

    try:
        from debug_server import AnalysisResult

        # 创建测试数据
        result = AnalysisResult(
            timestamp=time.time(),
            pose_action="hands_up",
            pose_confidence=0.85,
            fps=10.0,
            frame_count=100,
            window_title="测试窗口",
            region={"left": 0, "top": 0, "width": 800, "height": 600},
            status="analyzing"
        )

        # 测试to_dict
        result_dict = result.to_dict()
        print(f"[OK] to_dict(): {list(result_dict.keys())}")

        # 测试to_json
        result_json = result.to_json()
        print(f"[OK] to_json(): {len(result_json)} 字符")

        # 验证数据
        assert result_dict["pose_action"] == "hands_up"
        assert result_dict["pose_confidence"] == 0.85
        assert result_dict["fps"] == 10.0

        print("[OK] AnalysisResult 测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] AnalysisResult 测试失败: {e}\n")
        return False


def test_screen_capture():
    """测试屏幕捕获模块"""
    print("=" * 50)
    print("测试屏幕捕获模块")
    print("=" * 50)

    try:
        from modules.screen_capture import ScreenCapture, ScreenRegion

        # 创建ScreenCapture实例
        capture = ScreenCapture(fps=10)
        print(f"[OK] ScreenCapture 创建成功")

        # 测试ScreenRegion
        region = ScreenRegion(left=0, top=0, width=800, height=600)
        print(f"[OK] ScreenRegion 创建成功: {region.to_dict()}")

        # 测试设置区域
        capture.set_region(region)
        print(f"[OK] 设置区域成功")

        # 测试添加回调
        def test_callback(frame, timestamp):
            pass

        capture.add_callback(test_callback)
        print(f"[OK] 添加回调成功")

        print("[OK] 屏幕捕获模块测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] 屏幕捕获模块测试失败: {e}\n")
        return False


def test_video_analyzer():
    """测试视频分析模块"""
    print("=" * 50)
    print("测试视频分析模块")
    print("=" * 50)

    try:
        from modules.video_analyzer import VideoAnalyzer

        # 创建VideoAnalyzer实例
        analyzer = VideoAnalyzer(model_complexity=0)
        print(f"[OK] VideoAnalyzer 创建成功")

        # 创建测试帧（黑色图像）
        import cv2
        test_frame = np.zeros((480, 640, 3), dtype=np.uint8)

        # 测试分析
        result = analyzer.analyze_frame(test_frame)
        print(f"[OK] 分析测试帧: {result}")

        # 释放资源
        analyzer.release()
        print(f"[OK] 资源释放成功")

        print("[OK] 视频分析模块测试通过\n")
        return True
    except ImportError as e:
        print(f"[SKIP] 视频分析模块跳过（缺少依赖）: {e}\n")
        return True
    except Exception as e:
        print(f"[FAIL] 视频分析模块测试失败: {e}\n")
        return False


def test_debug_server_class():
    """测试DebugServer类"""
    print("=" * 50)
    print("测试DebugServer类")
    print("=" * 50)

    try:
        from debug_server import DebugServer

        # 创建DebugServer实例
        server = DebugServer(host="localhost", port=8080)
        print(f"[OK] DebugServer 创建成功")

        # 测试初始化组件
        server._init_components()
        print(f"[OK] 组件初始化成功")

        # 测试获取状态
        status = server._get_status()
        print(f"[OK] 获取状态: {list(status.keys())}")

        # 停止服务器
        server.stop()
        print(f"[OK] 服务器停止成功")

        print("[OK] DebugServer 类测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] DebugServer 类测试失败: {e}\n")
        return False


def test_web_routes():
    """测试Web路由"""
    print("=" * 50)
    print("测试Web路由")
    print("=" * 50)

    try:
        from aiohttp import web
        from debug_server import DebugServer

        # 创建服务器实例
        server = DebugServer()

        # 检查路由处理器是否存在
        assert hasattr(server, 'handle_index'), "缺少 handle_index"
        assert hasattr(server, 'handle_websocket'), "缺少 handle_websocket"
        assert hasattr(server, 'handle_status'), "缺少 handle_status"
        assert hasattr(server, 'handle_history'), "缺少 handle_history"
        assert hasattr(server, 'handle_select_window'), "缺少 handle_select_window"
        assert hasattr(server, 'handle_select_region'), "缺少 handle_select_region"
        assert hasattr(server, 'handle_start'), "缺少 handle_start"
        assert hasattr(server, 'handle_stop'), "缺少 handle_stop"

        print("[OK] 所有路由处理器存在")

        print("[OK] Web路由测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] Web路由测试失败: {e}\n")
        return False


def test_static_files():
    """测试静态文件"""
    print("=" * 50)
    print("测试静态文件")
    print("=" * 50)

    static_dir = os.path.join(os.path.dirname(__file__), "static")
    html_file = os.path.join(static_dir, "debug.html")

    if os.path.exists(static_dir):
        print(f"[OK] static 目录存在")
    else:
        print(f"[FAIL] static 目录不存在")
        return False

    if os.path.exists(html_file):
        print(f"[OK] debug.html 文件存在")

        # 读取文件内容
        with open(html_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # 检查关键内容
        checks = [
            ('WebSocket', 'WebSocket连接'),
            ('actionIcon', '动作图标'),
            ('startCapture', '开始捕获函数'),
            ('stopCapture', '停止捕获函数'),
        ]

        for keyword, desc in checks:
            if keyword in content:
                print(f"[OK] {desc}: 存在")
            else:
                print(f"[WARN] {desc}: 未找到")
    else:
        print(f"[FAIL] debug.html 文件不存在")
        return False

    print("[OK] 静态文件测试通过\n")
    return True


def main():
    """主测试函数"""
    print("\n" + "=" * 60)
    print("  调试服务器测试")
    print("=" * 60 + "\n")

    results = []

    # 运行所有测试
    tests = [
        ("导入测试", test_imports),
        ("AnalysisResult类", test_analysis_result),
        ("屏幕捕获模块", test_screen_capture),
        ("视频分析模块", test_video_analyzer),
        ("DebugServer类", test_debug_server_class),
        ("Web路由", test_web_routes),
        ("静态文件", test_static_files),
    ]

    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"[FAIL] {name} 测试异常: {e}\n")
            results.append((name, False))

    # 打印总结
    print("\n" + "=" * 60)
    print("  测试总结")
    print("=" * 60)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "[PASS]" if result else "[FAIL]"
        print(f"  {status} {name}")

    print(f"\n  通过: {passed}/{total}")

    if passed == total:
        print("\n  [SUCCESS] 所有测试通过！")
        print("\n  启动调试服务器:")
        print("    python debug_server.py")
        print("    或")
        print("    python debug_server.py --window \"哔哩哔哩\" --port 8080")
        return 0
    else:
        print("\n  [WARNING] 部分测试失败，请检查上述错误")
        return 1


if __name__ == "__main__":
    sys.exit(main())
