#!/usr/bin/env bash
# host_run_c17.sh — SDAA card lock + container staging + launch + poll + fetch + cleanup
# For C17: TensorSPH periodic WCSPH pressure implicit (Issue #1278, SHA 55adf778e3ca)
set -euo pipefail

WORKDIR="/root/tp-agent/work/m32109"
OUTDIR="${WORKDIR}/docs/adnum_sdaa/c17_1278"
SRC_DIR="/tmp/adnum_sdaa_c17/src_repo"
OUT_CONTAINER="/out"
CONTAINER_NAME="c17_sdaa_$$"
CARD=""

cleanup() {
    echo "[host] cleanup: removing container ${CONTAINER_NAME}"
    docker rm -f "${CONTAINER_NAME}" 2>/dev/null || true
    echo "[host] cleanup: removing temp dir ${SRC_DIR}"
    rm -rf "${SRC_DIR}"
    if [ -n "${CARD}" ]; then
        echo "[host] cleanup: releasing card lock /tmp/sdaa_locks/card${CARD}"
        rmdir "/tmp/sdaa_locks/card${CARD}" 2>/dev/null || true
    fi
}
trap cleanup EXIT

# 1. Lock a free SDAA card
echo "[host] locking SDAA card..."
CARD=$(python3 "${WORKDIR}/docs/adnum_sdaa/registry/run_probe_sdaa.py" lock 2>/dev/null || echo "0")
echo "[host] locked card ${CARD}"
mkdir -p "/tmp/sdaa_locks/card${CARD}"

# 2. Stage source repo (git archive of pinned SHA, no gzip)
echo "[host] staging source repo..."
mkdir -p "${SRC_DIR}"
git -C /root/tensor-ecosystem/TensorSPH archive --format=tar 55adf778e3caad0222a2eb991e3bf614b0a5d842 \
    | tar -x -C "${SRC_DIR}"
echo "[host] source staged at ${SRC_DIR}"

# 3. Copy driver script into source repo
cp "${OUTDIR}/run_c17_sdaa.py" "${SRC_DIR}/run_c17_sdaa.py"

# 4. Launch container
echo "[host] launching container on card ${CARD}..."
docker run --rm --name "${CONTAINER_NAME}" \
    --device "/dev/tcaicard${CARD}" \
    -v "${SRC_DIR}:/work/src_repo" \
    -v "${OUTDIR}:${OUT_CONTAINER}" \
    -w /work/src_repo \
    lbm_test:snap_1114 \
    bash -c '
        source /opt/tecoai/setvars.sh &&
        python3 run_c17_sdaa.py --src /work/src_repo --out /out/sdaa
    ' 2>&1 | tee "${OUTDIR}/sdaa_run.log"

echo "[host] container finished, exit code: $?"

# 5. Verify outputs
if [ -f "${OUTDIR}/sdaa_run.log" ]; then
    echo "[host] sdaa_run.log captured ($(wc -l < "${OUTDIR}/sdaa_run.log") lines)"
fi
if [ -f "${OUTDIR}/results.json" ]; then
    echo "[host] results.json captured ($(wc -c < "${OUTDIR}/results.json") bytes)"
fi
if [ -f "${OUTDIR}/device_info.txt" ]; then
    echo "[host] device_info.txt captured"
fi

echo "[host] DONE"
