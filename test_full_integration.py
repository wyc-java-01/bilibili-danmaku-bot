"""
完整功能集成测试
检查所有模块的导入、配置、功能完整性
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import time

def test_config_module():
    """测试配置模块"""
    print("=" * 50)
    print("测试配置模块")
    print("=" * 50)

    try:
        from config.settings import (
            ROOM_ID, SESSDATA, BILI_JCT, BUVID3,
            STREAM_URL, AUDIO_SAMPLE_RATE, AUDIO_CHANNELS,
            ENERGY_THRESHOLD, SINGING_THRESHOLD, INSTRUMENT_THRESHOLD,
            DANMAKU_COOLDOWN, DANMAKU_MAX_LENGTH, SEND_ENABLED,
            ACRCLOUD_HOST, ACRCLOUD_ACCESS_KEY, ACRCLOUD_ACCESS_SECRET,
            VIDEO_ANALYSIS_ENABLED, VIDEO_FRAME_INTERVAL, VIDEO_MODEL_COMPLEXITY,
            LOG_LEVEL,
            validate_config, get_acrcloud_config, is_acrcloud_configured
        )

        print(f"[OK] ROOM_ID: {ROOM_ID}")
        print(f"[OK] AUDIO_SAMPLE_RATE: {AUDIO_SAMPLE_RATE}")
        print(f"[OK] ENERGY_THRESHOLD: {ENERGY_THRESHOLD}")
        print(f"[OK] DANMAKU_COOLDOWN: {DANMAKU_COOLDOWN}")

        # 测试配置验证函数
        is_valid, warnings, errors = validate_config()
        print(f"[OK] validate_config() 可用: is_valid={is_valid}")

        # 测试ACRCloud配置函数
        acrcloud_configured = is_acrcloud_configured()
        print(f"[OK] is_acrcloud_configured(): {acrcloud_configured}")

        config = get_acrcloud_config()
        print(f"[OK] get_acrcloud_config(): {list(config.keys())}")

        print("[OK] 配置模块测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] 配置模块测试失败: {e}\n")
        return False


def test_audio_capture_module():
    """测试音频捕获模块"""
    print("=" * 50)
    print("测试音频捕获模块")
    print("=" * 50)

    try:
        from modules.audio_capture import AudioCapture, AudioBuffer

        # 测试AudioBuffer
        buf = AudioBuffer(buffer_seconds=2.0, sample_rate=16000)
        buf.push(np.zeros(16000, dtype=np.float32))
        energy = buf.energy()
        print(f"[OK] AudioBuffer 可用: energy={energy:.1f}")

        # 测试AudioCapture类定义
        assert hasattr(AudioCapture, 'start'), "AudioCapture缺少start方法"
        assert hasattr(AudioCapture, 'stop'), "AudioCapture缺少stop方法"
        assert hasattr(AudioCapture, 'add_callback'), "AudioCapture缺少add_callback方法"
        print("[OK] AudioCapture 类定义完整")

        print("[OK] 音频捕获模块测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] 音频捕获模块测试失败: {e}\n")
        return False


def test_scene_detector_module():
    """测试场景检测模块"""
    print("=" * 50)
    print("测试场景检测模块")
    print("=" * 50)

    try:
        from modules.scene_detector import (
            SimpleSceneDetector, YAMNetSceneDetector,
            SceneResult, create_detector
        )

        # 测试SimpleSceneDetector
        detector = SimpleSceneDetector(energy_threshold=300)
        audio = np.random.randn(16000).astype(np.float32) * 0.5
        result = detector.detect(audio)
        print(f"[OK] SimpleSceneDetector 可用: scene={result.scene}")

        # 测试SceneResult
        assert hasattr(SceneResult, 'scene'), "SceneResult缺少scene属性"
        assert hasattr(SceneResult, 'confidence'), "SceneResult缺少confidence属性"
        print("[OK] SceneResult 类定义完整")

        # 测试工厂函数
        detector2 = create_detector("simple")
        print(f"[OK] create_detector('simple') 可用")

        print("[OK] 场景检测模块测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] 场景检测模块测试失败: {e}\n")
        return False


def test_song_recognizer_module():
    """测试歌曲识别模块"""
    print("=" * 50)
    print("测试歌曲识别模块")
    print("=" * 50)

    try:
        from modules.song_recognizer import (
            ACRCloudRecognizer, MockSongRecognizer,
            SongInfo, create_recognizer
        )

        # 测试SongInfo
        song = SongInfo(title="测试歌曲", artist="测试歌手")
        print(f"[OK] SongInfo 可用: {song}")

        # 测试MockSongRecognizer
        mock = MockSongRecognizer()
        result = mock.recognize(np.zeros(16000, dtype=np.float32))
        print(f"[OK] MockSongRecognizer 可用: result={result}")

        # 测试工厂函数
        recognizer = create_recognizer("mock")
        print(f"[OK] create_recognizer('mock') 可用")

        print("[OK] 歌曲识别模块测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] 歌曲识别模块测试失败: {e}\n")
        return False


def test_danmaku_engine_module():
    """测试弹幕引擎模块"""
    print("=" * 50)
    print("测试弹幕引擎模块")
    print("=" * 50)

    try:
        from modules.danmaku_engine import (
            DanmakuEngine, DanmakuMessage,
            PRAISE_TEMPLATES, COOL_TEMPLATES,
            PRIORITY_HIGH, PRIORITY_MEDIUM, PRIORITY_LOW
        )
        from modules.scene_detector import SceneResult
        from modules.song_recognizer import SongInfo

        # 测试DanmakuEngine
        engine = DanmakuEngine(cooldown=0, enabled=False)
        sent_messages = []
        engine.set_send_callback(lambda t: sent_messages.append(t))

        # 测试场景处理
        result = SceneResult(scene="singing", confidence=0.8, energy=600)
        msg = engine.process(result)
        print(f"[OK] DanmakuEngine.process() 可用: msg={msg}")

        # 测试歌曲识别
        song = SongInfo(title="青花瓷", artist="周杰伦")
        msg = engine.process(result, song_info=song)
        print(f"[OK] DanmakuEngine.process() with song 可用: msg={msg}")

        # 测试优先级
        print(f"[OK] 优先级定义: HIGH={PRIORITY_HIGH}, MEDIUM={PRIORITY_MEDIUM}, LOW={PRIORITY_LOW}")

        # 测试模板
        print(f"[OK] 弹幕模板: {len(PRAISE_TEMPLATES)} 类")

        # 测试统计
        status = engine.get_status()
        print(f"[OK] get_status() 可用: {list(status.keys())}")

        print("[OK] 弹幕引擎模块测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] 弹幕引擎模块测试失败: {e}\n")
        return False


def test_live_connector_module():
    """测试直播连接模块"""
    print("=" * 50)
    print("测试直播连接模块")
    print("=" * 50)

    try:
        from modules.live_connector import (
            BiliLiveConnector, SimpleStreamUrlGetter
        )

        # 测试类定义
        assert hasattr(BiliLiveConnector, 'connect'), "BiliLiveConnector缺少connect方法"
        assert hasattr(BiliLiveConnector, 'disconnect'), "BiliLiveConnector缺少disconnect方法"
        assert hasattr(BiliLiveConnector, 'send_danmaku'), "BiliLiveConnector缺少send_danmaku方法"
        assert hasattr(BiliLiveConnector, 'get_stream_url_ffmpeg'), "BiliLiveConnector缺少get_stream_url_ffmpeg方法"
        print("[OK] BiliLiveConnector 类定义完整")

        assert hasattr(SimpleStreamUrlGetter, 'get_stream_url'), "SimpleStreamUrlGetter缺少get_stream_url方法"
        assert hasattr(SimpleStreamUrlGetter, 'is_live'), "SimpleStreamUrlGetter缺少is_live方法"
        print("[OK] SimpleStreamUrlGetter 类定义完整")

        print("[OK] 直播连接模块测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] 直播连接模块测试失败: {e}\n")
        return False


def test_video_analyzer_module():
    """测试视频分析模块"""
    print("=" * 50)
    print("测试视频分析模块")
    print("=" * 50)

    try:
        from modules.video_analyzer import (
            VideoAnalyzer, PoseResult, PoseAction,
            create_video_analyzer
        )

        # 测试PoseAction枚举
        print(f"[OK] PoseAction 枚举: {[a.value for a in PoseAction]}")

        # 测试PoseResult
        result = PoseResult()
        print(f"[OK] PoseResult 可用: {result}")

        # 测试VideoAnalyzer类定义
        assert hasattr(VideoAnalyzer, 'analyze_frame'), "VideoAnalyzer缺少analyze_frame方法"
        assert hasattr(VideoAnalyzer, 'draw_landmarks'), "VideoAnalyzer缺少draw_landmarks方法"
        assert hasattr(VideoAnalyzer, 'release'), "VideoAnalyzer缺少release方法"
        print("[OK] VideoAnalyzer 类定义完整")

        print("[OK] 视频分析模块测试通过（注意：需要mediapipe才能实际运行）\n")
        return True
    except Exception as e:
        print(f"[FAIL] 视频分析模块测试失败: {e}\n")
        return False


def test_main_module():
    """测试主模块"""
    print("=" * 50)
    print("测试主模块")
    print("=" * 50)

    try:
        from main import DanmakuBot

        # 测试类定义
        assert hasattr(DanmakuBot, 'run'), "DanmakuBot缺少run方法"
        assert hasattr(DanmakuBot, 'run_demo'), "DanmakuBot缺少run_demo方法"
        assert hasattr(DanmakuBot, 'stop'), "DanmakuBot缺少stop方法"
        assert hasattr(DanmakuBot, 'get_stream_url'), "DanmakuBot缺少get_stream_url方法"
        assert hasattr(DanmakuBot, '_on_audio_frame'), "DanmakuBot缺少_on_audio_frame方法"
        assert hasattr(DanmakuBot, '_print_stats'), "DanmakuBot缺少_print_stats方法"
        print("[OK] DanmakuBot 类定义完整")

        print("[OK] 主模块测试通过（注意：初始化需要配置）\n")
        return True
    except Exception as e:
        print(f"[FAIL] 主模块测试失败: {e}\n")
        return False


def test_integration():
    """集成测试"""
    print("=" * 50)
    print("集成测试")
    print("=" * 50)

    try:
        # 测试完整的处理流程
        from modules.scene_detector import SimpleSceneDetector, SceneResult
        from modules.song_recognizer import SongInfo
        from modules.danmaku_engine import DanmakuEngine

        # 创建组件
        detector = SimpleSceneDetector(energy_threshold=300)
        engine = DanmakuEngine(cooldown=0, enabled=False)

        # 模拟音频处理
        audio = np.random.randn(16000).astype(np.float32) * 0.5
        scene_result = detector.detect(audio)
        print(f"[OK] 场景检测: {scene_result}")

        # 模拟弹幕生成
        song = SongInfo(title="测试歌曲", artist="测试歌手")
        msg = engine.process(scene_result, song_info=song)
        print(f"[OK] 弹幕生成: {msg}")

        # 测试组合场景
        msg = engine.process(scene_result, song_info=song, pose_action="hands_up")
        print(f"[OK] 组合场景: {msg}")

        print("[OK] 集成测试通过\n")
        return True
    except Exception as e:
        print(f"[FAIL] 集成测试失败: {e}\n")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 60)
    print("  B站直播间弹幕AI机器人 - 完整功能测试")
    print("=" * 60 + "\n")

    results = []

    # 运行所有测试
    tests = [
        ("配置模块", test_config_module),
        ("音频捕获模块", test_audio_capture_module),
        ("场景检测模块", test_scene_detector_module),
        ("歌曲识别模块", test_song_recognizer_module),
        ("弹幕引擎模块", test_danmaku_engine_module),
        ("直播连接模块", test_live_connector_module),
        ("视频分析模块", test_video_analyzer_module),
        ("主模块", test_main_module),
        ("集成测试", test_integration),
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
        return 0
    else:
        print("\n  [WARNING] 部分测试失败，请检查上述错误")
        return 1


if __name__ == "__main__":
    sys.exit(main())
