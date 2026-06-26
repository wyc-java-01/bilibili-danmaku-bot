"""
弹幕生成引擎
根据场景检测结果生成合适的弹幕，控制发送频率
支持智能冷却、场景组合判断、弹幕优先级系统
"""
import random
import time
import logging
from typing import Optional
from dataclasses import dataclass, field
from collections import Counter

from .scene_detector import SceneResult
from .song_recognizer import SongInfo

logger = logging.getLogger(__name__)


# ==================== 弹幕模板库 ====================
PRAISE_TEMPLATES = {
    "singing": [
        "唱得好好听！",
        "这声音太绝了",
        "耳朵要怀孕了",
        "好听哭了",
        "这也太好听了吧",
        "开口跪",
        "太好听了吧！",
        "声音好有感染力",
        "起鸡皮疙瘩了",
        "单曲循环预定",
        "这嗓音绝了",
        "好听好听好听！",
        "唱得真好！",
        "声音好有磁性",
        "被治愈了",
        "感动哭了",
        "这音色绝了",
        "太有才华了",
        "听不够啊",
        "再来一首！",
        "单曲循环了",
        "好听到飞起",
        "天籁之音",
        "耳朵要怀孕了",
        "太有感染力了",
        "这声音太美了",
        "听得入迷了",
        "太好听了",
        "好听死了",
        "被圈粉了",
    ],
    "erhu": [
        "这二胡拉得真好听！",
        "太有感觉了",
        "好厉害的二胡",
        "拉得太好了",
        "听得我眼泪都下来了",
        "这功底太强了",
        "二胡yyds",
        "太有韵味了",
        "听得入迷了",
        "这技术绝了",
        "二胡大师！",
        "拉得真有感情",
        "太好听了",
        "这水平绝了",
        "被感动了",
        "二胡拉得真棒",
        "太有才了",
        "听哭了",
        "太有感觉了",
        "这功底厉害",
        "二胡真好听",
        "拉得真好",
        "太有韵味了",
        "二胡绝了",
        "听入迷了",
        "好厉害",
        "太棒了",
        "二胡yyds",
        "这技术太强了",
        "被治愈了",
    ],
    "music": [
        "好好听！",
        "这音乐太棒了",
        "好有感觉",
        "氛围感拉满",
        "音乐好好听",
        "这氛围绝了",
        "太有感觉了",
        "音乐很棒",
        "好有氛围",
        "音乐太好了",
        "这音乐真棒",
        "氛围感十足",
        "音乐好有感觉",
        "太好听了",
        "音乐绝了",
    ],
    "song_identified": [
        "这是{song}吗？好好听！",
        "{song}！超喜欢这首歌",
        "哇{song}，经典！",
        "{song}太好听了",
        "是{song}！会唱会唱！",
        "{song}！我的最爱",
        "哇塞{song}！",
        "{song}！太经典了",
        "{song}！好想学",
        "{song}！单曲循环过",
    ],
    # 姿态相关的互动模板
    "hands_up": [
        "唱得太投入了！",
        "这状态绝了！",
        "太有激情了！",
        "嗨起来了！",
        "燃起来了！",
        "太有感染力了！",
        "这氛围太棒了！",
        "跟着一起嗨！",
        "太激动了！",
        "这热情绝了！",
    ],
    "body_sway": [
        "摇得真有感觉！",
        "跟着节奏摇起来！",
        "这律动太棒了！",
        "身体好协调！",
        "摇摆摇摆！",
        "节奏感太强了！",
        "这舞姿真好看！",
        "跟着一起摇！",
        "太有节奏感了！",
        "律动绝了！",
    ],
    "bow": [
        "太谦虚了！",
        "不用鞠躬！",
        "你最棒！",
        "太有礼貌了！",
        "感谢有你！",
        "辛苦了！",
        "太感动了！",
        "你值得！",
        "太谦逊了！",
        "真有礼貌！",
    ],
    # 组合场景模板
    "singing+hands_up": [
        "唱得太投入了！",
        "这激情绝了！",
        "太有感染力了！",
        "燃爆了！",
        "跟着一起嗨！",
    ],
    "erhu+body_sway": [
        "拉得真有感觉！",
        "这律动太棒了！",
        "跟着节奏摇！",
        "太有韵味了！",
        "二胡拉得真投入！",
    ],
}

COOL_TEMPLATES = [
    "太好听了",
    "好听",
    "厉害",
    "赞",
    "好棒",
]

