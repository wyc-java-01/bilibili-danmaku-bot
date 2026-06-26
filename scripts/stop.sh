#!/bin/bash
# B站直播间弹幕AI机器人 - 停止脚本

set -e

# 配置
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_DIR/bot.pid"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 停止机器人
stop_bot() {
    if [ ! -f "$PID_FILE" ]; then
        log_warn "未找到PID文件，机器人可能未运行"
        return 0
    fi

    PID=$(cat "$PID_FILE")

    if ! ps -p "$PID" > /dev/null 2>&1; then
        log_warn "进程 $PID 不存在，清理PID文件"
        rm -f "$PID_FILE"
        return 0
    fi

    log_info "停止机器人 (PID: $PID)..."

    # 发送SIGTERM信号（优雅退出）
    kill -TERM "$PID" 2>/dev/null || true

    # 等待进程退出
    TIMEOUT=10
    while [ $TIMEOUT -gt 0 ]; do
        if ! ps -p "$PID" > /dev/null 2>&1; then
            log_info "✅ 机器人已停止"
            rm -f "$PID_FILE"
            return 0
        fi
        sleep 1
        TIMEOUT=$((TIMEOUT - 1))
    done

    # 超时后强制停止
    log_warn "超时，强制停止..."
    kill -KILL "$PID" 2>/dev/null || true
    rm -f "$PID_FILE"
    log_info "✅ 机器人已强制停止"
}

# 清理FFmpeg进程
cleanup_ffmpeg() {
    log_info "清理FFmpeg进程..."
    pkill -f "ffmpeg.*bilibili" 2>/dev/null || true
    log_info "清理完成"
}

# 主函数
main() {
    echo "=========================================="
    echo "  B站直播间弹幕AI机器人 - 停止"
    echo "=========================================="
    echo ""

    stop_bot
    cleanup_ffmpeg
}

# 运行
main "$@"
