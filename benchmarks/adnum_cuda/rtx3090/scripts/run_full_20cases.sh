#!/bin/bash
set -u
export PYTHONUNBUFFERED=1
cd "$(dirname "$0")/.." || exit 1
mkdir -p logs results locks
LOG=logs/full_20cases.log
PY=python
SIZES="32 256 1024 4096 16384 65536 262144"

echo "=== [$(date -u +%FT%TZ)] START full 20-case CUDA+CPU FP64+FP32 run (v2: unbuffered, 3600s, reps=5, cpu-budget=15s) ===" >> "$LOG"

for i in $(seq -w 1 20); do
  CID="C${i}"
  OUT="results/${CID}"
  if [ -f "${OUT}/results.json" ]; then
    echo "[$(date -u +%FT%TZ)] SKIP ${CID} (results.json exists)" >> "$LOG"
    continue
  fi
  EXTRA=""
  SIZE_ARG="--sizes $SIZES"
  if [ "$CID" = "C12" ]; then
    EXTRA="--scan-grids 17 33"
  elif [ "$CID" = "C16" ] || [ "$CID" = "C17" ] || [ "$CID" = "C18" ] || [ "$CID" = "C20" ]; then
    SIZE_ARG=""
  fi
  echo "[$(date -u +%FT%TZ)] RUN ${CID} ..." >> "$LOG"
  CLOG="logs/full_${CID}.log"
  timeout 3600 "$PY" -u "scripts/run_c${i}.py" \
    --devices cpu cuda --dtypes fp64 fp32 --reps 5 \
    $SIZE_ARG $EXTRA \
    --out "$OUT" > "$CLOG" 2>&1
  RC=$?
  echo "[$(date -u +%FT%TZ)] DONE ${CID} rc=${RC}" >> "$LOG"
  if [ $((10#$i % 5)) -eq 0 ]; then
    "$PY" scripts/aggregate.py --results results >> "$LOG" 2>&1
  fi
done

echo "[$(date -u +%FT%TZ)] RUN final aggregate.py ..." >> "$LOG"
"$PY" scripts/aggregate.py --results results >> "$LOG" 2>&1
echo "=== [$(date -u +%FT%TZ)] ALL DONE rc=$? ===" >> "$LOG"
