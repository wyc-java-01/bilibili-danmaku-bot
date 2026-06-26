# 🤖 B站直播间弹幕AI机器人

实时监听直播音频，自动识别主播在**唱歌**或**演奏二胡**，发送相应的夸奖弹幕。支持**听歌识曲**和**视频姿态分析**。

## 功能

- 🎵 **音频场景识别** - 实时检测：唱歌 / 二胡演奏 / 说话 / 静音
- 🎤 **听歌识曲** - 识别主播正在唱的歌曲（ACRCloud API）
- 🎥 **视频姿态分析** - 识别主播动作：双手举起、身体摇摆、鞠躬等
- 💬 **智能弹幕** - 根据场景自动生成弹幕，防刷屏去重
- 📊 **实时监控** - 终端实时显示检测结果和统计
- 🖥️ **调试控制台** - Web界面实时显示分析结果

## 快速开始

### 1. 安装依赖

```bash
cd bilibili-danmaku-bot
pip install -r requirements.txt
```

确保系统已安装 FFmpeg：
```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# macOS
brew install ffmpeg
```

### 2. 配置

编辑 `config/settings.py`：

```python
ROOM_ID = 123456  # 替换为实际直播间号

# 如需发送弹幕，填入B站登录凭证：
SESSDATA = "你的SESSDATA"
BILI_JCT = "你的bili_jct"

# 视频分析配置（可选）
VIDEO_ANALYSIS_ENABLED = True  # 启用视频姿态分析
VIDEO_CAPTURE_MODE = "screen"  # 使用屏幕捕获模式
```

**获取 B站凭证：**
1. 浏览器登录 bilibili.com
2. F12 → Application → Cookies
3. 找到 `SESSDATA` 和 `bili_jct`

### 3. 运行

```bash
# 演示模式（用本地音频文件测试）
python main.py --demo test.mp3

# 监听直播间（仅检测，不发送弹幕）
python main.py --room 123456

# 监听直播间 + 发送弹幕
python main.py --room 123456 --send

# 启用视频姿态分析（屏幕捕获模式）
python main.py --room 123456 --send --video screen --window "哔哩哔哩"

# 手动选择屏幕区域
python main.py --room 123456 --send --video screen --select-region

# 使用FFmpeg视频流模式
python main.py --room 123456 --send --video ffmpeg
```

### 4. 调试模式（推荐）

```bash
# 最简单的启动方式
python run_debug.py

# 或者 Windows用户可以直接双击
run_debug.bat

# 或者使用完整参数
python debug_server.py --window "哔哩哔哩" --port 8080
```

然后在浏览器中打开 http://localhost:8080，即可看到实时分析界面。

## 项目结构

```
bilibili-danmaku-bot/
├── config/
│   └── settings.py          # 配置文件
├── modules/
│   ├── audio_capture.py     # FFmpeg 音频捕获
│   ├── scene_detector.py    # 音频场景检测（简易/YAMNet）
│   ├── song_recognizer.py   # 歌曲识别（ACRCloud）
│   ├── danmaku_engine.py    # 弹幕生成引擎
│   └── live_connector.py    # B站直播连接
├── main.py                  # 主入口
├── requirements.txt
└── README.md
```

## 检测原理

### 音频场景识别

**简易模式（默认）：** 基于音频特征的规则判断
- **能量（RMS）** - 判断是否有声音
- **频谱质心** - 高频集中的多为乐器/唱歌
- **过零率** - 区分噪声和持续音

**AI模式（可选）：** 使用 Google YAMNet 模型
- 安装 `tensorflow tensorflow-hub` 后自动启用
- 521 类音频分类，精度更高

### 弹幕生成策略

1. 识别到新歌曲 → 发送歌曲名称弹幕
2. 唱歌场景持续 > 2秒 → 发送夸奖弹幕
3. 二胡场景持续 > 2秒 → 发送乐器夸奖弹幕
4. 冷却时间 8 秒，防止刷屏
5. 弹幕去重，不连续发送相同内容

## 进阶配置

### 启用 ACRCloud 歌曲识别

1. 注册 [ACRCloud](https://www.acrcloud.com/)（免费额度足够）
2. 创建项目，获取 Host、Access Key、Access Secret
3. 编辑 `config/settings.py`：

```python
ACRCLOUD_HOST = "identify-your-region.acrcloud.com"
ACRCLOUD_ACCESS_KEY = "your_key"
ACRCLOUD_ACCESS_SECRET = "your_secret"
```

4. 修改 `main.py` 中的识别器：

```python
self.song_recognizer = create_recognizer("acrcloud",
    host=ACRCLOUD_HOST,
    access_key=ACRCLOUD_ACCESS_KEY,
    access_secret=ACRCLOUD_ACCESS_SECRET,
)
```

### 启用 YAMNet AI 检测

```bash
pip install tensorflow tensorflow-hub
```

修改 `main.py`：
```python
self.scene_detector = create_detector("yamnet")
```

## 注意事项

- ⚠️ B站对自动弹幕有限制，建议：
  - 冷却时间不低于 5 秒
  - 避免长时间高频发送
  - 使用小号测试
- 🔊 直播流通常有 3-5 秒延迟
- 📶 需要稳定的网络连接
- 🎯 简易模式对纯人声唱歌识别较好，对混合伴奏可能误判
