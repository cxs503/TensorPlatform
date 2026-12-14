#!/usr/bin/env python3
"""99-host SDAA launcher for the C14 FP32 full-scale control group (m32169).

Reuses the approved channel (same SSH credentials / card-lock / container
mechanism as /root/tp-agent/cluster/sdaa_fs_probe.py and the merged
fp32_control/sdaa_fp32_driver*.py). Stages a read-only pinned TensorDEM
checkout at $W/src_repo (matching the driver's /work/src_repo contract),
ships the FP32 driver + hostcmd, launches under nohup, polls, fetches.

usage:
  sdaa_c14_fp32_launcher.py stage <tag>
  sdaa_c14_fp32_launcher.py launch <tag>
  sdaa_c14_fp32_launcher.py poll <tag> [--wait]
  sdaa_c14_fp32_launcher.py fetch <tag> <localdir>
"""
import os
import subprocess
import sys
import time

HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
W = "/tmp/adnum_sdaa_m32169"
LOCAL = os.path.dirname(os.path.abspath(__file__))
PINNED_SHA = "44e2de5f51312dcf2cd6d0a75feb784079924305"
REPO = "TensorDEM"
DRIVER = "run_c14_fp32_full.py"
HOSTCMD = "hostcmd_c14_fp32.sh"
FETCH_FILES = ["results_fp32.json", "timings_fp32.csv", "device_info_fp32.txt"]


def ssh(args, timeout=120, stdin=None):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True,
                          timeout=timeout + 10)


def stage(tag):
    src = f"{W}/src_repo"
    tar = subprocess.run(
        ["git", "-C", f"/root/tensor-ecosystem/{REPO}", "archive",
         "--format=tar.gz", PINNED_SHA],
        capture_output=True)
    assert tar.returncode == 0, tar.stderr.decode()[-300:]
    r = ssh(f"rm -rf {src} && mkdir -p {src} {W}/scripts {W}/out_{tag} && true")
    assert r.returncode == 0, r.stderr.decode()[-300:]
    r = ssh(f"tar xzf - -C {src}", stdin=tar.stdout, timeout=300)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    for fn in (DRIVER, HOSTCMD):
        data = open(os.path.join(LOCAL, fn), "rb").read()
        r = ssh(f"cat > {W}/scripts/{fn}", stdin=data, timeout=60)
        assert r.returncode == 0, f"{fn}: {r.stderr.decode()[-200:]}"
    r = ssh(f"chmod +x {W}/scripts/{HOSTCMD} && "
            f"ls {src}/src/tensordem | head -3 && echo STAGE_OK_{tag}")
    print(r.stdout.decode().strip())
    assert f"STAGE_OK_{tag}".encode() in r.stdout, "stage failed"


def launch(tag):
    inner = (f"cd {W} && bash scripts/{HOSTCMD} {tag} {DRIVER} "
             f"> run_{tag}.log 2>&1; "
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


def fetch(tag, localdir):
    os.makedirs(localdir, exist_ok=True)
    for fn in FETCH_FILES:
        r = ssh(f"cat {W}/out_{tag}/{fn} 2>/dev/null", timeout=120)
        if r.returncode == 0 and r.stdout:
            outp = os.path.join(localdir, fn)
            open(outp, "wb").write(r.stdout)
            print(f"fetched {fn} ({len(r.stdout)} bytes)")
        else:
            print(f"MISSING {fn}")
    r = ssh(f"tail -60 {W}/log_{tag}.txt 2>/dev/null", timeout=60)
    open(os.path.join(localdir, "run.log"), "w").write(
        r.stdout.decode(errors="ignore"))
    print("fetched run.log tail")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "stage":
        stage(a[1] if len(a) > 1 else "c14")
    elif a[0] == "launch":
        launch(a[1] if len(a) > 1 else "c14")
    elif a[0] == "poll":
        sys.exit(poll(a[1] if len(a) > 1 else "c14", "--wait" in a))
    elif a[0] == "fetch":
        fetch(a[1] if len(a) > 1 else "c14", a[2] if len(a) > 2 else LOCAL)
