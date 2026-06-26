"""
音频场景检测模块
检测当前音频场景：唱歌 / 二胡演奏 / 说话 / 静音
支持两种模式：
  1. 简易模式（默认）：基于能量+频谱特征的规则判断
  2. AI模式（需安装 tensorflow）：YAMNet 模型分类
"""
import numpy as np
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class SceneResult:
    """场景检测结果"""
    scene: str = "silence"          # singing / erhu / speech / music / silence
    confidence: float = 0.0         # 置信度 0~1
    energy: float = 0.0             # 音频能量
    spectral_centroid: float = 0.0  # 频谱质心
    zcr: float = 0.0                # 过零率
    details: dict = field(default_factory=dict)

    def __str__(self):
        return f"[{self.scene}] conf={self.confidence:.2f} energy={self.energy:.0f}"


class SimpleSceneDetector:
    """
    简易场景检测器
    基于音频特征（能量、频谱质心、过零率）的规则判断
    不依赖深度学习框架，CPU实时运行
    """

    def __init__(self,
                 energy_threshold: float = 300,
                 singing_threshold: float = 0.6,
                 instrument_threshold: float = 0.5):
        self.energy_threshold = energy_threshold
        self.singing_threshold = singing_threshold
        self.instrument_threshold = instrument_threshold
        self.sample_rate = 16000

        # 状态历史，用于平滑判断
        self._history: list[str] = []
        self._history_size = 5

    def detect(self, audio: np.ndarray, energy: float = 0) -> SceneResult:
        """
        检测音频场景
        audio: float32 归一化音频
        energy: 预计算的 RMS 能量（可选）
        """
        result = SceneResult()

        # 计算能量
        if energy <= 0:
            energy = float(np.sqrt(np.mean(audio ** 2)) * 32768)
        result.energy = energy

        # 静音判断
        if energy < self.energy_threshold:
            result.scene = "silence"
            result.confidence = 0.9
            self._history.clear()  # 静音时清空历史，避免残留投票
            return result

        # 计算音频特征
        result.spectral_centroid = self._spectral_centroid(audio)
        result.zcr = self._zero_crossing_rate(audio)

        # 基于特征的分类
        scene, confidence = self._classify(result)
        result.scene = scene
        result.confidence = confidence

        self._update_history(scene)

        # 用历史平滑结果
        result.scene = self._smooth_result()

        return result

    def _spectral_centroid(self, audio: np.ndarray) -> float:
        """频谱质心 - 高值表示高频成分多（如人声、弦乐）"""
        fft = np.abs(np.fft.rfft(audio))
        freqs = np.fft.rfftfreq(len(audio), 1.0 / self.sample_rate)
        if fft.sum() == 0:
            return 0
        return float(np.sum(freqs * fft) / np.sum(fft))

    def _zero_crossing_rate(self, audio: np.ndarray) -> float:
        """过零率 - 高值表示噪声或快速变化信号"""
        signs = np.sign(audio)
        crossings = np.sum(np.abs(np.diff(signs)) > 0)
        return float(crossings / len(audio))

    def _classify(self, result: SceneResult) -> tuple[str, float]:
        """
        基于特征规则分类

        特征参考范围：
        - 人声唱歌：频谱质心 500-2500Hz，过零率中等，能量高
        - 二胡演奏：频谱质心 800-3000Hz，过零率低，能量中高，持续性强
        - 普通说话：频谱质心 300-1500Hz，过零率中等
        - 背景音乐：频谱质心分布广
        """
        sc = result.spectral_centroid
        zcr = result.zcr
        energy = result.energy

        # 二胡特征：中高频持续音，过零率较低，能量稳定
        if 800 < sc < 3500 and zcr < 0.15 and energy > 500:
            confidence = min(1.0, (energy / 2000) * (1 - zcr / 0.15))
            if confidence > self.instrument_threshold:
                return "erhu", confidence

        # 唱歌特征：中频为主，能量较高
        if 400 < sc < 2800 and energy > 400:
            # 唱歌 vs 说话：唱歌通常能量更高，频谱更集中在中频
            singing_score = 0.0
            if 600 < sc < 2000:
                singing_score += 0.3
            if energy > 600:
                singing_score += 0.3
            if 0.03 < zcr < 0.12:
                singing_score += 0.2
            if energy > 800:
                singing_score += 0.2
            if singing_score > self.singing_threshold:
                return "singing", singing_score

        # 普通说话
        if 200 < sc < 2000 and energy > self.energy_threshold:
            confidence = min(1.0, energy / 1500)
            return "speech", confidence

        # 其他音乐
        if energy > self.energy_threshold:
            return "music", 0.4

        return "silence", 0.5

    def _update_history(self, scene: str):
        self._history.append(scene)
        if len(self._history) > self._history_size:
            self._history.pop(0)

    def _smooth_result(self) -> str:
        """用历史投票平滑结果，避免跳变"""
        if not self._history:
            return "silence"
        from collections import Counter
        counter = Counter(self._history)
        return counter.most_common(1)[0][0]


