"""
快速验证脚本 - 测试核心逻辑（不需要FFmpeg和直播流）
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import time

from modules.scene_detector import SimpleSceneDetector, SceneResult
from modules.danmaku_engine import DanmakuEngine, DanmakuMessage
from modules.song_recognizer import SongInfo

def test_scene_detector():
    """测试场景检测器"""
    print("=" * 40)
    print("测试场景检测器")
    print("=" * 40)

    detector = SimpleSceneDetector(energy_threshold=300)
    sr = 16000

    # 1. 静音
    silence = np.zeros(sr, dtype=np.float32)
    result = detector.detect(silence)
    print(f"静音 -> {result}")
    assert result.scene == "silence", f"期望 silence，实际 {result.scene}"

    # 2. 模拟唱歌（中频正弦波 + 谐波）
    t = np.linspace(0, 1.0, sr, dtype=np.float32)
    singing = (0.3 * np.sin(2 * np.pi * 440 * t) +
               0.2 * np.sin(2 * np.pi * 880 * t) +
               0.1 * np.sin(2 * np.pi * 1320 * t))
    singing = (singing * 3000 / 32768).astype(np.float32)  # 归一化，高能量
    result = detector.detect(singing)
    print(f"模拟唱歌 -> {result}")

    # 3. 模拟乐器（高频持续音）
    t = np.linspace(0, 1.0, sr, dtype=np.float32)
    instrument = (0.4 * np.sin(2 * np.pi * 1200 * t) +
                  0.3 * np.sin(2 * np.pi * 2400 * t) +
                  0.1 * np.sin(2 * np.pi * 3600 * t))
    instrument = (instrument * 2500 / 32768).astype(np.float32)
    result = detector.detect(instrument)
    print(f"模拟乐器 -> {result}")

    print("[OK] 场景检测器测试通过\n")


def test_danmaku_engine():
    """测试弹幕引擎"""
    print("=" * 40)
    print("测试弹幕引擎")
    print("=" * 40)

    engine = DanmakuEngine(cooldown=0, enabled=False)  # 测试时关闭冷却和发送
    sent_messages = []
    engine.set_send_callback(lambda t: sent_messages.append(t))

    # 1. 静音不生成弹幕
    result = SceneResult(scene="silence", confidence=0.9, energy=100)
    msg = engine.process(result)
    print(f"静音 -> 弹幕: {msg}")
    assert msg is None

    # 2. 唱歌场景（持续3秒模拟）
    for i in range(4):
        result = SceneResult(scene="singing", confidence=0.7, energy=600)
        msg = engine.process(result)
        time.sleep(0.01)

    if msg:
        print(f"唱歌 -> 弹幕: {msg.text}")
    else:
        print(f"唱歌 -> 无弹幕（冷却中）")

    # 3. 歌曲识别
    song = SongInfo(title="青花瓷", artist="周杰伦")
    result = SceneResult(scene="singing", confidence=0.8, energy=700)
    msg = engine.process(result, song_info=song)
    if msg:
        print(f"识别歌曲 -> 弹幕: {msg.text}")
    else:
        print(f"识别歌曲 -> 无弹幕（去重）")

    print("[OK] 弹幕引擎测试通过\n")


def test_audio_buffer():
    """测试音频缓冲区"""
    print("=" * 40)
    print("测试音频缓冲区")
    print("=" * 40)

    from modules.audio_capture import AudioBuffer

    buf = AudioBuffer(buffer_seconds=2.0, sample_rate=16000)

    # 推入静音
    buf.push(np.zeros(16000, dtype=np.float32))
    print(f"静音能量: {buf.energy():.1f}")
    assert buf.energy() < 10

    # 推入有声音的
    audio = np.random.randn(16000).astype(np.float32) * 0.5
    buf.push(audio)
    print(f"有声音能量: {buf.energy():.0f}")
    assert buf.energy() > 100

    print("[OK] 音频缓冲区测试通过\n")


if __name__ == "__main__":
    print("[BOT] B站弹幕AI机器人 - 核心逻辑验证\n")

    test_audio_buffer()
    test_scene_detector()
    test_danmaku_engine()

    print("=" * 40)
    print("[OK] 所有核心测试通过！")
    print("=" * 40)
    print("\n下一步:")
    print("  1. 安装 FFmpeg: sudo apt install ffmpeg")
    print("  2. 编辑 config/settings.py 填入直播间号")
    print("  3. 演示模式: python main.py --demo <音频文件>")
    print("  4. 实时模式: python main.py --room <房间号>")
