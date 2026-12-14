"""
Wrapper to run C16/C17 SPH benchmarks on SDAA using the lbm_test:snap_1114 container.
Adapted from sdaa_fs_probe.py logic.
"""
import subprocess
import sys
import os
import json
import time
import shutil

CONTAINER_IMG = "lbm_test:snap_1114"
CONTAINER_NAME = "sdaa_c16_c17_bench"
LOCK_DIR = "/tmp/sdaa_locks"
OUT_DIR = "/root/tp-agent/work/m32153/artifacts/c16_c17_sdaa"

def run_cmd(cmd, check=True):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and r.returncode != 0:
        print(f"CMD FAILED: {cmd}\nSTDOUT: {r.stdout}\nSTDERR: {r.stderr}", flush=True)
        sys.exit(1)
    return r

def find_idle_card():
    """Find an idle SDAA card using teco-smi."""
    r = run_cmd("/opt/tecoai/bin/teco-smi query -d all -f json", check=False)
    if r.returncode != 0:
        print("teco-smi failed, trying fallback...", flush=True)
        return 0
    try:
        data = json.loads(r.stdout)
        for card_id, info in data.items():
            if info.get("utilization") is not None and info["utilization"] < 10:
                return int(card_id)
    except:
        pass
    # Fallback: just use card 0
    return 0

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    
    # 1. Find idle card
    card = find_idle_card()
    print(f"Selected SDAA card: {card}", flush=True)
    
    # 2. Lock card
    lock_path = f"{LOCK_DIR}/card{card}"
    os.makedirs(lock_path, exist_ok=True)
    
    try:
        # 3. Start container
        src_dir = "/root/tp-agent/work/m32153/docs/adnum_sdaa"
        run_cmd(f"docker run -d --name {CONTAINER_NAME} --device /dev/tcaicard{card} "
                f"-v {src_dir}:/bench -v {OUT_DIR}:/out {CONTAINER_IMG} bash -c "
                f"'source /opt/tecoai/setvars.sh 2>/dev/null; python3 /bench/c16_sph/benchmark.py'")
        
        print(f"Container {CONTAINER_NAME} started.", flush=True)
        
        # 4. Wait for completion
        t0 = time.time()
        while True:
            r = run_cmd(f"docker ps -a --filter name={CONTAINER_NAME} --format '{{{{.Status}}}}'", check=False)
            status = r.stdout.strip()
            if "Exited" in status or "Dead" in status:
                break
            if time.time() - t0 > 1200:  # 20 min timeout
                print("TIMEOUT, killing container", flush=True)
                run_cmd(f"docker rm -f {CONTAINER_NAME}")
                break
            time.sleep(5)
            
        # 5. Collect results
        rlog = run_cmd(f"docker logs {CONTAINER_NAME} 2>&1 | tail -50", check=False)
        print("Container logs:", rlog.stdout, flush=True)
        
        rj = run_cmd(f"cat /out/results.json 2>/dev/null", check=False)
        if rj.returncode == 0:
            print("Results collected.", flush=True)
        else:
            print("Results file not found.", flush=True)
            
    finally:
        # 6. Cleanup
        run_cmd(f"docker rm -f {CONTAINER_NAME} >/dev/null 2>&1", check=False)
        run_cmd(f"rm -rf {lock_path}", check=False)
        print("Cleanup done.", flush=True)

if __name__ == "__main__":
    main()
