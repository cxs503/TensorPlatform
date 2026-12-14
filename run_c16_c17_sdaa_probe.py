"""
SPH C16/C17 Benchmark Probe for SDAA (99 Host)
Adapted from sdaa_fs_probe.py
"""
import subprocess
import sys
import os
import json
import time
import argparse

# Configuration
HOST = "10.0.0.99"  # 99 Host IP (adjust if needed)
CRED = "/root/.ssh/sdaa_cred"  # SSH credentials file
CONTAINER_IMG = "lbm_test:snap_1114"
CONTAINER_NAME_PREFIX = "sdaa_sph"

def ssh(args, stdin=None, timeout=120):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True, timeout=timeout + 10)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", default="/root/tp-agent/work/m32153")
    ap.add_argument("--card", type=int, default=-1)
    ap.add_argument("--poll", type=int, default=30)
    a = ap.parse_args()

    tree = os.path.abspath(a.tree)
    tag = f"c16_c17_{int(time.time())}"
    wt = f"/tmp/sph_{tag}"; out = f"/tmp/sph_out_{tag}"

    # ① 打包传输
    tar = subprocess.run(["tar", "czf", "-", "-C", tree, "docs/adnum_sdaa"], capture_output=True)
    assert tar.returncode == 0, tar.stderr.decode()[:200]
    r = ssh(f"mkdir -p {wt} {out} && tar xzf - -C {wt} && mkdir -p /tmp/sdaa_locks", stdin=tar.stdout, timeout=180)
    assert r.returncode == 0, r.stderr.decode()[-300:]

    # ② 卡锁
    card = a.card
    if card < 0:
        for c in range(32):
            r = ssh(f"mkdir /tmp/sdaa_locks/card{c} 2>/dev/null && echo OK")
            if r.returncode == 0 and b"OK" in r.stdout: card = c; break
        assert card >= 0, "32 卡全忙"
    else:
        r = ssh(f"mkdir /tmp/sdaa_locks/card{card} 2>/dev/null && echo OK")
        assert b"OK" in r.stdout, f"卡{card}被占"

    # ③ 驱动
    driver = '''
import sys, os, time, json
import torch
sys.path.insert(0, "/we/docs/adnum_sdaa/c16_sph")
sys.path.insert(0, "/we/docs/adnum_sdaa/c17_sph")
torch.set_num_threads(4)
import torch_sdaa
torch.set_default_device("sdaa")

# Run C16 Benchmark
print("Starting C16 Benchmark...", flush=True)
from c16_sph.benchmark import main as c16_main
c16_main()

# Run C17 Benchmark
print("Starting C17 Benchmark...", flush=True)
from c17_sph.benchmark import main as c17_main
c17_main()

print("SDAA_SPH_DONE", flush=True)
'''
    r = ssh(f"cat > {wt}/driver.py", stdin=driver.encode())
    assert r.returncode == 0, r.stderr.decode()[-200:]

    # ④ 起容器
    env = f"-e WE_DEV=sdaa"
    cname = f"{CONTAINER_NAME_PREFIX}_{tag}"
    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v {wt}:/we -v {out}:/out {env} {CONTAINER_IMG} bash -c "
            f"'source /opt/tecoai/setvars.sh 2>/dev/null; python3 /we/driver.py'")
    assert r.returncode == 0, r.stderr.decode()[-300:]
    print(f"[sdaa] card={card} container={cname}", flush=True)

    # ⑤ 轮询
    t0 = time.time()
    while True:
        r = ssh(f"docker ps -a --filter name={cname} --format '{{{{.Status}}}}' && docker logs --tail 3 {cname} 2>&1 | tail -3")
        log_tail = r.stdout.decode(errors="ignore")
        if "Exited" in log_tail.split("\n")[0] if "\n" in log_tail else False: break
        if "Exited" in log_tail: break
        if time.time() - t0 > 1200:
            print("[sdaa] TIMEOUT 20min, killing"); ssh(f"docker rm -f {cname}"); break
        print(f"[sdaa] polling {int(time.time()-t0)}s", flush=True)
        time.sleep(a.poll)

    # ⑥ 回收
    rlog = ssh(f"docker logs {cname} 2>&1 | tail -80")
    rj_c16 = ssh(f"cat {out}/c16_results.json 2>/dev/null")
    rj_c17 = ssh(f"cat {out}/c17_results.json 2>/dev/null")
    
    os.makedirs(f"{tree}/runs/c16_c17_sdaa", exist_ok=True)
    open(f"{tree}/runs/c16_c17_sdaa/run.log", "w").write(rlog.stdout.decode(errors="ignore"))
    
    if rj_c16.returncode == 0:
        json.dump(json.loads(rj_c16.stdout), open(f"{tree}/runs/c16_c17_sdaa/c16_results.json", "w"))
    if rj_c17.returncode == 0:
        json.dump(json.loads(rj_c17.stdout), open(f"{tree}/runs/c16_c17_sdaa/c17_results.json", "w"))
        
    ssh(f"docker rm -f {cname} >/dev/null 2>&1; rm -rf {wt} {out}; rmdir /tmp/sdaa_locks/card{card} 2>/dev/null; true")
    print(f"[sdaa] DONE card={card}", flush=True)

if __name__ == "__main__":
    main()
