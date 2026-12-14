#!/usr/bin/env python3
"""Local launcher for the ADNUM-SDAA C19/C20 real-SDAA runs (m32110).

Reuses the approved sdaa_fs_probe.py channel (in-process credentials, never
printed). Stages a read-only pinned source checkout + the driver, then
launches hostcmd_c19.sh / hostcmd_c20.sh under nohup and polls for completion.

usage:
  sdaa_c_driver.py stage <case> <repo> <sha>
  sdaa_c_driver.py launch <case> <dtype> <tag>
  sdaa_c_driver.py poll <case> <tag> [--wait]
  sdaa_c_driver.py fetch <case> <tag>
"""
import os
import subprocess
import sys
import time

HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
W = "/tmp/adnum_sdaa_m32110"
ROOT = os.path.dirname(os.path.abspath(__file__))

CASES = {
    "c19": dict(repo="TensorFEM", sha="67245e91722d855fc4faf5c5b347926a8a3ac38c",
                driver="run_c19_sdaa.py", hostcmd="hostcmd_c19.sh",
                subdir="c19_1544"),
    "c20": dict(repo="TensorPhysics", sha="33c1fafba429c8bd56834fea4929d827ef1f2aa9",
                driver="run_c20_sdaa.py", hostcmd="hostcmd_c20.sh",
                subdir="c20_630"),
}


def ssh(args, timeout=120, stdin=None):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True,
                          timeout=timeout + 10)


def stage(case, repo, sha):
    """Read-only pinned checkout via git archive (source repo untouched)."""
    tar = subprocess.run(
        ["git", "-C", f"/root/tensor-ecosystem/{repo}",
         "archive", "--format=tar.gz", sha],
        capture_output=True)
    assert tar.returncode == 0, tar.stderr.decode()[-300:]
    r = ssh(f"mkdir -p {W}/src_repo {W}/scripts {W}/out && true")
    assert r.returncode == 0, r.stderr.decode()[-300:]
    r = ssh(f"tar xzf - -C {W}/src_repo", stdin=tar.stdout, timeout=300)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    # ship driver + hostcmd
    cdir = os.path.join(ROOT, CASES[case]["subdir"])
    for fn in (CASES[case]["driver"], CASES[case]["hostcmd"]):
        data = open(os.path.join(cdir, fn), "rb").read()
        r = ssh(f"cat > {W}/scripts/{fn}", stdin=data, timeout=60)
        assert r.returncode == 0, f"{fn}: {r.stderr.decode()[-200:]}"
    r = ssh(f"chmod +x {W}/scripts/{CASES[case]['hostcmd']} && "
            f"ls {W}/src_repo/src | head -3 && echo STAGE_OK")
    print(r.stdout.decode().strip())
    assert b"STAGE_OK" in r.stdout, "stage failed"


def launch(case, dtype, tag):
    inner = (f"cd {W} && bash scripts/{CASES[case]['hostcmd']} {dtype} {tag} "
             f"> run_{case}_{tag}.log 2>&1; "
             f"echo LAUNCH_DONE_RC=$? >> run_{case}_{tag}.log")
    r = ssh(f"nohup bash -c '{inner}' > /dev/null 2>&1 & echo launched_{case}_{tag}",
            timeout=60)
    print(r.stdout.decode().strip())
    if r.returncode != 0:
        print("LAUNCH FAILED:", r.stderr.decode()[-300:])
        sys.exit(1)


def poll(case, tag, wait=False):
    while True:
        r = ssh(f"tail -4 {W}/run_{case}_{tag}.log 2>/dev/null; "
                f"grep -c LAUNCH_DONE_RC {W}/run_{case}_{tag}.log 2>/dev/null",
                timeout=60)
        out = r.stdout.decode(errors="ignore")
        lines = [l for l in out.strip().splitlines() if l.strip()]
        done = lines and lines[-1].strip() == "1"
        print(f"[poll {case} {tag}] " + " | ".join(lines[-3:])[:300])
        if done:
            return 0
        if not wait:
            return 1
        time.sleep(25)


def fetch(case, tag):
    cdir = os.path.join(ROOT, CASES[case]["subdir"])
    outdir = os.path.join(cdir, f"{case}_{tag}")
    os.makedirs(outdir, exist_ok=True)
    for fn in ("results.json", "timings.csv", "device_info.txt"):
        r = ssh(f"cat {W}/out_{case}_{tag}/{fn} 2>/dev/null", timeout=120)
        if r.returncode == 0 and r.stdout:
            open(os.path.join(outdir, fn), "wb").write(r.stdout)
            print(f"fetched {fn} ({len(r.stdout)} bytes)")
        else:
            print(f"MISSING {fn}")
    r = ssh(f"tail -30 {W}/log_{case}_{tag}.txt 2>/dev/null", timeout=60)
    open(os.path.join(outdir, "run.log"), "w").write(
        r.stdout.decode(errors="ignore"))
    print("fetched run.log tail")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "stage":
        stage(a[1], a[2], a[3])
    elif a[0] == "launch":
        launch(a[1], a[2], a[3])
    elif a[0] == "poll":
        sys.exit(poll(a[1], a[2], "--wait" in a))
    elif a[0] == "fetch":
        fetch(a[1], a[2])
