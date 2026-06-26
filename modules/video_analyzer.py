"""
视频姿态分析模块
使用 MediaPipe Pose 检测主播动作
作为可选功能，用于辅助决策引擎判断主播状态
"""
import logging
import time
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

logger = logging.getLogger(__name__)


class PoseAction(Enum):
    """检测到的姿态动作"""
    UNKNOWN = "unknown"
    HANDS_UP = "hands_up"           # 双手举起
    BODY_SWAY = "body_sway"         # 身体摇摆
    BOW = "bow"                     # 鞠躬
    STANDING = "standing"           # 站立
    SITTING = "sitting"             # 坐着
    WAVING = "waving"               # 挥手
    PLAYING_INSTRUMENT = "playing_instrument"  # 乐器演奏


@dataclass
class PoseResult:
    """姿态检测结果"""
    action: PoseAction = PoseAction.UNKNOWN
    confidence: float = 0.0
    landmarks: dict = field(default_factory=dict)
    timestamp: float = 0.0

    def __str__(self):
        return f"[{self.action.value}] conf={self.confidence:.2f}"


class VideoAnalyzer:
    """
    视频姿态分析器
    使用 MediaPipe Pose Landmarker 进行实时姿态检测
    """

    def __init__(self, model_complexity: int = 0,
                 min_detection_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5):
        """
        初始化视频分析器

        Args:
            model_complexity: 模型复杂度 (0=lite, 1=full, 2=heavy)
            min_detection_confidence: 最小检测置信度
            min_tracking_confidence: 最小跟踪置信度
        """
        self.model_complexity = model_complexity
        self.min_detection_confidence = min_detection_confidence
        self.min_tracking_confidence = min_tracking_confidence

        self._pose = None
        self._mp_pose = None
        self._mp_drawing = None
        self._initialized = False

        # 状态历史，用于平滑判断
        self._action_history: list[PoseAction] = []
        self._history_size = 5

        # 姿态阈值
        self._hands_up_threshold = 0.7      # 手腕高于肩膀的比例
        self._body_sway_threshold = 0.05    # 身体摇摆的位移阈值
        self._bow_threshold = 0.3           # 鞠躬的弯曲阈值
        self._instrument_threshold = 0.6    # 乐器演奏的阈值

        # 上一帧的关键点，用于计算动作
        self._prev_landmarks = None
        self._prev_timestamp = 0

        # 历史关键点数据（用于动态动作检测）
        self._landmark_history: list[dict] = []
        self._landmark_history_size = 30  # 保存最近30帧（约3秒）

        # 乐器演奏检测参数
        self._instrument_detection_window = 10  # 检测窗口大小
        self._instrument_min_oscillations = 3   # 最小振荡次数
        self._instrument_amplitude_threshold = 0.05  # 振幅阈值

        self._init_model()

    def _init_model(self):
        """初始化 MediaPipe 模型"""
        try:
            import mediapipe as mp
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision

            # 使用新的API - 让MediaPipe自动下载模型
            base_options = python.BaseOptions(model_asset_path='pose_landmarker_lite.task')
            options = vision.PoseLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.VIDEO,
                num_poses=1,
                min_pose_detection_confidence=self.min_detection_confidence,
                min_pose_presence_confidence=self.min_detection_confidence,
                min_tracking_confidence=self.min_tracking_confidence,
                output_segmentation_masks=False,
            )

            self._pose = vision.PoseLandmarker.create_from_options(options)
            self._initialized = True
            logger.info(f"MediaPipe Pose 初始化成功 (complexity={self.model_complexity})")

        except ImportError:
            logger.error("未安装 mediapipe，请运行: pip install mediapipe")
            raise
        except Exception as e:
            logger.error(f"MediaPipe 初始化失败: {e}")
            raise

    def analyze_frame(self, frame) -> PoseResult:
        """
        分析单帧图像

        Args:
            frame: BGR格式的图像 (numpy.ndarray)

        Returns:
            PoseResult: 姿态检测结果
        """
        if not self._initialized:
            return PoseResult()

        import cv2
        import numpy as np
        import mediapipe as mp

        try:
            # 转换为RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, _ = frame.shape

            # 创建MediaPipe Image
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

            # 检测姿态
            timestamp_ms = int(time.time() * 1000)
            result = self._pose.detect_for_video(mp_image, timestamp_ms)

            if not result.pose_landmarks:
                return PoseResult(action=PoseAction.UNKNOWN, confidence=0.0)

            # 提取关键点
            landmarks = result.pose_landmarks[0]

            # 转换为字典格式
            landmark_dict = {}
            for idx, landmark in enumerate(landmarks):
                landmark_dict[idx] = {
                    'x': landmark.x,
                    'y': landmark.y,
                    'z': landmark.z,
                    'visibility': landmark.visibility,
                }

            # 分析动作
            action, confidence = self._analyze_pose(landmark_dict)

            # 更新历史
            self._update_history(action)

            # 平滑结果
            smoothed_action = self._smooth_action()

            result = PoseResult(
                action=smoothed_action,
                confidence=confidence,
                landmarks=landmark_dict,
                timestamp=time.time(),
            )

            # 保存历史关键点数据
            self._landmark_history.append({
                "landmarks": landmark_dict,
                "timestamp": time.time(),
            })
            if len(self._landmark_history) > self._landmark_history_size:
                self._landmark_history.pop(0)

            self._prev_landmarks = landmark_dict
            return result

        except Exception as e:
            logger.error(f"姿态分析失败: {e}")
            return PoseResult()

    def _analyze_pose(self, landmarks: dict) -> tuple[PoseAction, float]:
        """
        分析姿态动作

        Args:
            landmarks: 关键点字典

        Returns:
            (动作, 置信度)
        """
        import numpy as np

        # 关键点索引 (MediaPipe Pose)
        # 0: 鼻子
        # 11: 左肩, 12: 右肩
        # 13: 左肘, 14: 右肘
        # 15: 左腕, 16: 右腕
        # 23: 左髋, 24: 右髋
        # 25: 左膝, 26: 右膝
        # 27: 左踝, 28: 右踝

        try:
            # 获取关键点
            nose = landmarks.get(0, {})
            left_shoulder = landmarks.get(11, {})
            right_shoulder = landmarks.get(12, {})
            left_elbow = landmarks.get(13, {})
            right_elbow = landmarks.get(14, {})
            left_wrist = landmarks.get(15, {})
            right_wrist = landmarks.get(16, {})
            left_hip = landmarks.get(23, {})
            right_hip = landmarks.get(24, {})
            left_knee = landmarks.get(25, {})
            right_knee = landmarks.get(26, {})
            left_ankle = landmarks.get(27, {})
            right_ankle = landmarks.get(28, {})

            # 检查关键点可见性
            required_points = [left_shoulder, right_shoulder, left_wrist, right_wrist]
            if not all(required_points):
                return PoseAction.UNKNOWN, 0.0

            # 计算平均位置
            shoulder_y = (left_shoulder.get('y', 0) + right_shoulder.get('y', 0)) / 2
            shoulder_x = (left_shoulder.get('x', 0) + right_shoulder.get('x', 0)) / 2
            wrist_y = (left_wrist.get('y', 0) + right_wrist.get('y', 0)) / 2
            wrist_x = (left_wrist.get('x', 0) + right_wrist.get('x', 0)) / 2
            hip_y = (left_hip.get('y', 0) + right_hip.get('y', 0)) / 2
            hip_x = (left_hip.get('x', 0) + right_hip.get('x', 0)) / 2
            knee_y = (left_knee.get('y', 0) + right_knee.get('y', 0)) / 2
            ankle_y = (left_ankle.get('y', 0) + right_ankle.get('y', 0)) / 2

            # 计算身体各部分的角度
            def calculate_angle(p1, p2, p3):
                """计算三点之间的角度"""
                import math
                v1 = [p1['x'] - p2['x'], p1['y'] - p2['y']]
                v2 = [p3['x'] - p2['x'], p3['y'] - p2['y']]
                angle = math.atan2(v2[1], v2[0]) - math.atan2(v1[1], v1[0])
                angle = abs(math.degrees(angle))
                if angle > 180:
                    angle = 360 - angle
                return angle

            # 计算手臂角度
            left_arm_angle = calculate_angle(left_shoulder, left_elbow, left_wrist) if left_elbow else 0
            right_arm_angle = calculate_angle(right_shoulder, right_elbow, right_wrist) if right_elbow else 0

            # 计算腿部角度
            left_leg_angle = calculate_angle(left_hip, left_knee, left_ankle) if left_knee and left_ankle else 0
            right_leg_angle = calculate_angle(right_hip, right_knee, right_ankle) if right_knee and right_ankle else 0

            # 计算身体倾斜度
            body_tilt = abs(shoulder_x - hip_x) / max(0.01, abs(shoulder_y - hip_y))

            # 计算各个动作的得分
            scores = {
                PoseAction.HANDS_UP: 0.0,
                PoseAction.BODY_SWAY: 0.0,
                PoseAction.BOW: 0.0,
                PoseAction.STANDING: 0.0,
                PoseAction.SITTING: 0.0,
                PoseAction.WAVING: 0.0,
                PoseAction.PLAYING_INSTRUMENT: 0.0,
            }

            # 1. 检测双手举起
            # 手腕高于肩膀（y坐标更小表示更高）
            left_hand_up = left_wrist.get('y', 1) < left_shoulder.get('y', 0)
            right_hand_up = right_wrist.get('y', 1) < right_shoulder.get('y', 0)

            if left_hand_up and right_hand_up:
                scores[PoseAction.HANDS_UP] = 0.9
            elif left_hand_up or right_hand_up:
                scores[PoseAction.HANDS_UP] = 0.6

            # 检测手臂伸直
            if left_arm_angle > 150 and right_arm_angle > 150:
                scores[PoseAction.HANDS_UP] += 0.1

            # 2. 检测挥手
            # 单手举起且手臂角度变化
            if (left_hand_up and not right_hand_up) or (right_hand_up and not left_hand_up):
                if self._prev_landmarks:
                    # 检查手腕位置变化
                    prev_left_wrist = self._prev_landmarks.get(15, {})
                    prev_right_wrist = self._prev_landmarks.get(16, {})

                    if prev_left_wrist and left_wrist:
                        dx = abs(left_wrist.get('x', 0) - prev_left_wrist.get('x', 0))
                        if dx > 0.05:  # 手腕水平移动超过5%
                            scores[PoseAction.WAVING] = 0.8

                    if prev_right_wrist and right_wrist:
                        dx = abs(right_wrist.get('x', 0) - prev_right_wrist.get('x', 0))
                        if dx > 0.05:
                            scores[PoseAction.WAVING] = 0.8

            # 3. 检测鞠躬
            # 鼻子相对于肩膀位置下降
            if nose and shoulder_y:
                bow_ratio = (nose.get('y', 0) - shoulder_y) / max(0.01, shoulder_y)
                if bow_ratio > 0.3:
                    scores[PoseAction.BOW] = min(1.0, bow_ratio * 2)

                # 检查身体前倾
                if body_tilt > 0.5:
                    scores[PoseAction.BOW] += 0.2

            # 4. 检测身体摇摆
            if self._prev_landmarks and self._prev_timestamp:
                # 计算肩膀水平位移
                prev_left_shoulder = self._prev_landmarks.get(11, {})
                prev_right_shoulder = self._prev_landmarks.get(12, {})

                if prev_left_shoulder and prev_right_shoulder:
                    prev_shoulder_x = (prev_left_shoulder.get('x', 0) + prev_right_shoulder.get('x', 0)) / 2
                    dx = abs(shoulder_x - prev_shoulder_x)
                    time_diff = time.time() - self._prev_timestamp

                    if time_diff > 0:
                        velocity = dx / time_diff
                        if velocity > 0.1:  # 移动速度超过10%/秒
                            scores[PoseAction.BODY_SWAY] = min(1.0, velocity * 5)

            # 5. 检测坐着
            if left_knee and right_knee and hip_y and knee_y:
                # 膝盖弯曲程度
                knee_hip_ratio = knee_y / max(0.01, hip_y)
                if knee_hip_ratio < 0.8:
                    scores[PoseAction.SITTING] = 0.7

                # 检查腿部角度
                if left_leg_angle > 0 and left_leg_angle < 120:
                    scores[PoseAction.SITTING] += 0.2
                if right_leg_angle > 0 and right_leg_angle < 120:
                    scores[PoseAction.SITTING] += 0.2

            # 6. 检测乐器演奏（动态动作）
            instrument_score = self._detect_instrument_playing(landmarks)
            if instrument_score > 0:
                scores[PoseAction.PLAYING_INSTRUMENT] = instrument_score

            # 7. 默认站立
            # 如果没有明显的其他动作，认为是站立
            if max(scores.values()) < 0.3:
                scores[PoseAction.STANDING] = 0.5

                # 检查身体是否直立
                if body_tilt < 0.2:
                    scores[PoseAction.STANDING] += 0.2

                # 检查腿部是否伸直
                if left_leg_angle > 160 and right_leg_angle > 160:
                    scores[PoseAction.STANDING] += 0.2

            # 选择得分最高的动作
            best_action = max(scores, key=scores.get)
            best_score = scores[best_action]

            # 如果得分太低，返回未知
            if best_score < 0.3:
                return PoseAction.UNKNOWN, best_score

            return best_action, min(1.0, best_score)

        except Exception as e:
            logger.debug(f"姿态分析计算错误: {e}")
            return PoseAction.UNKNOWN, 0.0

    def _detect_instrument_playing(self, current_landmarks: dict) -> float:
        """
        检测乐器演奏动作
        通过分析手腕和手肘的水平往复运动来判断

        Args:
            current_landmarks: 当前帧的关键点

        Returns:
            乐器演奏的置信度 (0.0-1.0)
        """
        try:
            # 检查历史数据是否足够
            if len(self._landmark_history) < self._instrument_detection_window:
                return 0.0

            # 获取最近的历史数据
            recent_history = self._landmark_history[-self._instrument_detection_window:]

            # 提取手腕和手肘的x坐标轨迹
            left_wrist_x = []
            right_wrist_x = []
            left_elbow_x = []
            right_elbow_x = []

            for entry in recent_history:
                landmarks = entry["landmarks"]

                # 左手腕
                left_wrist = landmarks.get(15, {})
                if left_wrist.get('visibility', 0) > 0.5:
                    left_wrist_x.append(left_wrist.get('x', 0))

                # 右手腕
                right_wrist = landmarks.get(16, {})
                if right_wrist.get('visibility', 0) > 0.5:
                    right_wrist_x.append(right_wrist.get('x', 0))

                # 左手肘
                left_elbow = landmarks.get(13, {})
                if left_elbow.get('visibility', 0) > 0.5:
                    left_elbow_x.append(left_elbow.get('x', 0))

                # 右手肘
                right_elbow = landmarks.get(14, {})
                if right_elbow.get('visibility', 0) > 0.5:
                    right_elbow_x.append(right_elbow.get('x', 0))

            # 检测往复运动
            def count_oscillations(positions):
                """计算振荡次数"""
                if len(positions) < 3:
                    return 0

                oscillations = 0
                direction = 0  # 0=未知, 1=向右, -1=向左

                for i in range(1, len(positions)):
                    diff = positions[i] - positions[i-1]

                    if abs(diff) < 0.01:  # 忽略微小变化
                        continue

                    current_direction = 1 if diff > 0 else -1

                    if direction != 0 and current_direction != direction:
                        oscillations += 1

                    direction = current_direction

                return oscillations

            # 计算振荡次数
            left_wrist_osc = count_oscillations(left_wrist_x)
            right_wrist_osc = count_oscillations(right_wrist_x)
            left_elbow_osc = count_oscillations(left_elbow_x)
            right_elbow_osc = count_oscillations(right_elbow_x)

            # 计算振幅
            def calculate_amplitude(positions):
                """计算振幅"""
                if len(positions) < 2:
                    return 0
                return max(positions) - min(positions)

            left_wrist_amp = calculate_amplitude(left_wrist_x)
            right_wrist_amp = calculate_amplitude(right_wrist_x)
            left_elbow_amp = calculate_amplitude(left_elbow_x)
            right_elbow_amp = calculate_amplitude(right_elbow_x)

            # 计算得分
            score = 0.0

            # 检查手腕的振荡
            if left_wrist_osc >= self._instrument_min_oscillations:
                score += 0.3
                if left_wrist_amp > self._instrument_amplitude_threshold:
                    score += 0.2

            if right_wrist_osc >= self._instrument_min_oscillations:
                score += 0.3
                if right_wrist_amp > self._instrument_amplitude_threshold:
                    score += 0.2

            # 检查手肘的振荡
            if left_elbow_osc >= self._instrument_min_oscillations:
                score += 0.2
                if left_elbow_amp > self._instrument_amplitude_threshold:
                    score += 0.1

            if right_elbow_osc >= self._instrument_min_oscillations:
                score += 0.2
                if right_elbow_amp > self._instrument_amplitude_threshold:
                    score += 0.1

            # 检查手腕和手肘的协调性
            if (left_wrist_osc >= self._instrument_min_oscillations and
                left_elbow_osc >= self._instrument_min_oscillations):
                score += 0.1

            if (right_wrist_osc >= self._instrument_min_oscillations and
                right_elbow_osc >= self._instrument_min_oscillations):
                score += 0.1

            # 限制得分范围
            score = min(1.0, score)

            # 调试日志
            if score > 0.3:
                logger.debug(f"乐器演奏检测: 左手手腕振荡={left_wrist_osc}, 右手手腕振荡={right_wrist_osc}, "
                           f"左手手肘振荡={left_elbow_osc}, 右手手肘振荡={right_elbow_osc}, "
                           f"得分={score:.2f}")

            return score

        except Exception as e:
            logger.debug(f"乐器演奏检测错误: {e}")
            return 0.0

    def _update_history(self, action: PoseAction):
        """更新动作历史"""
        self._action_history.append(action)
        if len(self._action_history) > self._history_size:
            self._action_history.pop(0)

    def _smooth_action(self) -> PoseAction:
        """使用历史投票平滑动作结果"""
        if not self._action_history:
            return PoseAction.UNKNOWN

        from collections import Counter
        counter = Counter(self._action_history)
        most_common = counter.most_common(1)[0]
        return most_common[0]

    def draw_landmarks(self, frame, result: PoseResult):
        """
        在图像上绘制姿态关键点（用于调试）

        Args:
            frame: BGR图像
            result: 姿态检测结果
        """
        if not self._initialized or not result.landmarks:
            return frame

        import cv2
        import numpy as np

        try:
            h, w, _ = frame.shape

            # 绘制关键点
            for idx, landmark in result.landmarks.items():
                x = int(landmark['x'] * w)
                y = int(landmark['y'] * h)
                visibility = landmark.get('visibility', 0)

                if visibility > 0.5:
                    cv2.circle(frame, (x, y), 5, (0, 255, 0), -1)

            # 绘制骨架连接
            connections = [
                (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),  # 手臂
                (11, 23), (12, 24), (23, 24),  # 躯干
                (23, 25), (25, 27), (24, 26), (26, 28),  # 腿部
            ]

            for start_idx, end_idx in connections:
                start = result.landmarks.get(start_idx, {})
                end = result.landmarks.get(end_idx, {})

                if start and end:
                    start_pos = (int(start['x'] * w), int(start['y'] * h))
                    end_pos = (int(end['x'] * w), int(end['y'] * h))
                    cv2.line(frame, start_pos, end_pos, (0, 255, 255), 2)

            # 显示动作标签
            label = f"{result.action.value} ({result.confidence:.2f})"
            cv2.putText(frame, label, (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)

            return frame

        except Exception as e:
            logger.error(f"绘制姿态关键点失败: {e}")
            return frame

    def release(self):
        """释放资源"""
        if self._pose:
            try:
                self._pose.close()
            except Exception as e:
                logger.debug(f"释放资源时出错（可忽略）: {e}")
            finally:
                self._initialized = False
                logger.info("VideoAnalyzer 资源已释放")


def create_video_analyzer(model_complexity: int = 0) -> Optional[VideoAnalyzer]:
    """
    工厂函数：创建视频分析器

    Args:
        model_complexity: 模型复杂度 (0=lite, 1=full, 2=heavy)

    Returns:
        VideoAnalyzer 或 None（如果初始化失败）
    """
    try:
        return VideoAnalyzer(model_complexity=model_complexity)
    except Exception as e:
        logger.error(f"创建视频分析器失败: {e}")
        return None
