#!/bin/bash
# Host-side single-command runner for ADNUM-SDAA C19 (m32110).
# usage: hostcmd_c19.sh <dtype> <tag>
# One docker run per invocation; hard 19-minute timeout (task limit 20 min).
# SDAA: atomic card lock /tmp/sdaa_locks/card<N>, released in trap (always).
set -u
W=/tmp/adnum_sdaa_m32110
DTYPE=$1; TAG=$2
CNAME=adnum_m32110_c19_${TAG}
OUT=$W/out_c19_${TAG}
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
  rm -rf $W/out_c19_${TAG}_tmp 2>/dev/null
}
trap cleanup EXIT
mkdir -p /tmp/sdaa_locks
for c in $(seq 0 31); do
  if mkdir /tmp/sdaa_locks/card$c 2>/dev/null; then CARD=$c; break; fi
done
if [ -z "$CARD" ]; then echo "NO_FREE_CARD"; exit 2; fi
echo "LOCKED_CARD=$CARD"
DEVCMD="--device /dev/tcaicard$CARD"
echo "=== hostcmd_c19 dtype=$DTYPE tag=$TAG card=$CARD ==="
timeout 1140 docker run --rm --name $CNAME $DEVCMD \
  -v $W:/work -v $OUT:/out \
  lbm_test:snap_1114 bash -c "source /opt/tecoai/setvars.sh >/dev/null 2>&1; \
    C19_SRC=/work/src_repo/src python3 /work/scripts/run_c19_sdaa.py \
    --dtype $DTYPE --out /out --tag $TAG" \
  2>&1 | tee $W/log_c19_${TAG}.txt
RC=${PIPESTATUS[0]}
echo "HOSTCMD_EXIT=$RC tag=$TAG"
