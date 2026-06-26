"""
B站直播间弹幕AI机器人 - 配置文件
"""

# ==================== 直播间配置 ====================
ROOM_ID = 123456  # B站直播间ID（替换为实际房间号）

# B站登录凭证（发送弹幕需要）
# 获取方式：浏览器登录B站 → F12 → Application → Cookies
SESSDATA = ""       # 填入你的 SESSDATA
BILI_JCT = ""       # 填入你的 bili_jct（csrf token）
BUVID3 = ""         # 可选

# ==================== 直播流配置 ====================
# 直播流URL留空则自动从房间号获取
STREAM_URL = ""
STREAM_QUALITY = 0  # 画质：0=最高

# ==================== 音频分析配置 ====================
AUDIO_SAMPLE_RATE = 16000   # 采样率
AUDIO_CHANNELS = 1          # 单声道
ANALYSIS_INTERVAL = 2.0     # 每N秒分析一次音频
ENERGY_THRESHOLD = 300      # 音量能量阈值（低于此值视为静音）
SINGING_THRESHOLD = 0.6     # 唱歌置信度阈值
INSTRUMENT_THRESHOLD = 0.5  # 乐器置信度阈值

# ==================== 弹幕配置 ====================
DANMAKU_COOLDOWN = 8        # 弹幕冷却时间（秒），防刷屏
DANMAKU_MAX_LENGTH = 20     # 弹幕最大字数
SEND_ENABLED = False        # 是否真正发送弹幕（调试时关闭）

# ==================== ACRCloud 歌曲识别（可选）====================
ACRCLOUD_HOST = ""
ACRCLOUD_ACCESS_KEY = ""
ACRCLOUD_ACCESS_SECRET = ""

# ==================== 视频分析配置（可选）====================
VIDEO_ANALYSIS_ENABLED = False  # 是否启用视频姿态分析（默认关闭）
VIDEO_FRAME_INTERVAL = 1.0      # 视频帧提取间隔（秒）
VIDEO_MODEL_COMPLEXITY = 0      # MediaPipe模型复杂度：0=lite, 1=full, 2=heavy

# ==================== 视频捕获配置 ====================
VIDEO_CAPTURE_MODE = "screen"   # 捕获模式："screen"（屏幕捕获）或 "ffmpeg"（直播流）
VIDEO_FPS = 10                  # 视频帧率

# 屏幕捕获配置
SCREEN_WINDOW_TITLE = "哔哩哔哩"  # 窗口标题关键词
SCREEN_REGION = None            # 手动区域 {"left": 0, "top": 0, "width": 800, "height": 600}
SCREEN_AUTO_FIND = True         # 自动查找窗口
SCREEN_REGION_FILE = "config/screen_region.json"  # 区域配置保存文件

# FFmpeg视频配置
FFMPEG_VIDEO_ENABLED = False    # 是否启用FFmpeg视频提取
FFMPEG_VIDEO_WIDTH = 640        # 视频宽度
FFMPEG_VIDEO_HEIGHT = 360       # 视频高度

# ==================== 日志 ====================
LOG_LEVEL = "INFO"


def validate_config():
    """
    验证配置完整性
    返回: (is_valid, warnings, errors)
    """
    warnings = []
    errors = []

    # 检查直播间ID
    if ROOM_ID == 123456:
        warnings.append("ROOM_ID 使用默认值，请替换为实际直播间号")

    # 检查B站凭证
    if not SESSDATA or not BILI_JCT:
        warnings.append("未配置B站登录凭证，无法发送弹幕")

    # 检查ACRCloud配置
    acrcloud_configured = bool(ACRCLOUD_HOST and ACRCLOUD_ACCESS_KEY and ACRCLOUD_ACCESS_SECRET)
    if not acrcloud_configured:
        warnings.append("ACRCloud 未配置，歌曲识别功能不可用")

    # 检查视频分析配置
    if VIDEO_ANALYSIS_ENABLED:
        try:
            import mediapipe
        except ImportError:
            errors.append("视频分析已启用但未安装 mediapipe: pip install mediapipe")

    return len(errors) == 0, warnings, errors


def get_acrcloud_config():
    """获取ACRCloud配置"""
    return {
        "host": ACRCLOUD_HOST,
        "access_key": ACRCLOUD_ACCESS_KEY,
        "access_secret": ACRCLOUD_ACCESS_SECRET,
    }


def is_acrcloud_configured():
    """检查ACRCloud是否已配置"""
    return bool(ACRCLOUD_HOST and ACRCLOUD_ACCESS_KEY and ACRCLOUD_ACCESS_SECRET)
