#!/usr/bin/env python3
"""Generalized 99-host SDAA launcher for the FP32 control group (m32154).

Generalization of sdaa_fp32_driver.py (m32111, C12-only): per-tag source
checkout dir so several cases can be staged in parallel, arbitrary script
staging, arbitrary local fetch dir. Same approved channel as
/root/tp-agent/cluster/sdaa_fs_probe.py (in-process credentials, never
printed), same hostcmd_fp32.sh (atomic card lock, 19-min hard timeout,
guaranteed cleanup).

usage:
  sdaa_fp32_driver2.py stage <tag> <repo> <sha> <script1> [script2 ...]
  sdaa_fp32_driver2.py launch <tag> <script> [args...]
  sdaa_fp32_driver2.py poll <tag> [--wait]
  sdaa_fp32_driver2.py fetch <tag> <localdir> [file ...]
"""
import os
import subprocess
import sys
import time

HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
W = "/tmp/adnum_sdaa_m32154"
LOCAL = os.path.dirname(os.path.abspath(__file__))


def ssh(args, timeout=120, stdin=None):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True,
                          timeout=timeout + 10)


def stage(tag, repo, sha, scripts):
    src = f"{W}/src_{tag}"
    tar = subprocess.run(
        ["git", "-C", f"/root/tensor-ecosystem/{repo}", "archive",
         "--format=tar.gz", sha],
        capture_output=True)
    assert tar.returncode == 0, tar.stderr.decode()[-300:]
    r = ssh(f"rm -rf {src} && mkdir -p {src} {W}/scripts {W}/out_{tag} && true")
    assert r.returncode == 0, r.stderr.decode()[-300:]
    r = ssh(f"tar xzf - -C {src}", stdin=tar.stdout, timeout=300)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    for fn in scripts:
        data = open(os.path.join(LOCAL, fn), "rb").read()
        r = ssh(f"cat > {W}/scripts/{fn}", stdin=data, timeout=60)
        assert r.returncode == 0, f"{fn}: {r.stderr.decode()[-200:]}"
    r = ssh(f"chmod +x {W}/scripts/hostcmd_fp32.sh 2>/dev/null; "
            f"ls {src} | head -3 && echo STAGE_OK_{tag}")
    print(r.stdout.decode().strip())
    assert f"STAGE_OK_{tag}".encode() in r.stdout, "stage failed"


def launch(tag, script, args):
    inner = (f"cd {W} && bash scripts/hostcmd_m32154.sh {tag} {script} "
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


def fetch(tag, localdir, files):
    os.makedirs(localdir, exist_ok=True)
    for fn in files:
        r = ssh(f"cat {W}/out_{tag}/{fn} 2>/dev/null", timeout=120)
        if r.returncode == 0 and r.stdout:
            outp = os.path.join(localdir, fn)
            open(outp, "wb").write(r.stdout)
            print(f"fetched {fn} ({len(r.stdout)} bytes)")
        else:
            print(f"MISSING {fn}")
    r = ssh(f"tail -40 {W}/log_{tag}.txt 2>/dev/null", timeout=60)
    open(os.path.join(localdir, "run.log"), "w").write(
        r.stdout.decode(errors="ignore"))
    print("fetched run.log tail")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "stage":
        stage(a[1], a[2], a[3], a[4:])
    elif a[0] == "launch":
        launch(a[1], a[2], a[3:])
    elif a[0] == "poll":
        sys.exit(poll(a[1], "--wait" in a))
    elif a[0] == "fetch":
        fetch(a[1], a[2], a[3:] or ["results_fp32.json", "timings_fp32.csv",
                                    "device_info_fp32.txt"])
