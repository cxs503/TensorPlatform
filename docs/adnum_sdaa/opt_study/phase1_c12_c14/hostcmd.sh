#!/bin/bash
# Host-side single-command runner for ADNUM-SDAA-OPT-01 (m31971).
# usage: hostcmd.sh <tag> <cpu|sdaa> <src_lbm|src_dem> <run_c12_opt.py|run_c14_opt.py> <subcmd> [args...]
# One docker run per invocation; hard 19-minute timeout (task limit 20 min).
# SDAA: atomic card lock /tmp/sdaa_locks/card<N>, released in trap.
set -u
W=/tmp/adnum_sdaa_m31971
TAG=$1; DEV=$2; SRC=$3; SCRIPT=$4; SUBCMD=$5; shift 5
CNAME=adnum_m31971_${TAG}
OUT=$W/out_${TAG}
mkdir -p $OUT
CARD=""
cleanup() {
  if [ -n "$CARD" ]; then
    docker rm -f $CNAME >/dev/null 2>&1
    rmdir /tmp/sdaa_locks/card$CARD 2>/dev/null
    echo "LOCK_RELEASED_CARD=$CARD"
  else
    docker rm -f $CNAME >/dev/null 2>&1
  fi
}
trap cleanup EXIT
if [ "$DEV" = "sdaa" ]; then
  mkdir -p /tmp/sdaa_locks
  for c in $(seq 0 31); do
    if mkdir /tmp/sdaa_locks/card$c 2>/dev/null; then CARD=$c; break; fi
  done
  if [ -z "$CARD" ]; then echo "NO_FREE_CARD"; exit 2; fi
  echo "LOCKED_CARD=$CARD"
  DEVCMD="--device /dev/tcaicard$CARD"
else
  DEVCMD=""
fi
echo "=== hostcmd tag=$TAG dev=$DEV src=$SRC script=$SCRIPT subcmd=$SUBCMD card=${CARD:-none} args: $* ==="
timeout 1140 docker run --rm --name $CNAME $DEVCMD \
  -v $W:/work -v $OUT:/out \
  lbm_test:snap_1114 bash -c "source /opt/tecoai/setvars.sh >/dev/null 2>&1; python3 /work/scripts/$SCRIPT $SUBCMD --src /work/$SRC --out /out $*" \
  2>&1 | tee $W/log_${TAG}.txt
RC=${PIPESTATUS[0]}
echo "HOSTCMD_EXIT=$RC tag=$TAG"
exit $RC
