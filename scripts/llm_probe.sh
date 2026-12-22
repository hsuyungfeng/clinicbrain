#!/usr/bin/env bash
# 週期性送出一次真實推論請求到本機 LLM（:8080），記錄延遲與結果，
# 讓 GPU 承受實際負載，並與 llm_watch.sh 的日誌對照異常時間。
#
# 用法：
#   scripts/llm_probe.sh once            # 測試一次
#   scripts/llm_probe.sh start           # 背景啟動（每 $LLM_PROBE_INTERVAL 秒一次，預設 900）
#   scripts/llm_probe.sh stop
#   scripts/llm_probe.sh status
#
# 日誌：$LLM_WATCH_DIR/probe.log（預設 logs/llm_watch/probe.log）

set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${LLM_WATCH_DIR:-$ROOT/logs/llm_watch}"
URL="${LLM_CHAT_URL:-http://127.0.0.1:8080/v1/chat/completions}"
INTERVAL="${LLM_PROBE_INTERVAL:-900}"
PIDFILE="$OUT/llm_probe.pid"
LOG="$OUT/probe.log"

probe_once() {
  mkdir -p "$OUT"
  local start end code body resp tokens
  start=$(date +%s.%N)
  body='{"messages":[{"role":"user","content":"請用兩句話說明什麼是高血壓。"}],"max_tokens":160,"temperature":0.2,"chat_template_kwargs":{"enable_thinking":false}}'
  resp=$(curl -s -m 300 -o /tmp/llm_probe_resp.$$ -w '%{http_code}' -H 'Content-Type: application/json' -d "$body" "$URL")
  code="$resp"
  end=$(date +%s.%N)
  tokens=$(python3 -c 'import json,sys
try:
    d=json.load(open(sys.argv[1])); print(d.get("usage",{}).get("completion_tokens","?"))
except Exception as e:
    print("parse_err")' /tmp/llm_probe_resp.$$ 2>/dev/null)
  rm -f /tmp/llm_probe_resp.$$
  printf '%s boot=%s http=%s latency=%.1fs completion_tokens=%s\n' \
    "$(date '+%F %T %z')" "$(cat /proc/sys/kernel/random/boot_id)" "$code" \
    "$(echo "$end - $start" | bc)" "$tokens" >>"$LOG"
}

loop() {
  echo $$ >"$PIDFILE"
  trap 'rm -f "$PIDFILE"; exit 0' TERM INT
  while true; do
    probe_once
    sleep "$INTERVAL"
  done
}

start() {
  mkdir -p "$OUT"
  if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "already running (pid $(cat "$PIDFILE"))"; return 0
  fi
  nohup "$0" loop >>"$OUT/probe.out" 2>&1 &
  echo "started (pid $!), interval=${INTERVAL}s, log=$LOG"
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
  [ -f "$LOG" ] && echo "last: $(tail -n 1 "$LOG")"
}

case "${1:-status}" in
  once) probe_once; tail -n 1 "$LOG" ;;
  start) start ;;
  stop) stop ;;
  status) status ;;
  loop) loop ;;
  *) echo "usage: $0 {once|start|stop|status}"; exit 2 ;;
esac
