#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local runner: execute probe_sdaa_ad_ops.py on a REAL SDAA card (m31970).

Channel: the approved 99-host wrapper pattern (same as
/root/tp-agent/cluster/sdaa_fs_probe.py). Host/credential constants are
imported from that approved channel file (or ADNUM_SDAAH_HOST /
ADNUM_SDAAH_CRED env overrides) so that NO internal IP, credential path or
secret is ever written into this repository.

The long docker run happens ON THE REMOTE HOST (remote nohup); every LOCAL
command is a short ssh round-trip, so local compute stays well under the
<10-min short-test rule.

Subcommands:
  lock    [--card N]   atomic card lock (mkdir /tmp/sdaa_locks/cardN), print card
  stage   <card>       stage probe+harness into host temp dir (tar over ssh stdin)
  launch  <card>       remote nohup docker run (isolated container, real card)
  poll    <card>       remote job status: RUNNING | DONE | GONE
  fetch   <card>       tar /out back into ./probe_out
  cleanup <card>       docker rm -f + rm host temp dirs + rmdir card lock (ALWAYS run)

Protocol invariants (per ADNUM-SDAA-00 spec):
  * single remote compute command <= 20 min (probe self-budget 18 min)
  * cleanup runs in the driver's finally regardless of success/failure
"""
import argparse
import io
import os
import subprocess
import sys
import tarfile
import time

REG = os.path.dirname(os.path.abspath(__file__))
TAG = "m31970"
WT = f"/tmp/adnum_sdaa_{TAG}"
OUT = f"/tmp/adnum_sdaa_{TAG}_out"
IMG = "lbm_test:snap_1114"
PROBE_TIMEOUT_S = 1080  # 18 min, below the 20-min single-command cap


def _channel():
    try:
        sys.path.insert(0, "/root/tp-agent/cluster")
        import sdaa_fs_probe as ch  # noqa: E402  (module-level: constants only)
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
    return f"adnum_sdaa_{TAG}_card{card}"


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
    r = ssh(f"mkdir -p {WT} {OUT} && rm -f {WT}/probe_sdaa_ad_ops.py "
            f"{WT}/bench_harness.py && rm -rf {OUT}/*", timeout=60)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for f in ("probe_sdaa_ad_ops.py", "bench_harness.py"):
            tf.add(os.path.join(REG, f), arcname=f)
    r = ssh(f"tar xzf - -C {WT}", stdin=buf.getvalue(), timeout=120)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    print("staged")


def cmd_launch(a):
    ssh, img = _channel()
    inner = (f"source /opt/tecoai/setvars.sh >/dev/null 2>&1; cd /work; "
             f"PROBE_OUT=/out timeout {PROBE_TIMEOUT_S} "
             f"python3 probe_sdaa_ad_ops.py > /out/probe.log 2>&1; "
             f"echo \$? > /out/PROBE_RC")
    cmd = (f"docker run --rm --name {cname(a.card)} --device /dev/tcaicard{a.card} "
           f"-v {WT}:/work -v {OUT}:/out {img} bash -c '{inner}'")
    r = ssh(f"nohup bash -c \"{cmd}\" > {OUT}/docker.log 2>&1 & echo LAUNCHED",
            timeout=60)
    assert r.returncode == 0 and b"LAUNCHED" in r.stdout, r.stderr.decode()[-300:]
    print("launched")


def cmd_poll(a):
    ssh, _ = _channel()
    r = ssh(f"if [ -f {OUT}/PROBE_RC ]; then echo DONE; "
            f"elif docker ps --format '{{{{.Names}}}}' | grep -q "
            f"^{cname(a.card)}$; then echo RUNNING; else echo GONE; fi",
            timeout=60)
    print(r.stdout.decode().strip() or "GONE")


def cmd_fetch(a):
    ssh, _ = _channel()
    r = ssh(f"tar czf - -C {OUT} .", timeout=180)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    dest = os.path.join(REG, "probe_out")
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r:gz") as tf:
        tf.extractall(dest)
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
