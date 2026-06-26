#!/bin/bash
# B站直播间弹幕AI机器人 - 启动脚本

set -e

# 配置
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_DIR/bot.pid"
LOG_DIR="$PROJECT_DIR/logs"
PYTHON="python3"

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

# 检查是否已运行
check_running() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p "$PID" > /dev/null 2>&1; then
            log_error "机器人已在运行 (PID: $PID)"
            log_info "如需重启，请先运行: ./scripts/stop.sh"
            exit 1
        else
            log_warn "发现过期的PID文件，清理中..."
            rm -f "$PID_FILE"
        fi
    fi
}

# 检查依赖
check_dependencies() {
    log_info "检查依赖..."

    # 检查Python
    if ! command -v $PYTHON &> /dev/null; then
        log_error "Python3 未安装"
        exit 1
    fi

    # 检查FFmpeg
    if ! command -v ffmpeg &> /dev/null; then
        log_error "FFmpeg 未安装"
        log_info "安装命令: sudo apt install ffmpeg"
        exit 1
    fi

    # 检查虚拟环境
    if [ -d "$PROJECT_DIR/venv" ]; then
        log_info "激活虚拟环境..."
        source "$PROJECT_DIR/venv/bin/activate"
    fi

    log_info "依赖检查完成"
}

# 创建日志目录
setup_logging() {
    mkdir -p "$LOG_DIR"
    log_info "日志目录: $LOG_DIR"
}

# 启动机器人
start_bot() {
    log_info "启动机器人..."
    cd "$PROJECT_DIR"

    # 启动后台进程
    nohup $PYTHON main.py \
        >> "$LOG_DIR/bot.log" 2>&1 &

    # 保存PID
    echo $! > "$PID_FILE"
    PID=$(cat "$PID_FILE")

    # 等待启动
    sleep 2

    # 检查是否成功启动
    if ps -p "$PID" > /dev/null 2>&1; then
        log_info "✅ 机器人启动成功"
        log_info "   PID: $PID"
        log_info "   日志: $LOG_DIR/bot.log"
        log_info ""
        log_info "查看日志: tail -f $LOG_DIR/bot.log"
        log_info "停止机器人: ./scripts/stop.sh"
    else
        log_error "❌ 机器人启动失败"
        log_info "查看日志: cat $LOG_DIR/bot.log"
        exit 1
    fi
}

# 主函数
main() {
    echo "=========================================="
    echo "  B站直播间弹幕AI机器人 - 启动"
    echo "=========================================="
    echo ""

    check_running
    check_dependencies
    setup_logging
    start_bot
}

# 运行
main "$@"
