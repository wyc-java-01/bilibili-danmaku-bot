#!/bin/bash
# B站直播间弹幕AI机器人 - 监控脚本
# 用于检查机器人状态和健康检查

set -e

# 配置
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_DIR/bot.pid"
LOG_DIR="$PROJECT_DIR/logs"
LOG_FILE="$LOG_DIR/bot.log"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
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

# 检查进程状态
check_process() {
    if [ ! -f "$PID_FILE" ]; then
        echo -e "${RED}● 未运行${NC} (无PID文件)"
        return 1
    fi

    PID=$(cat "$PID_FILE")

    if ps -p "$PID" > /dev/null 2>&1; then
        echo -e "${GREEN}● 运行中${NC} (PID: $PID)"

        # 获取进程信息
        PROC_INFO=$(ps -p "$PID" -o %cpu,%mem,etime --no-headers 2>/dev/null || echo "N/A")
        CPU=$(echo "$PROC_INFO" | awk '{print $1}')
        MEM=$(echo "$PROC_INFO" | awk '{print $2}')
        UPTIME=$(echo "$PROC_INFO" | awk '{print $3}')

        echo "  CPU使用率: ${CPU}%"
        echo "  内存使用率: ${MEM}%"
        echo "  运行时间: $UPTIME"

        return 0
    else
        echo -e "${RED}● 已停止${NC} (进程不存在)"
        rm -f "$PID_FILE"
        return 1
    fi
}

# 检查FFmpeg进程
check_ffmpeg() {
    FFMPEG_COUNT=$(pgrep -f "ffmpeg.*bilibili" 2>/dev/null | wc -l || echo "0")

    if [ "$FFMPEG_COUNT" -gt 0 ]; then
        echo -e "${GREEN}● FFmpeg运行中${NC} ($FFMPEG_COUNT 个进程)"
    else
        echo -e "${YELLOW}● FFmpeg未运行${NC}"
    fi
}

# 检查日志文件
check_logs() {
    if [ ! -f "$LOG_FILE" ]; then
        echo -e "${YELLOW}● 日志文件不存在${NC}"
        return
    fi

    LOG_SIZE=$(du -h "$LOG_FILE" 2>/dev/null | cut -f1 || echo "N/A")
    LOG_LINES=$(wc -l < "$LOG_FILE" 2>/dev/null || echo "0")
    LAST_MODIFIED=$(stat -c %y "$LOG_FILE" 2>/dev/null | cut -d. -f1 || echo "N/A")

    echo -e "${GREEN}● 日志文件存在${NC}"
    echo "  大小: $LOG_SIZE"
    echo "  行数: $LOG_LINES"
    echo "  最后修改: $LAST_MODIFIED"
}

# 检查最近错误
check_recent_errors() {
    if [ ! -f "$LOG_FILE" ]; then
        return
    fi

    ERROR_COUNT=$(grep -c "ERROR" "$LOG_FILE" 2>/dev/null || echo "0")
    RECENT_ERRORS=$(tail -100 "$LOG_FILE" | grep "ERROR" | tail -5 2>/dev/null || echo "")

    if [ "$ERROR_COUNT" -gt 0 ]; then
        echo -e "${YELLOW}● 发现错误${NC} ($ERROR_COUNT 个)"
        if [ -n "$RECENT_ERRORS" ]; then
            echo "  最近错误:"
            echo "$RECENT_ERRORS" | sed 's/^/    /'
        fi
    else
        echo -e "${GREEN}● 无错误${NC}"
    fi
}

# 显示统计信息
show_stats() {
    if [ ! -f "$LOG_FILE" ]; then
        return
    fi

    echo ""
    echo "=========================================="
    echo "  运行统计"
    echo "=========================================="

    # 统计弹幕发送
    DANMAKU_SENT=$(grep -c "弹幕生成" "$LOG_FILE" 2>/dev/null || echo "0")
    echo "生成弹幕数: $DANMAKU_SENT"

    # 统计歌曲识别
    SONGS_IDENTIFIED=$(grep -c "识别到歌曲" "$LOG_FILE" 2>/dev/null || echo "0")
    echo "识别歌曲数: $SONGS_IDENTIFIED"

    # 统计错误
    ERROR_COUNT=$(grep -c "ERROR" "$LOG_FILE" 2>/dev/null || echo "0")
    echo "错误次数: $ERROR_COUNT"

    # 最近活动
    echo ""
    echo "最近活动:"
    tail -5 "$LOG_FILE" | sed 's/^/  /'
}

# 实时监控模式
realtime_monitor() {
    echo "=========================================="
    echo "  实时监控模式 (按 Ctrl+C 退出)"
    echo "=========================================="
    echo ""

    while true; do
        clear
        echo "$(date '+%Y-%m-%d %H:%M:%S')"
        echo ""
        check_process
        echo ""
        check_ffmpeg
        echo ""
        check_logs
        echo ""
        check_recent_errors
        show_stats

        sleep 5
    done
}

# 显示帮助
show_help() {
    echo "用法: $0 [选项]"
    echo ""
    echo "选项:"
    echo "  (无参数)    显示状态信息"
    echo "  -r, --realtime  实时监控模式"
    echo "  -h, --help      显示帮助"
    echo ""
    echo "示例:"
    echo "  $0              # 显示状态"
    echo "  $0 -r           # 实时监控"
}

# 主函数
main() {
    case "${1:-}" in
        -r|--realtime)
            realtime_monitor
            ;;
        -h|--help)
            show_help
            ;;
        *)
            echo "=========================================="
            echo "  B站直播间弹幕AI机器人 - 状态监控"
            echo "=========================================="
            echo ""

            echo "进程状态:"
            check_process
            echo ""

            echo "FFmpeg状态:"
            check_ffmpeg
            echo ""

            echo "日志状态:"
            check_logs
            echo ""

            echo "错误检查:"
            check_recent_errors

            show_stats
            ;;
    esac
}

# 运行
main "$@"
