"""
最简单的调试服务器启动脚本
直接运行: python run_debug.py
"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 60)
print("  Bilibili Danmaku AI Bot - Debug Server")
print("=" * 60)
print()
print("Starting debug server...")
print("Open browser at: http://localhost:8080")
print("Press Ctrl+C to stop")
print()
print("=" * 60)
print()

# 启动调试服务器
try:
    from debug_server import DebugServer
    import asyncio

    # 创建服务器实例
    server = DebugServer(host="localhost", port=8080)

    # 启动服务器
    asyncio.run(server.start())

except KeyboardInterrupt:
    print("\nStopping debug server...")
except Exception as e:
    print(f"\nError: {e}")
    sys.exit(1)
