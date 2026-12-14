#!/usr/bin/env python3
"""Local launcher for the FP32 control runs on the 99 host (m32111).

Reuses the approved sdaa_fs_probe.py channel (in-process credentials, never
printed). Stages a read-only pinned source checkout + the FP32 driver, then
launches hostcmd_fp32.sh under nohup and polls for completion.

usage:
  sdaa_fp32_driver.py stage <repo> <sha> <src_subdir>
  sdaa_fp32_driver.py launch <tag> <script> [args...]
  sdaa_fp32_driver.py poll <tag> [--wait]
  sdaa_fp32_driver.py fetch <tag>
"""
import os
import subprocess
import sys
import time

HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
W = "/tmp/adnum_sdaa_m32111"
LOCAL = os.path.dirname(os.path.abspath(__file__))


def ssh(args, timeout=120, stdin=None):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True,
                          timeout=timeout + 10)


def stage(repo, sha, src_subdir):
    # read-only pinned checkout via git archive (source repo untouched)
    tar = subprocess.run(
        ["git", "-C", f"/root/tensor-ecosystem/{repo}", "archive", "--format=tar.gz", sha],
        capture_output=True)
    assert tar.returncode == 0, tar.stderr.decode()[-300:]
    r = ssh(f"mkdir -p {W}/src_repo {W}/scripts {W}/out && true")
    assert r.returncode == 0, r.stderr.decode()[-300:]
    r = ssh(f"tar xzf - -C {W}/src_repo", stdin=tar.stdout, timeout=300)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    # ship driver + hostcmd
    for fn in ("run_c12_fp32.py", "hostcmd_fp32.sh"):
        data = open(os.path.join(LOCAL, fn), "rb").read()
        r = ssh(f"cat > {W}/scripts/{fn}", stdin=data, timeout=60)
        assert r.returncode == 0, f"{fn}: {r.stderr.decode()[-200:]}"
    r = ssh(f"chmod +x {W}/scripts/hostcmd_fp32.sh && "
            f"ls {W}/src_repo/src | head -3 && echo STAGE_OK")
    print(r.stdout.decode().strip())
    assert b"STAGE_OK" in r.stdout, "stage failed"


def launch(tag, script, args):
    inner = (f"cd {W} && bash scripts/hostcmd_fp32.sh {tag} {script} "
             f"{' '.join(args)} > run_{tag}.log 2>&1; "
             f"echo LAUNCH_DONE_RC=$? >> run_{tag}.log")
    r = ssh(f"nohup bash -c '{inner}' > /dev/null 2>&1 & echo launched_{tag}",
            timeout=60)
    print(r.stdout.decode().strip())
    if r.returncode != 0:
        print("LAUNCH FAILED:", r.stderr.decode()[-300:])
        sys.exit(1)


def poll(tag, wait=False):
    while True:
        r = ssh(f"tail -4 {W}/run_{tag}.log 2>/dev/null; "
                f"grep -c LAUNCH_DONE_RC {W}/run_{tag}.log 2>/dev/null",
                timeout=60)
        out = r.stdout.decode(errors="ignore")
        lines = [l for l in out.strip().splitlines() if l.strip()]
        done = lines and lines[-1].strip() == "1"
        print(f"[poll {tag}] " + " | ".join(lines[-3:])[:300])
        if done:
            return 0
        if not wait:
            return 1
        time.sleep(25)


def fetch(tag):
    for fn in ("results_fp32.json", "timings_fp32.csv", "device_info_fp32.txt"):
        r = ssh(f"cat {W}/out_{tag}/{fn} 2>/dev/null", timeout=120)
        if r.returncode == 0 and r.stdout:
            outp = os.path.join(LOCAL, f"c12_{tag}", fn)
            os.makedirs(os.path.dirname(outp), exist_ok=True)
            open(outp, "wb").write(r.stdout)
            print(f"fetched {fn} ({len(r.stdout)} bytes)")
        else:
            print(f"MISSING {fn}")
    r = ssh(f"tail -25 {W}/log_{tag}.txt 2>/dev/null", timeout=60)
    os.makedirs(os.path.join(LOCAL, f"c12_{tag}"), exist_ok=True)
    open(os.path.join(LOCAL, f"c12_{tag}", "run.log"), "w").write(
        r.stdout.decode(errors="ignore"))
    print("fetched run.log tail")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "stage":
        stage(a[1], a[2], a[3] if len(a) > 3 else "src")
    elif a[0] == "launch":
        launch(a[1], a[2], a[3:])
    elif a[0] == "poll":
        sys.exit(poll(a[1], "--wait" in a))
    elif a[0] == "fetch":
        fetch(a[1])
