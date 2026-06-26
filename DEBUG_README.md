# 调试服务器使用说明

## 快速启动

### 方法1: Python脚本（推荐）

```bash
python run_debug.py
```

### 方法2: Windows批处理

```bash
run_debug.bat
```

### 方法3: 完整参数启动

```bash
python debug_server.py --window "哔哩哔哩" --port 8080
```

## 访问界面

启动后在浏览器中打开：**http://localhost:8080**

## 界面功能

### 左侧面板

#### 连接状态
- 显示WebSocket连接状态（绿色=已连接，红色=断开）
- 实时统计：FPS、帧数、运行时间、动作识别次数

#### 控制面板
- **窗口标题**: 输入浏览器窗口标题关键词（如"哔哩哔哩"）
- **查找窗口**: 自动查找匹配的窗口
- **开始捕获**: 开始屏幕捕获和分析
- **停止捕获**: 停止屏幕捕获
- **选择区域**: 手动选择屏幕区域（需要在终端中操作）

#### 当前动作
- 实时显示检测到的动作图标
- 显示动作名称和置信度

### 右侧面板

#### 分析日志
- 实时显示分析过程和结果
- 包含时间戳和日志级别

#### 动作历史
- 显示最近检测到的动作列表
- 包含动作类型、置信度和时间

## 支持的动作

| 动作 | 图标 | 说明 |
|------|------|------|
| hands_up | 🙌 | 双手举起 |
| body_sway | 💃 | 身体摇摆 |
| bow | 🙇 | 鞠躬 |
| standing | 🧍 | 站立 |
| sitting | 🪑 | 坐着 |
| waving | 👋 | 挥手 |
| unknown | ❓ | 未知动作 |

## 命令行参数

```bash
python debug_server.py [选项]

选项:
  --host HOST      服务器地址 (默认: localhost)
  --port PORT      服务器端口 (默认: 8080)
  --window TITLE   窗口标题关键词 (默认: 哔哩哔哩)
  --fps FPS        视频帧率 (默认: 10)
```

## 示例

### 基本使用

```bash
# 使用默认配置
python run_debug.py

# 指定窗口
python debug_server.py --window "bilibili"

# 指定端口
python debug_server.py --port 9090

# 调整帧率
python debug_server.py --fps 15
```

### Windows用户

```bash
# 双击运行
run_debug.bat

# 或者在CMD中运行
python run_debug.py
```

## 依赖要求

确保已安装以下依赖：

```bash
pip install -r requirements.txt
```

主要依赖：
- aiohttp (Web服务器)
- mss (屏幕捕获)
- pywin32 (Windows API)
- opencv-python (图像处理)
- mediapipe (姿态分析，可选)

## 故障排查

### 1. 端口被占用

```bash
# 查看端口占用
netstat -ano | findstr :8080

# 使用其他端口
python debug_server.py --port 9090
```

### 2. 窗口找不到

- 确保浏览器窗口可见（不能最小化）
- 检查窗口标题是否包含关键词
- 尝试手动选择区域

### 3. 姿态检测不工作

- 确保已安装mediapipe：`pip install mediapipe`
- 检查摄像头权限（如果使用摄像头）
- 降低视频帧率：`--fps 5`

### 4. 性能问题

- 降低帧率：`--fps 5`
- 关闭其他占用CPU的程序
- 使用更小的捕获区域

## 开发调试

### 查看日志

调试服务器会输出详细日志，包括：
- 连接状态
- 帧捕获信息
- 姿态检测结果
- 错误信息

### 修改配置

编辑 `config/settings.py` 文件：

```python
# 视频捕获配置
VIDEO_CAPTURE_MODE = "screen"  # 屏幕捕获模式
VIDEO_FPS = 10                 # 帧率
VIDEO_MODEL_COMPLEXITY = 0     # 模型复杂度 (0=lite, 1=full, 2=heavy)

# 屏幕捕获配置
SCREEN_WINDOW_TITLE = "哔哩哔哩"  # 窗口标题
SCREEN_AUTO_FIND = True          # 自动查找窗口
```

## 技术架构

```
浏览器 (http://localhost:8080)
    ↓ WebSocket
调试服务器 (debug_server.py)
    ↓
屏幕捕获 (screen_capture.py)
    ↓
视频分析 (video_analyzer.py)
    ↓ MediaPipe
姿态检测结果
    ↓ WebSocket
浏览器显示
```

## API接口

### WebSocket

- **URL**: `ws://localhost:8080/ws`
- **消息格式**: JSON
- **消息类型**:
  - `status`: 状态更新
  - `frame`: 视频帧（base64）
  - `result`: 分析结果

### REST API

- **GET** `/api/status`: 获取服务器状态
- **GET** `/api/history`: 获取分析历史
- **POST** `/api/select_window`: 查找窗口
- **POST** `/api/select_region`: 设置捕获区域
- **POST** `/api/start`: 开始捕获
- **POST** `/api/stop`: 停止捕获

## 注意事项

1. **Windows环境**: 屏幕捕获功能仅支持Windows
2. **浏览器窗口**: 需要浏览器窗口可见，不能最小化
3. **性能影响**: 视频分析会增加CPU使用率（约10-20%）
4. **网络延迟**: WebSocket推送延迟约10-50ms
5. **隐私安全**: 调试服务器仅监听localhost，不对外暴露

## 更新日志

### v1.0.0
- 初始版本
- 支持屏幕捕获和姿态检测
- 实时Web界面显示
- WebSocket数据推送
