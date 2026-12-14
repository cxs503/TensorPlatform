#!/bin/bash
# 用法: runq.sh <case_id> <script.py> [args...]
# 在 GPU 锁下串行运行一个案例脚本，日志落 results/<case>/run.log；可被多个会话同时调用。
set -u
C="$1"; shift
S="$1"; shift
R=results/$C
mkdir -p "$R"
LOG=$R/run.log
{
  echo "== start $(date -u +%FT%TZ) case=$C script=$S args=$*"
  python "$S" "$@" 2>&1
  echo "== end $(date -u +%FT%TZ) rc=$?"
} >> "$LOG" 2>&1
