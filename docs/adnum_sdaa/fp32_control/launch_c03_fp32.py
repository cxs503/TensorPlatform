#!/usr/bin/env python3
"""C03 ADNUM-SDAA FP32 real-card launcher (m32168, r3).

Reuses the approved 99-host channel (same as /root/tp-agent/cluster/sdaa_fs_probe.py
and fp32_control/sdaa_fp32_driver2.py: in-process credentials, never printed;
read-only `git archive` pinned checkout; atomic card lock; guaranteed cleanup).
Stages the TensorFEM source at the C03 pinned SHA into /work/src_repo (the path
the FP32 driver expects), ships run_c03_fp32.py + hostcmd_m32168.sh, launches
one docker run on a free /dev/tcaicard<N>, polls, then fetches the machine
generated artifacts into the local work tree.

usage:
  launch_c03_fp32.py stage
  launch_c03_fp32.py launch
  launch_c03_fp32.py poll [--wait]
  launch_c03_fp32.py fetch
"""
import os
import subprocess
import sys
import time

HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
W = "/tmp/adnum_sdaa_m32168b"
REPO = "TensorFEM"
PINNED_SHA = "340929e596c484be8e3fc87ef1c19013d174972c"
TAG = "c03"
DRIVER = "run_c03_fp32_opt.py"
HOSTCMD = "hostcmd_m32168.sh"
ARGS = ["--dtype", "fp64"]
LOCAL = os.path.dirname(os.path.abspath(__file__))
LOCAL_OUT = os.path.join(LOCAL, "c03_c03fp32c")
FETCH_FILES = ("results_fp32.json", "timings_fp32.csv", "device_info_fp32.txt")


def ssh(args, timeout=120, stdin=None):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True,
                          timeout=timeout + 10)


def stage():
    src = f"{W}/src_repo"
    tar = subprocess.run(
        ["git", "-C", f"/root/tensor-ecosystem/{REPO}", "archive",
         "--format=tar.gz", PINNED_SHA],
        capture_output=True)
    assert tar.returncode == 0, tar.stderr.decode()[-300:]
    r = ssh(f"rm -rf {src} && mkdir -p {src} {W}/scripts {W}/out_{TAG} && true")
    assert r.returncode == 0, r.stderr.decode()[-300:]
    r = ssh(f"tar xzf - -C {src}", stdin=tar.stdout, timeout=600)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    for fn in (DRIVER, HOSTCMD):
        data = open(os.path.join(LOCAL, fn), "rb").read()
        r = ssh(f"cat > {W}/scripts/{fn}", stdin=data, timeout=60)
        assert r.returncode == 0, f"{fn}: {r.stderr.decode()[-200:]}"
    r = ssh(f"chmod +x {W}/scripts/{HOSTCMD}; "
            f"ls {src}/src/tensorfem | grep -E 'neo_hookean_tangent|finite_strain_elasticity' "
            f"&& echo STAGE_OK_{TAG}")
    print(r.stdout.decode().strip())
    assert f"STAGE_OK_{TAG}".encode() in r.stdout, "stage failed"


def launch():
    inner = (f"cd {W} && bash scripts/{HOSTCMD} {TAG} {DRIVER} {' '.join(ARGS)} "
             f"> run_{TAG}.log 2>&1; "
             f"echo LAUNCH_DONE_RC=$? >> run_{TAG}.log")
    r = ssh(f"nohup bash -c '{inner}' > /dev/null 2>&1 & echo launched_{TAG}",
            timeout=60)
    print(r.stdout.decode().strip())
    if r.returncode != 0:
        print("LAUNCH FAILED:", r.stderr.decode()[-300:])
        sys.exit(1)


def poll(wait=False):
    while True:
        r = ssh(f"tail -4 {W}/run_{TAG}.log 2>/dev/null; "
                f"grep -c LAUNCH_DONE_RC {W}/run_{TAG}.log 2>/dev/null",
                timeout=60)
        out = r.stdout.decode(errors="ignore")
        lines = [l for l in out.strip().splitlines() if l.strip()]
        done = lines and lines[-1].strip() == "1"
        print(f"[poll {TAG}] " + " | ".join(lines[-3:])[:300])
        if done:
            return 0
        if not wait:
            return 1
        time.sleep(25)


def fetch():
    os.makedirs(LOCAL_OUT, exist_ok=True)
    for fn in FETCH_FILES:
        r = ssh(f"cat {W}/out_{TAG}/{fn} 2>/dev/null", timeout=120)
        if r.returncode == 0 and r.stdout:
            outp = os.path.join(LOCAL_OUT, fn)
            open(outp, "wb").write(r.stdout)
            print(f"fetched {fn} ({len(r.stdout)} bytes)")
        else:
            print(f"MISSING {fn}")
    r = ssh(f"tail -60 {W}/log_{TAG}.txt 2>/dev/null", timeout=60)
    open(os.path.join(LOCAL_OUT, "run.log"), "w").write(
        r.stdout.decode(errors="ignore"))
    print("fetched run.log tail")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "stage":
        stage()
    elif a[0] == "launch":
        launch()
    elif a[0] == "poll":
        sys.exit(poll("--wait" in a))
    elif a[0] == "fetch":
        fetch()
    else:
        print(__doc__)
        sys.exit(2)
