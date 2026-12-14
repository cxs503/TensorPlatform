#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Remote SDAA runner for C16/C17 TensorSPH cases (m32109).

Uses the approved 99-host channel (same as run_probe_sdaa.py).
Subcommands:
  lock    [--card N]   atomic card lock, print card
  stage   <card>       stage driver + source archive into host temp dir
  launch  <card>       remote nohup docker run (isolated container, real card)
  poll    <card>       remote job status: RUNNING | DONE | GONE
  fetch   <card>       tar /out back into local out_dir
  cleanup <card>       docker rm -f + rm host temp dirs + rmdir card lock
"""
import argparse
import io
import os
import subprocess
import sys
import tarfile
import time

REG = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.basename(REG)  # c16_1280 or c17_1278
TAG = f"adnum_sdaa_{CASE}"
WT = f"/tmp/c16_sdaa_run"
OUT = f"/tmp/{TAG}_out"
IMG = "lbm_test:snap_1114"
DRIVER = os.path.join(REG, "run_c16_sdaa.py") if "c16" in CASE else os.path.join(REG, "run_c17_sdaa.py")
SRC_SHA = "4b926dbb985fcd73c673cbd8a9ec5488039e89ee" if "c16" in CASE else "55adf778e3caad0222a2eb991e3bf614b0a5d842"
SRC_REPO = "/root/tensor-ecosystem/TensorSPH"
LOCAL_OUT = REG  # local output directory

PROBE_TIMEOUT_S = 1080  # 18 min


def _channel():
    try:
        sys.path.insert(0, "/root/tp-agent/cluster")
        import sdaa_fs_probe as ch
        return ch.ssh, ch.IMG
    except Exception:
        host = os.environ["ADNUM_SDAAH_HOST"]
        cred = os.environ["ADNUM_SDAAH_CRED"]
        img = os.environ.get("ADNUM_SDAAH_IMG", IMG)

        def ssh(args, stdin=None, timeout=120):
            cmd = ["timeout", str(timeout), "sshpass", "-f", cred, "ssh",
                   "-o", "StrictHostKeyChecking=no", host, args]
            return subprocess.run(cmd, input=stdin, capture_output=True,
                                  timeout=timeout + 10)
        return ssh, img


def cname(card: int) -> str:
    return f"{TAG}_card{card}"


def cmd_lock(a):
    ssh, _ = _channel()
    if a.card >= 0:
        r = ssh(f"mkdir /tmp/sdaa_locks/card{a.card} 2>/dev/null && echo OK",
                timeout=30)
        assert r.returncode == 0 and b"OK" in r.stdout, f"card {a.card} busy"
        print(a.card)
        return
    for c in range(32):
        r = ssh(f"mkdir /tmp/sdaa_locks/card{c} 2>/dev/null && echo OK",
                timeout=30)
        if r.returncode == 0 and b"OK" in r.stdout:
            print(c)
            return
    raise SystemExit("all 32 SDAA cards busy")


def cmd_stage(a):
    ssh, _ = _channel()
    r = ssh(f"mkdir -p {WT} {OUT} && rm -rf {WT}/* {OUT}/*", timeout=60)
    assert r.returncode == 0, r.stderr.decode()[-300:]

    # Stage source archive using git archive (pinned SHA, not current HEAD)
    # Extract to {WT}/_tmp_src/ then rename to {WT}/src_repo/
    proc = subprocess.run(
        ["git", "-C", SRC_REPO, "archive", "--format=tar", SRC_SHA],
        capture_output=True
    )
    assert proc.returncode == 0, f"git archive failed: {proc.stderr.decode()}"
    # Transfer and extract to _tmp_src, then rename
    r = ssh(f"mkdir -p {WT}/_tmp_src && tar xf - -C {WT}/_tmp_src",
            stdin=proc.stdout, timeout=600)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    r = ssh(f"mv {WT}/_tmp_src {WT}/src_repo", timeout=30)
    assert r.returncode == 0, r.stderr.decode()[-300:]

    # Stage driver script (gzip compressed)
    driver_tar = io.BytesIO()
    with tarfile.open(fileobj=driver_tar, mode="w:gz") as tf:
        tf.add(DRIVER, arcname="run_c16_sdaa.py" if "c16" in CASE else "run_c17_sdaa.py")
    r = ssh(f"tar xzf - -C {WT}", stdin=driver_tar.getvalue(), timeout=60)
    assert r.returncode == 0, r.stderr.decode()[-300:]

    print("staged")


def cmd_launch(a):
    ssh, img = _channel()
    driver_name = "run_c16_sdaa.py" if "c16" in CASE else "run_c17_sdaa.py"
    # The container mounts WT as /work, so the driver is at /work/<driver_name>
    inner = (f"source /opt/tecoai/setvars.sh >/dev/null 2>&1; "
             f"timeout {PROBE_TIMEOUT_S} python3 /work/{driver_name} "
             f"--src /work/src_repo --out /out 2>&1; "
             f"echo \$? > /out/RUN_RC")
    cmd = (f"docker run --rm --name {cname(a.card)} --device /dev/tcaicard{a.card} "
           f"-v {WT}:/work -v {OUT}:/out {img} bash -c '{inner}'")
    r = ssh(f"nohup bash -c \"{cmd}\" > {OUT}/docker.log 2>&1 & echo LAUNCHED",
            timeout=60)
    assert r.returncode == 0 and b"LAUNCHED" in r.stdout, r.stderr.decode()[-300:]
    print("launched")


def cmd_poll(a):
    ssh, _ = _channel()
    r = ssh(f"if [ -f {OUT}/RUN_RC ]; then echo DONE; "
            f"elif docker ps --format '{{{{.Names}}}}' | grep -q "
            f"^{cname(a.card)}$; then echo RUNNING; else echo GONE; fi",
            timeout=60)
    print(r.stdout.decode().strip() or "GONE")


def cmd_fetch(a):
    ssh, _ = _channel()
    r = ssh(f"tar czf - -C {OUT} .", timeout=180)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r:gz") as tf:
        tf.extractall(LOCAL_OUT)
    print("fetched")


def cmd_cleanup(a):
    ssh, _ = _channel()
    ssh(f"docker rm -f {cname(a.card)} 2>/dev/null; rm -rf {WT} {OUT}",
        timeout=90)
    ssh(f"rmdir /tmp/sdaa_locks/card{a.card} 2>/dev/null", timeout=30)
    print("cleaned")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lock")
    p.add_argument("--card", type=int, default=-1)
    for name in ("stage", "launch", "poll", "fetch", "cleanup"):
        sp = sub.add_parser(name)
        sp.add_argument("card", type=int)
    a = ap.parse_args()
    {"lock": cmd_lock, "stage": cmd_stage, "launch": cmd_launch,
     "poll": cmd_poll, "fetch": cmd_fetch, "cleanup": cmd_cleanup}[a.cmd](a)


if __name__ == "__main__":
    main()
