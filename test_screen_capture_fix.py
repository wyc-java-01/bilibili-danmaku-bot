"""
测试屏幕捕获修复
验证Windows图形API错误处理
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import time
import threading

def test_screen_capture():
    """测试屏幕捕获"""
    print("=" * 50)
    print("测试屏幕捕获模块")
    print("=" * 50)

    try:
        from modules.screen_capture import ScreenCapture, ScreenRegion

        # 创建实例
        capture = ScreenCapture(fps=5)  # 降低帧率
        print("[OK] ScreenCapture 创建成功")

        # 测试区域
        region = ScreenRegion(left=0, top=0, width=800, height=600)
        capture.set_region(region)
        print(f"[OK] 设置区域: {region.to_dict()}")

        # 统计
        frame_count = 0
        error_count = 0
        errors = []

        def on_frame(frame, timestamp):
            nonlocal frame_count
            frame_count += 1
            if frame_count % 10 == 0:
                print(f"  [帧 {frame_count}] 大小: {frame.shape}")

        def on_error(error_msg):
            nonlocal error_count
            error_count += 1
            errors.append(error_msg)
            print(f"  [错误 {error_count}] {error_msg}")

        # 注册回调
        capture.add_callback(on_frame)
        capture.add_error_callback(on_error)
        print("[OK] 回调注册成功")

        # 开始捕获（短时间测试）
        print("\n开始捕获（5秒测试）...")
        capture.start(region)

        # 等待5秒
        time.sleep(5)

        # 停止捕获
        capture.stop()
        print(f"\n[OK] 捕获完成")
        print(f"  总帧数: {frame_count}")
        print(f"  错误数: {error_count}")

        if errors:
            print(f"  错误详情:")
            for i, err in enumerate(errors[:5], 1):
                print(f"    {i}. {err}")

        if frame_count > 0:
            print("[PASS] 屏幕捕获测试通过")
            return True
        else:
            print("[FAIL] 未捕获到帧")
            return False

    except Exception as e:
        print(f"[FAIL] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_window_find():
    """测试窗口查找"""
    print("\n" + "=" * 50)
    print("测试窗口查找")
    print("=" * 50)

    try:
        from modules.screen_capture import find_window_by_title, find_all_browser_windows

        # 查找所有浏览器窗口
        print("查找浏览器窗口...")
        windows = find_all_browser_windows()

        if windows:
            print(f"[OK] 找到 {len(windows)} 个浏览器窗口:")
            for i, win in enumerate(windows[:5], 1):
                print(f"  {i}. {win['title'][:50]}...")
                print(f"     位置: ({win['left']}, {win['top']}) 大小: {win['width']}x{win['height']}")
        else:
            print("[WARN] 未找到浏览器窗口")

        # 尝试查找特定窗口
        print("\n查找包含 '哔哩哔哩' 的窗口...")
        window = find_window_by_title("哔哩哔哩")

        if window:
            print(f"[OK] 找到窗口: {window['title']}")
            print(f"  位置: ({window['left']}, {window['top']})")
            print(f"  大小: {window['width']}x{window['height']}")
            return True
        else:
            print("[WARN] 未找到哔哩哔哩窗口")
            print("  提示: 请确保浏览器窗口可见（不能最小化）")
            return False

    except Exception as e:
        print(f"[FAIL] 测试失败: {e}")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 60)
    print("  屏幕捕获修复测试")
    print("=" * 60)

    results = []

    # 测试窗口查找
    results.append(("窗口查找", test_window_find()))

    # 测试屏幕捕获
    results.append(("屏幕捕获", test_screen_capture()))

    # 打印总结
    print("\n" + "=" * 60)
    print("  测试总结")
    print("=" * 60)

    for name, result in results:
        status = "[PASS]" if result else "[FAIL]"
        print(f"  {status} {name}")

    passed = sum(1 for _, r in results if r)
    total = len(results)

    print(f"\n  通过: {passed}/{total}")

    if passed == total:
        print("\n  [SUCCESS] 所有测试通过！")
        print("\n  现在可以启动调试服务器:")
        print("    python run_debug.py")
    else:
        print("\n  [WARNING] 部分测试失败")
        print("\n  可能的解决方案:")
        print("    1. 确保浏览器窗口可见（不能最小化）")
        print("    2. 检查是否有其他程序占用屏幕捕获")
        print("    3. 降低帧率: python debug_server.py --fps 5")

    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
