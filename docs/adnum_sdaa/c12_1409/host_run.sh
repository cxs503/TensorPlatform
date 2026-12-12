#!/bin/bash
# Host-side orchestration for C12/1409 real SDAA run (m31691).
W=/tmp/adnum_sdaa_m31691
CNAME=adnum_c12_sdaa_m31691
CARD=""
for c in 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31; do
  if mkdir /tmp/sdaa_locks/card$c 2>/dev/null; then CARD=$c; break; fi
done
if [ -z "$CARD" ]; then echo "NO_FREE_CARD"; exit 2; fi
echo "LOCKED_CARD=$CARD"
cleanup() {
  docker rm -f $CNAME >/dev/null 2>&1
  rmdir /tmp/sdaa_locks/card$CARD 2>/dev/null
  echo "LOCK_RELEASED_CARD=$CARD"
}
trap cleanup EXIT
( for i in $(seq 1 150); do echo "=== $(date -u '+%F %T') ==="; /opt/tecoai/bin/teco-smi; sleep 10; done > $W/smi_during.log 2>&1 ) &
SMI_PID=$!
timeout $((25*60)) docker run --rm --name $CNAME --device /dev/tcaicard$CARD \
  -v $W:/work -v $W/sdaa_out:/out/sdaa \
  lbm_test:snap_1114 bash -c '
source /opt/tecoai/setvars.sh >/dev/null 2>&1
export PYTHONPATH=/work/src_repo/src
python /work/run_c12_sdaa.py --src /work/src_repo --out /out/sdaa
' 2>&1 | tee $W/sdaa_run.log
RC=${PIPESTATUS[0]}
kill $SMI_PID 2>/dev/null
echo "SDAA_RUN_EXIT=$RC"
exit $RC
