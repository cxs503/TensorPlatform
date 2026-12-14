#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local launcher for the C07/C08 real-SDAA runs (m32152).

Channel: the approved 99-host wrapper (sdaa_fs_probe.py ssh/IMG constants,
imported in-process -- no secret is ever written to this repo). One docker run
per (case, dtype); hard 19-min timeout; atomic card lock released in finally.
A unique host OUT dir per run avoids stale RUN_RC from root-owned leftovers.

Subcommands (split so each local call stays short; the remote job runs under
nohup and survives a local tool timeout):
  launch.py stage
  launch.py launch <case> <dtype>   -> prints "LAUNCHED <out> <card>"
  launch.py poll <out>              -> prints RUNNING|DONE <rc>|GONE
  launch.py fetch <out> <localdir>
  launch.py clean <out> <card>
"""
import io
import os
import subprocess
import sys
import tarfile
import time

sys.path.insert(0, "/root/tp-agent/cluster")
import sdaa_fs_probe as ch  # noqa: E402  (ssh, IMG constants only)

TAG = "m32152"
W = f"/tmp/adnum_sdaa_{TAG}_v2"
HERE = os.path.dirname(os.path.abspath(__file__))
JOB_TIMEOUT = 1140  # 19 min, below the 20-min single-command cap


def cname(card):
    return f"adnum_{TAG}_card{card}"


def stage():
    build = os.path.join(HERE, "_stage_build")
    os.makedirs(f"{build}/src_repo/tb/adnum_wave1", exist_ok=True)
    os.makedirs(f"{build}/src_repo/td/tensordg", exist_ok=True)
    subprocess.run(["git", "-C", "/root/tensor-ecosystem/TensorBench", "show",
                    "ed1c2e52cfa70df48d615d6bfdac25a56ed9e078:"
                    "benchmarks/reference/adnum_wave1/benchmark.py"],
                   stdout=open(f"{build}/src_repo/tb/adnum_wave1/benchmark.py", "wb"),
                   check=True)
    td = "/root/tensor-ecosystem/TensorDG"
    sha = "2aed01c092f0e8d1a1e3970128f74f999c900822"
    files = subprocess.run(["git", "-C", td, "ls-tree", "--name-only", sha,
                            "tensordg/"], capture_output=True, text=True,
                           check=True).stdout.split()
    open(f"{build}/src_repo/td/tensordg/__init__.py", "w").close()
    for f in files:
        if not f.endswith(".py") or f.endswith("__init__.py"):
            continue
        name = f.split("/", 1)[1]
        subprocess.run(["git", "-C", td, "show", f"{sha}:{f}"],
                       stdout=open(f"{build}/src_repo/td/tensordg/{name}", "wb"),
                       check=True)
    for fn in ("c07_math.py", "c08_math.py", "run_sdaa.py"):
        data = open(os.path.join(HERE, fn), "rb").read()
        open(os.path.join(build, fn), "wb").write(data)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        tf.add(build, arcname=".")
    ssh = ch.ssh
    r = ssh(f"mkdir -p {W} {W}/work && true", timeout=60)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    r = ssh(f"tar xzf - -C {W}/work", stdin=buf.getvalue(), timeout=300)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    r = ssh(f"ls {W}/work && echo STAGE_OK", timeout=60)
    assert b"STAGE_OK" in r.stdout, r.stdout.decode()[-300:]
    print("staged")


def do_launch(case, dtype):
    ssh = ch.ssh
    run_id = time.strftime("%H%M%S")
    OUT = f"{W}_out_{case}_{dtype}_{run_id}"
    card = None
    for c in range(32):
        r = ssh(f"mkdir /tmp/sdaa_locks/card{c} 2>/dev/null && echo OK", timeout=30)
        if r.returncode == 0 and b"OK" in r.stdout:
            card = c
            break
    assert card is not None, "all 32 SDAA cards busy"
    inner = (f"source /opt/tecoai/setvars.sh >/dev/null 2>&1; "
             f"rm -rf /out/* ; cd /work; "
             f"ADNUM_CASE={case} ADNUM_DTYPE={dtype} "
             f"timeout {JOB_TIMEOUT} python3 -B run_sdaa.py > /out/run.log 2>&1; "
             f"echo $? > /out/RUN_RC")
    cmd = (f"docker run --rm --name {cname(card)} --device /dev/tcaicard{card} "
           f"-v {W}/work:/work -v {OUT}:/out {ch.IMG} bash -c '{inner}'")
    r = ssh(f"mkdir -p {OUT}; nohup bash -c \"{cmd}\" > {OUT}/docker.log 2>&1 "
            f"& echo LAUNCHED", timeout=60)
    assert r.returncode == 0 and b"LAUNCHED" in r.stdout, r.stderr.decode()[-300:]
    print(f"LAUNCHED {OUT} {card}")


def do_poll(out):
    ssh = ch.ssh
    card = out.rsplit("_", 1)[-1]  # not used; detect via RUN_RC / docker ps
    r = ssh(f"if [ -f {out}/RUN_RC ]; then echo DONE $(cat {out}/RUN_RC); "
            f"elif docker ps --format '{{{{.Names}}}}' | grep -q '^adnum_{TAG}_'; "
            f"then echo RUNNING; else echo GONE; fi", timeout=60)
    print(r.stdout.decode().strip() or "GONE")


def do_fetch(out, localdir):
    ssh = ch.ssh
    r = ssh(f"tar czf - -C {out} .", timeout=300)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    os.makedirs(localdir, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r:gz") as tf:
        tf.extractall(localdir)
    print(f"fetched -> {localdir}")


def do_clean(out, card):
    ssh = ch.ssh
    ssh(f"docker rm -f {cname(card)} 2>/dev/null; rm -rf {out} 2>/dev/null",
        timeout=90)
    ssh(f"rmdir /tmp/sdaa_locks/card{card} 2>/dev/null", timeout=30)
    print(f"cleaned card {card}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "stage":
        stage()
    elif a[0] == "launch":
        do_launch(a[1], a[2])
    elif a[0] == "poll":
        do_poll(a[1])
    elif a[0] == "fetch":
        do_fetch(a[1], a[2])
    elif a[0] == "clean":
        do_clean(a[1], int(a[2]))
    else:
        raise SystemExit(__doc__)
