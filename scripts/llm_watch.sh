#!/usr/bin/env bash
# 監看本機 LLM 容器（預設 ornith）與主機異常，供比對非正常重開原因。
#
# 三個背景監看 + 心跳：
#   1. container  : docker logs -f（附推論日誌，容器重啟後自動重新附掛）
#   2. kernel     : journalctl -k -f 只留 amdgpu / nouveau / MCE / EDAC / panic / OOM 相關行；
#                   排除桌面 NVIDIA 卡（0000:06:00.0）的 nouveau gr DATA_ERROR 雜訊
#   3. heartbeat  : 每 60 秒記錄 boot_id、容器狀態、:8080 健康狀態
#
# 心跳出現空窗（沒有新行）即代表主機當機或凍結；空窗前最後的 kernel/container 行即為線索。
#
# 用法：
#   scripts/llm_watch.sh start   # 背景啟動（已在跑則略過）
#   scripts/llm_watch.sh stop    # 停止
#   scripts/llm_watch.sh status  # 顯示是否在跑與最後心跳
#
# 日誌位置：$LLM_WATCH_DIR（預設 logs/llm_watch/）

set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${LLM_WATCH_DIR:-$ROOT/logs/llm_watch}"
CONTAINER="${LLM_CONTAINER:-ornith}"
LLM_URL="${LLM_URL:-http://127.0.0.1:8080/v1/models}"
PIDFILE="$OUT/llm_watch.pid"

ts() { date '+%F %T %z'; }
log_event() { echo "$(ts) $*" >>"$OUT/events.log"; }

container_follow() {
  while true; do
    if docker inspect "$CONTAINER" >/dev/null 2>&1; then
      since=$(date -u +%Y-%m-%dT%H:%M:%SZ)
      log_event "container follow attached (since=$since)"
      docker logs --timestamps --since "$since" -f "$CONTAINER" >>"$OUT/ornith_container.log" 2>&1
      log_event "container follow ended"
    else
      log_event "container '$CONTAINER' absent; retry in 10s"
    fi
    sleep 10
  done
}

kernel_follow() {
  while true; do
    log_event "kernel follow attached"
    journalctl -k -f --no-pager -o short-iso 2>/dev/null \
      | grep --line-buffered -iE 'amdgpu|nouveau|mce|machine check|hardware error|cmci|bank[0-9]|edac|panic|out of memory|oom-kill|segfault|hung task|call trace' \
      | grep --line-buffered -v -E 'nouveau 0000:06:00\.0: gr: DATA_ERROR' \
      >>"$OUT/kernel_events.log"
    log_event "kernel follow ended; retry in 10s"
    sleep 10
  done
}

heartbeat() {
  while true; do
    boot_id=$(cat /proc/sys/kernel/random/boot_id)
    st=$(docker inspect -f '{{.State.Status}} started={{.State.StartedAt}}' "$CONTAINER" 2>/dev/null || echo absent)
    http=$(curl -s -m 3 -o /dev/null -w '%{http_code}' "$LLM_URL" 2>/dev/null)
    [ -z "$http" ] || [ "$http" = "000" ] && http=down
    ce=$(cat /sys/devices/system/edac/mc/mc*/ce_count 2>/dev/null | paste -sd, -)
    ue=$(cat /sys/devices/system/edac/mc/mc*/ue_count 2>/dev/null | paste -sd, -)
    echo "$(ts) boot=$boot_id container=[$st] llm8080=$http edac_ce=[$ce] edac_ue=[$ue]" >>"$OUT/heartbeat.log"
    sleep 60
  done
}

start() {
  mkdir -p "$OUT"
  if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "already running (pid $(cat "$PIDFILE"))"
    return 0
  fi
  nohup "$0" run >>"$OUT/watcher.out" 2>&1 &
  echo $! >"$PIDFILE"
  echo "started (pid $!), logs in $OUT"
}

run() {
  mkdir -p "$OUT"
  echo $$ >"$PIDFILE"
  log_event "watcher start boot=$(cat /proc/sys/kernel/random/boot_id) container=$CONTAINER"
  trap 'log_event "watcher stop"; pkill -P $$ 2>/dev/null; rm -f "$PIDFILE"; exit 0' TERM INT
  container_follow &
  kernel_follow &
  heartbeat &
  wait
}

stop() {
  if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    kill "$(cat "$PIDFILE")" && echo "stopped"
  else
    echo "not running"
  fi
  rm -f "$PIDFILE"
}

status() {
  if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "running (pid $(cat "$PIDFILE"))"
  else
    echo "not running"
  fi
  [ -f "$OUT/heartbeat.log" ] && echo "last heartbeat: $(tail -n 1 "$OUT/heartbeat.log")"
}

case "${1:-status}" in
  start) start ;;
  stop) stop ;;
  status) status ;;
  run) run ;;
  *) echo "usage: $0 {start|stop|status}"; exit 2 ;;
esac