class YAMNetSceneDetector:
    """
    基于 Google YAMNet 的音频场景检测
    需要安装: tensorflow, tensorflow_hub
    """

    YAMNET_CLASSES = {
        "Singing": "singing",
        "Music": "music",
        "Plucked string instrument": "erhu",
        "Musical instrument": "music",
        "Speech": "speech",
        "Silence": "silence",
    }

    # YAMNet 类别 ID（可从 class map CSV 查到）
    SINGING_IDS = {56, 57, 58}  # Singing, Choir, Yodeling
    MUSIC_IDS = {0, 1, 2, 3, 4, 5}
    INSTRUMENT_IDS = {6, 7, 8, 9, 10, 11, 12, 13, 14, 15}

    def __init__(self):
        self.model = None
        self._load_model()

    def _load_model(self):
        try:
            import tensorflow as tf
            import tensorflow_hub as hub
            logger.info("正在加载 YAMNet 模型...")
            self.model = hub.load("https://tfhub.dev/google/yamnet/1")
            logger.info("YAMNet 模型加载完成")
        except ImportError:
            logger.warning("未安装 tensorflow，无法使用 YAMNet 检测器")
            raise

    def detect(self, audio: np.ndarray, energy: float = 0) -> SceneResult:
        """使用 YAMNet 检测音频场景"""
        result = SceneResult()
        if energy <= 0:
            energy = float(np.sqrt(np.mean(audio ** 2)) * 32768)
        result.energy = energy

        if energy < 100:
            result.scene = "silence"
            result.confidence = 0.9
            return result

        # YAMNet 要求 float32, 16kHz
        scores, embeddings, spectrogram = self.model(audio.astype(np.float32))
        scores = scores.numpy().mean(axis=0)  # 平均所有帧

        # 找最大分类
        top_idx = np.argsort(scores)[::-1][:10]

        scene = "unknown"
        confidence = 0.0

        for idx in top_idx:
            if idx in self.SINGING_IDS:
                scene = "singing"
                confidence = float(scores[idx])
                break
            elif idx in self.INSTRUMENT_IDS:
                scene = "erhu"
                confidence = float(scores[idx])
                break
            elif idx in self.MUSIC_IDS:
                scene = "music"
                confidence = float(scores[idx])
                break

        if scene == "unknown":
            scene = "speech"
            confidence = float(scores[top_idx[0]])

        result.scene = scene
        result.confidence = confidence
        return result


def create_detector(mode: str = "simple", **kwargs):
    """
    工厂函数：创建场景检测器
    mode: "simple" (规则) 或 "yamnet" (AI)
    """
    if mode == "yamnet":
        try:
            return YAMNetSceneDetector()
        except ImportError:
            logger.warning("YAMNet 不可用，回退到简易检测器")
            return SimpleSceneDetector(**kwargs)
    return SimpleSceneDetector(**kwargs)
