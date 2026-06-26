# 故障排除指南

## 常见问题及解决方案

### 1. Windows图形API错误

**错误信息**: `Windows graphics function failed: ReleaseDC: 等待的操作过时`

**原因**: Windows图形设备上下文（DC）释放超时，通常发生在：
- 窗口被最小化或隐藏
- 多线程竞争访问DC
- Windows API调用超时

**解决方案**:

#### 方案1: 降低帧率
```bash
# 使用更低的帧率
python debug_server.py --fps 5

# 或者修改配置文件
# config/settings.py
VIDEO_FPS = 5
```

#### 方案2: 确保窗口可见
- 不要最小化浏览器窗口
- 确保窗口在屏幕上可见
- 避免窗口被其他窗口完全遮挡

#### 方案3: 使用更小的捕获区域
```bash
# 手动选择更小的区域
python debug_server.py --select-region
```

#### 方案4: 重启应用程序
- 关闭所有浏览器窗口
- 重新打开浏览器
- 重新启动调试服务器

---

### 2. 窗口找不到

**错误信息**: `未找到窗口: 哔哩哔哩`

**原因**: 窗口标题不匹配或窗口不可见

**解决方案**:

#### 方案1: 检查窗口标题
```bash
# 使用更通用的关键词
python debug_server.py --window "bilibili"

# 或者使用Chrome
python debug_server.py --window "Chrome"
```

#### 方案2: 手动选择区域
```bash
# 交互式选择区域
python debug_server.py --select-region
```

#### 方案3: 使用窗口选择工具
```python
from modules.window_selector import WindowSelector

selector = WindowSelector()
windows = selector.find_all_windows()

for i, window in enumerate(windows):
    print(f"{i}. {window.title}")
```

---

### 3. 视频分析不工作

**错误信息**: `未安装 mediapipe`

**原因**: 缺少mediapipe依赖

**解决方案**:
```bash
# 安装mediapipe
pip install mediapipe

# 或者禁用视频分析
# config/settings.py
VIDEO_ANALYSIS_ENABLED = False
```

---

### 4. 性能问题

**症状**: FPS很低，CPU使用率很高

**解决方案**:

#### 方案1: 降低帧率
```bash
python debug_server.py --fps 5
```

#### 方案2: 使用lite模型
```python
# config/settings.py
VIDEO_MODEL_COMPLEXITY = 0  # 0=lite, 1=full, 2=heavy
```

#### 方案3: 关闭其他程序
- 关闭占用CPU的程序
- 关闭其他屏幕捕获软件

#### 方案4: 使用更小的捕获区域
- 选择更小的窗口区域
- 避免捕获整个屏幕

---

### 5. WebSocket连接失败

**错误信息**: `WebSocket连接断开`

**解决方案**:

#### 方案1: 检查端口占用
```bash
# Windows
netstat -ano | findstr :8080

# Linux/Mac
lsof -i :8080
```

#### 方案2: 使用其他端口
```bash
python debug_server.py --port 9090
```

#### 方案3: 检查防火墙
- 确保防火墙允许本地连接
- 检查安全软件是否阻止

---

### 6. 依赖安装失败

**错误信息**: `pip install` 失败

**解决方案**:

#### 方案1: 使用镜像源
```bash
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple aiohttp
```

#### 方案2: 升级pip
```bash
python -m pip install --upgrade pip
```

#### 方案3: 使用conda
```bash
conda install aiohttp
```

---

### 7. 权限问题

**错误信息**: `Permission denied`

**解决方案**:

#### 方案1: 以管理员身份运行
- 右键点击CMD/PowerShell
- 选择"以管理员身份运行"

#### 方案2: 修改文件权限
```bash
# Windows
icacls "path\to\file" /grant Everyone:F

# Linux/Mac
chmod 755 path/to/file
```

---

## 调试技巧

### 1. 查看详细日志

```bash
# 启用调试日志
python debug_server.py --log-level DEBUG
```

### 2. 测试单个组件

```python
# 测试屏幕捕获
from modules.screen_capture import ScreenCapture, ScreenRegion

capture = ScreenCapture(fps=5)
region = ScreenRegion(left=0, top=0, width=800, height=600)

def on_frame(frame, timestamp):
    print(f"Frame: {frame.shape}")

capture.add_callback(on_frame)
capture.start(region)
```

### 3. 检查系统资源

```bash
# Windows
tasklist | findstr python

# Linux/Mac
ps aux | grep python
```

### 4. 网络诊断

```bash
# 测试本地连接
curl http://localhost:8080/api/status

# 测试WebSocket
wscat -c ws://localhost:8080/ws
```

---

## 性能优化建议

### 1. 硬件要求
- CPU: 4核以上
- 内存: 8GB以上
- 显卡: 支持CUDA（可选）

### 2. 软件优化
- 使用Python 3.9+
- 安装最新版本的依赖
- 关闭不必要的后台程序

### 3. 配置优化
```python
# config/settings.py

# 降低帧率
VIDEO_FPS = 5

# 使用lite模型
VIDEO_MODEL_COMPLEXITY = 0

# 禁用不必要的功能
VIDEO_ANALYSIS_ENABLED = False  # 如果不需要视频分析
```

---

## 获取帮助

### 1. 查看日志
```bash
# 查看服务器日志
tail -f logs/debug_server.log
```

### 2. 提交Issue
- 访问项目GitHub页面
- 提交详细的错误信息
- 包含系统信息和日志

### 3. 社区支持
- 查看项目文档
- 搜索已知问题
- 参与社区讨论

---

## 更新日志

### v1.0.0
- 修复Windows图形API错误
- 添加错误回调机制
- 优化性能
- 完善文档
