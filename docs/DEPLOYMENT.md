# 部署指南

本文档介绍如何部署B站直播间弹幕AI机器人到本地环境，实现长期稳定运行。

## 目录

- [环境要求](#环境要求)
- [快速部署](#快速部署)
- [详细部署步骤](#详细部署步骤)
- [systemd服务部署](#systemd服务部署)
- [日志管理](#日志管理)
- [监控和维护](#监控和维护)
- [故障排查](#故障排查)

## 环境要求

### 系统要求

- **操作系统**: Linux (Ubuntu 20.04+, Debian 10+, CentOS 7+)
- **Python**: 3.8+
- **内存**: 至少 512MB 可用
- **磁盘**: 至少 1GB 可用空间
- **网络**: 稳定的网络连接

### 依赖软件

```bash
# Ubuntu/Debian
sudo apt update
sudo apt install -y python3 python3-pip python3-venv ffmpeg

# CentOS/RHEL
sudo yum install -y python3 python3-pip ffmpeg

# macOS (使用 Homebrew)
brew install python3 ffmpeg
```

## 快速部署

### 1. 克隆项目

```bash
cd /opt
sudo git clone https://github.com/yourusername/bilibili-danmaku-bot.git
sudo chown -R $USER:$USER bilibili-danmaku-bot
cd bilibili-danmaku-bot
```

### 2. 创建虚拟环境

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置

编辑 `config/settings.py`：

```python
# 直播间配置
ROOM_ID = 123456  # 替换为实际直播间号

# B站登录凭证（发送弹幕需要）
SESSDATA = "你的SESSDATA"
BILI_JCT = "你的bili_jct"

# ACRCloud 歌曲识别（可选）
ACRCLOUD_HOST = "identify-your-region.acrcloud.com"
ACRCLOUD_ACCESS_KEY = "your_key"
ACRCLOUD_ACCESS_SECRET = "your_secret"
```

### 5. 测试运行

```bash
# 测试模式（不发送弹幕）
python main.py --room 123456

# 发送弹幕模式
python main.py --room 123456 --send
```

### 6. 后台运行

```bash
# 使用启动脚本
chmod +x scripts/*.sh
./scripts/start.sh
```

## 详细部署步骤

### 1. 创建专用用户（推荐）

```bash
# 创建用户
sudo useradd -r -s /bin/false bot

# 创建目录
sudo mkdir -p /opt/bilibili-danmaku-bot
sudo chown bot:bot /opt/bilibili-danmaku-bot

# 创建日志目录
sudo mkdir -p /var/log/bilibili-danmaku-bot
sudo chown bot:bot /var/log/bilibili-danmaku-bot
```

### 2. 部署代码

```bash
# 切换到bot用户
sudo su - bot -s /bin/bash

# 克隆代码
cd /opt
git clone https://github.com/yourusername/bilibili-danmaku-bot.git
cd bilibili-danmaku-bot

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置文件

```bash
# 编辑配置
nano config/settings.py
```

配置说明：

```python
# 直播间ID（必填）
ROOM_ID = 123456

# B站登录凭证（发送弹幕必填）
SESSDATA = ""  # 从浏览器Cookie获取
BILI_JCT = ""  # 从浏览器Cookie获取

# ACRCloud 歌曲识别（可选）
ACRCLOUD_HOST = ""
ACRCLOUD_ACCESS_KEY = ""
ACRCLOUD_ACCESS_SECRET = ""

# 弹幕配置
DANMAKU_COOLDOWN = 8        # 冷却时间（秒）
SEND_ENABLED = False        # 是否发送弹幕（测试时关闭）
```

### 4. 测试配置

```bash
# 测试模式
python main.py --room 123456

# 检查输出，确保没有错误
```

## systemd服务部署

### 1. 安装服务文件

```bash
# 复制服务文件
sudo cp systemd/bilibili-danmaku-bot.service /etc/systemd/system/

# 编辑服务文件（根据实际情况修改路径和用户）
sudo nano /etc/systemd/system/bilibili-danmaku-bot.service
```

### 2. 修改服务文件

根据实际情况修改以下配置：

```ini
[Unit]
Description=B站直播间弹幕AI机器人
After=network.target

[Service]
Type=simple
User=bot                          # 运行用户
Group=bot                         # 运行用户组
WorkingDirectory=/opt/bilibili-danmaku-bot  # 项目目录
ExecStart=/opt/bilibili-danmaku-bot/venv/bin/python /opt/bilibili-danmaku-bot/main.py
Restart=always
RestartSec=5

# 日志配置
StandardOutput=append:/var/log/bilibili-danmaku-bot/bot.log
StandardError=append:/var/log/bilibili-danmaku-bot/error.log

# 环境变量
Environment=PYTHONUNBUFFERED=1

# 资源限制
MemoryMax=512M
CPUQuota=80%

[Install]
WantedBy=multi-user.target
```

### 3. 启用和启动服务

```bash
# 重新加载systemd配置
sudo systemctl daemon-reload

# 启用服务（开机自启）
sudo systemctl enable bilibili-danmaku-bot

# 启动服务
sudo systemctl start bilibili-danmaku-bot

# 检查状态
sudo systemctl status bilibili-danmaku-bot
```

### 4. 常用命令

```bash
# 启动服务
sudo systemctl start bilibili-danmaku-bot

# 停止服务
sudo systemctl stop bilibili-danmaku-bot

# 重启服务
sudo systemctl restart bilibili-danmaku-bot

# 查看状态
sudo systemctl status bilibili-danmaku-bot

# 查看日志
sudo journalctl -u bilibili-danmaku-bot -f

# 禁用服务（取消开机自启）
sudo systemctl disable bilibili-danmaku-bot
```

## 日志管理

### 日志文件位置

- **应用日志**: `/var/log/bilibili-danmaku-bot/bot.log`
- **错误日志**: `/var/log/bilibili-danmaku-bot/error.log`

### 配置日志轮转

创建日志轮转配置：

```bash
sudo nano /etc/logrotate.d/bilibili-danmaku-bot
```

添加以下内容：

```
/var/log/bilibili-danmaku-bot/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    create 0644 bot bot
    sharedscripts
    postrotate
        systemctl reload bilibili-danmaku-bot || true
    endscript
}
```

### 查看日志

```bash
# 查看实时日志
tail -f /var/log/bilibili-danmaku-bot/bot.log

# 查看错误日志
tail -f /var/log/bilibili-danmaku-bot/error.log

# 使用journalctl查看
sudo journalctl -u bilibili-danmaku-bot -f
```

## 监控和维护

### 使用监控脚本

```bash
# 查看状态
./scripts/monitor.sh

# 实时监控模式
./scripts/monitor.sh -r
```

### 手动健康检查

```bash
# 检查进程是否运行
ps aux | grep "python main.py"

# 检查FFmpeg进程
ps aux | grep ffmpeg

# 检查端口（如果有）
netstat -tlnp | grep python

# 检查资源使用
top -p $(pgrep -f "python main.py")
```

### 自动重启配置

systemd服务已配置自动重启（`Restart=always`），崩溃后5秒自动重启。

如需手动重启：

```bash
sudo systemctl restart bilibili-danmaku-bot
```

## 故障排查

### 常见问题

#### 1. 服务无法启动

```bash
# 查看详细错误
sudo journalctl -u bilibili-danmaku-bot -n 50

# 检查配置文件
python3 -c "from config.settings import *; print('配置正常')"
```

#### 2. FFmpeg进程崩溃

```bash
# 检查FFmpeg是否安装
ffmpeg -version

# 手动测试直播流
ffmpeg -i "直播流URL" -f null -
```

#### 3. 弹幕发送失败

```bash
# 检查B站凭证
python3 -c "from config.settings import *; print(f'SESSDATA: {SESSDATA[:10]}...')"

# 测试网络连接
curl -I https://api.bilibili.com
```

#### 4. 内存使用过高

```bash
# 查看内存使用
ps aux | grep "python main.py" | awk '{print $6}'

# 调整资源限制
sudo systemctl edit bilibili-danmaku-bot
# 添加：
# [Service]
# MemoryMax=256M
```

### 日志分析

```bash
# 统计错误次数
grep -c "ERROR" /var/log/bilibili-danmaku-bot/bot.log

# 查看最近错误
grep "ERROR" /var/log/bilibili-danmaku-bot/bot.log | tail -10

# 统计弹幕发送
grep -c "弹幕生成" /var/log/bilibili-danmaku-bot/bot.log
```

## 性能优化

### 1. 减少CPU使用

```python
# config/settings.py
VIDEO_ANALYSIS_ENABLED = False  # 禁用视频分析
VIDEO_MODEL_COMPLEXITY = 0      # 使用lite模型
```

### 2. 减少内存使用

```bash
# 调整systemd资源限制
sudo systemctl edit bilibili-danmaku-bot
# 添加：
# [Service]
# MemoryMax=256M
```

### 3. 网络优化

```bash
# 使用代理（如果需要）
export http_proxy=http://proxy:port
export https_proxy=http://proxy:port
```

## 更新和升级

### 更新代码

```bash
# 停止服务
sudo systemctl stop bilibili-danmaku-bot

# 更新代码
cd /opt/bilibili-danmaku-bot
git pull

# 更新依赖
source venv/bin/activate
pip install -r requirements.txt

# 重启服务
sudo systemctl start bilibili-danmaku-bot
```

### 备份配置

```bash
# 备份配置文件
cp config/settings.py config/settings.py.backup

# 备份日志
tar -czf logs_backup.tar.gz /var/log/bilibili-danmaku-bot/
```

## 安全建议

1. **使用专用用户**: 不要使用root运行
2. **限制资源**: 设置内存和CPU限制
3. **定期更新**: 保持依赖包更新
4. **监控日志**: 定期检查错误日志
5. **备份配置**: 定期备份配置文件
6. **使用小号测试**: 先用小号测试，避免主号被封

## 相关链接

- [项目主页](https://github.com/yourusername/bilibili-danmaku-bot)
- [B站API文档](https://github.com/SocialSisterYi/bilibili-API-collect)
- [ACRCloud文档](https://www.acrcloud.com/docs)
- [MediaPipe文档](https://developers.google.com/mediapipe)