# 弹幕优先级定义
PRIORITY_HIGH = 3      # 歌曲识别结果
PRIORITY_MEDIUM = 2    # 场景变化（开始唱歌/演奏）
PRIORITY_LOW = 1       # 持续场景的夸奖


@dataclass
class DanmakuMessage:
    """弹幕消息"""
    text: str
    scene: str
    confidence: float
    song: Optional[SongInfo] = None
    timestamp: float = 0
    priority: int = PRIORITY_LOW

    def __init__(self, text: str, scene: str = "", confidence: float = 0,
                 song: Optional[SongInfo] = None, priority: int = PRIORITY_LOW):
        self.text = text
        self.scene = scene
        self.confidence = confidence
        self.song = song
        self.timestamp = time.time()
        self.priority = priority


class DanmakuEngine:
    """
    弹幕决策引擎
    - 根据场景变化生成弹幕
    - 控制发送频率（防刷屏）
    - 避免重复弹幕
    - 支持智能冷却
    - 支持场景组合判断
    - 弹幕优先级系统
    """

    def __init__(self, cooldown: float = 8.0, max_length: int = 20, enabled: bool = False):
        self.cooldown = cooldown
        self.max_length = max_length
        self.send_enabled = enabled

        self._last_send_time: float = 0
        self._last_scene: str = "silence"
        self._last_song: Optional[SongInfo] = None
        self._last_text: str = ""
        self._scene_start_time: float = 0
        self._pending_messages: list[DanmakuMessage] = []

        # 智能冷却配置
        self._cooldown_config = {
            "song_identified": 5,    # 歌曲识别后缩短冷却
            "scene_change": 6,       # 场景变化时冷却
            "sustained_scene": 10,   # 持续场景延长冷却
            "default": 8,            # 默认冷却
        }

        # 历史记录（用于去重和统计）
        self._history: list[dict] = []
        self._history_max_size = 100

        # 统计信息
        self._stats = {
            "total_generated": 0,
            "total_sent": 0,
            "scene_counts": Counter(),
            "song_counts": Counter(),
        }

        # 回调：发送弹幕的函数
        self._send_callback = None

    def set_send_callback(self, callback):
        """设置弹幕发送回调"""
        self._send_callback = callback

    def process(self, scene_result: SceneResult, song_info: Optional[SongInfo] = None,
                pose_action: str = None) -> Optional[DanmakuMessage]:
        """
        处理场景检测结果，决定是否发送弹幕

        Args:
            scene_result: 场景检测结果
            song_info: 歌曲识别结果（可选）
            pose_action: 姿态动作（可选）

        Returns:
            DanmakuMessage 或 None
        """
        now = time.time()
        scene = scene_result.scene
        confidence = scene_result.confidence

        # 场景变化检测
        scene_changed = False
        if scene != self._last_scene:
            scene_changed = True
            self._scene_start_time = now
            self._last_scene = scene

        # 场景持续时间
        scene_duration = now - self._scene_start_time

        # 计算当前冷却时间
        current_cooldown = self._calculate_cooldown(scene, song_info, scene_changed)

        # 冷却检查
        if now - self._last_send_time < current_cooldown:
            return None

        # 根据场景生成弹幕（按优先级）
        message = None

        # 高优先级：识别到新歌曲
        if song_info and song_info != self._last_song:
            self._last_song = song_info
            message = self._generate_song_message(song_info)
            self._stats["song_counts"][str(song_info)] += 1

        # 中优先级：场景变化
        elif scene_changed and scene in ("singing", "erhu", "music"):
            message = self._generate_scene_change_message(scene, confidence)

        # 低优先级：持续场景 + 姿态组合
        elif scene in ("singing", "erhu") and scene_duration > 2.0 and confidence > 0.5:
            # 尝试组合场景
            if pose_action:
                combo_key = f"{scene}+{pose_action}"
                if combo_key in PRAISE_TEMPLATES:
                    message = self._generate_combo_message(combo_key, confidence)

            # 普通夸奖
            if not message:
                message = self._generate_praise(scene, confidence)

        # 其他音乐
        elif scene == "music" and scene_duration > 3.0 and confidence > 0.4:
            message = self._generate_praise(scene, confidence)

        if message:
            # 去重检查
            if message.text == self._last_text:
                return None

            # 24小时内重复检查
            if self._is_duplicate_in_history(message.text):
                return None

            self._last_send_time = now
            self._last_text = message.text

            # 记录历史
            self._record_history(message)

            # 更新统计
            self._stats["total_generated"] += 1
            self._stats["scene_counts"][scene] += 1

            logger.info(f"[弹幕生成] {message.text} (scene={scene}, conf={confidence:.2f}, priority={message.priority})")

            # 尝试发送
            if self._send_callback and self.send_enabled:
                try:
                    self._send_callback(message.text)
                    self._stats["total_sent"] += 1
                except Exception as e:
                    logger.error(f"弹幕发送失败: {e}")

        return message

    def _calculate_cooldown(self, scene: str, song_info: Optional[SongInfo],
                           scene_changed: bool) -> float:
        """
        智能计算冷却时间

        Args:
            scene: 当前场景
            song_info: 歌曲信息
            scene_changed: 场景是否变化

        Returns:
            冷却时间（秒）
        """
        # 歌曲识别后缩短冷却
        if song_info and song_info != self._last_song:
            return self._cooldown_config["song_identified"]

        # 场景变化时
        if scene_changed:
            return self._cooldown_config["scene_change"]

        # 持续场景延长冷却
        if scene in ("singing", "erhu"):
            return self._cooldown_config["sustained_scene"]

        return self._cooldown_config["default"]

    def _generate_praise(self, scene: str, confidence: float) -> DanmakuMessage:
        """生成夸奖弹幕"""
        templates = PRAISE_TEMPLATES.get(scene, COOL_TEMPLATES)
        text = random.choice(templates)
        text = text[:self.max_length]
        return DanmakuMessage(
            text=text,
            scene=scene,
            confidence=confidence,
            priority=PRIORITY_LOW,
        )

    def _generate_scene_change_message(self, scene: str, confidence: float) -> DanmakuMessage:
        """生成场景变化弹幕"""
        templates = PRAISE_TEMPLATES.get(scene, COOL_TEMPLATES)
        text = random.choice(templates)
        text = text[:self.max_length]
        return DanmakuMessage(
            text=text,
            scene=scene,
            confidence=confidence,
            priority=PRIORITY_MEDIUM,
        )

    def _generate_song_message(self, song: SongInfo) -> DanmakuMessage:
        """生成歌曲识别弹幕"""
        template = random.choice(PRAISE_TEMPLATES["song_identified"])
        text = template.format(song=str(song))
        text = text[:self.max_length]
        return DanmakuMessage(
            text=text,
            scene="singing",
            confidence=0.9,
            song=song,
            priority=PRIORITY_HIGH,
        )

    def _generate_combo_message(self, combo_key: str, confidence: float) -> DanmakuMessage:
        """生成组合场景弹幕"""
        templates = PRAISE_TEMPLATES.get(combo_key, [])
        if not templates:
            return None

        text = random.choice(templates)
        text = text[:self.max_length]
        return DanmakuMessage(
            text=text,
            scene=combo_key,
            confidence=confidence,
            priority=PRIORITY_MEDIUM,
        )

    def _record_history(self, message: DanmakuMessage):
        """记录弹幕历史"""
        self._history.append({
            "text": message.text,
            "scene": message.scene,
            "timestamp": message.timestamp,
            "priority": message.priority,
        })

        # 清理过期历史（超过24小时）
        cutoff_time = time.time() - 86400
        self._history = [h for h in self._history if h["timestamp"] > cutoff_time]

        # 限制历史大小
        if len(self._history) > self._history_max_size:
            self._history = self._history[-self._history_max_size:]

    def _is_duplicate_in_history(self, text: str) -> bool:
        """检查是否在24小时内重复"""
        cutoff_time = time.time() - 86400
        for record in self._history:
            if record["text"] == text and record["timestamp"] > cutoff_time:
                return True
        return False

    def get_status(self) -> dict:
        """获取引擎状态"""
        return {
            "last_scene": self._last_scene,
            "last_song": str(self._last_song) if self._last_song else None,
            "last_send": self._last_send_time,
            "cooldown_remaining": max(0, self.cooldown - (time.time() - self._last_send_time)),
            "send_enabled": self.send_enabled,
            "stats": self._stats.copy(),
        }

    def get_stats_report(self) -> str:
        """获取统计报告"""
        stats = self._stats
        report = [
            "=" * 40,
            "📊 弹幕引擎统计报告",
            "=" * 40,
            f"总生成弹幕: {stats['total_generated']}",
            f"总发送弹幕: {stats['total_sent']}",
            "",
            "场景分布:",
        ]

        for scene, count in stats["scene_counts"].most_common():
            report.append(f"  {scene}: {count}")

        if stats["song_counts"]:
            report.append("")
            report.append("识别歌曲:")
            for song, count in stats["song_counts"].most_common(5):
                report.append(f"  {song}: {count}")

        return "\n".join(report)
