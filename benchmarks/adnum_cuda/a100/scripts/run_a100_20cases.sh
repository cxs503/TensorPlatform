#!/bin/bash
set -u
export PYTHONUNBUFFERED=1
cd . || exit 1
mkdir -p logs results locks
LOG=./logs/full_20cases_a100.log
PY=/usr/bin/python3
SIZES="32 256 1024 4096 16384 65536 262144"

echo "=== [$(date -u +%FT%TZ)] START full 20-case A100-40GB CUDA FP64+FP32 run (reps=5, TF32=off) ===" >> "$LOG"

for i in $(seq -w 1 20); do
  CID="C${i}"
  OUT="./results/${CID}"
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
  CLOG="./logs/full_${CID}.log"
  timeout 3600 "$PY" -u "scripts/run_c${i}.py" \
    --devices cuda --dtypes fp64 fp32 --reps 5 \
    $SIZE_ARG $EXTRA \
    --out "$OUT" > "$CLOG" 2>&1
  RC=$?
  if [ $RC -ne 0 ] && [ ! -f "${OUT}/results.json" ]; then
    echo "[$(date -u +%FT%TZ)] RETRY ${CID} (rc=${RC}) ..." >> "$LOG"
    rm -rf "$OUT"
    timeout 3600 "$PY" -u "scripts/run_c${i}.py" \
      --devices cuda --dtypes fp64 fp32 --reps 5 \
      $SIZE_ARG $EXTRA \
      --out "$OUT" > "${CLOG}.retry" 2>&1
    RC=$?
  fi
  echo "[$(date -u +%FT%TZ)] DONE ${CID} rc=${RC}" >> "$LOG"
  if [ $((10#$i % 5)) -eq 0 ]; then
    "$PY" scripts/aggregate.py --results ./results --out ./results/_summary >> "$LOG" 2>&1
  fi
done

echo "[$(date -u +%FT%TZ)] RUN final aggregate.py ..." >> "$LOG"
"$PY" scripts/aggregate.py --results ./results --out ./results/_summary >> "$LOG" 2>&1
echo "=== [$(date -u +%FT%TZ)] ALL DONE rc=$? ===" >> "$LOG"
