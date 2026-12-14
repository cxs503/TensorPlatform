#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Background SDAA host runner for C01/C02 (m32106).

Splits the host_run_sdaa.py flow into two <120s steps so it can be driven
from the local run_shell (which has a 120s per-command cap):

  step1 (--start):  tar the pinned source + adapter to the 99 host, pick a
                    free card, launch the isolated SDAA container (docker
                    run -d), print the tag.  Returns in <60s.
  step2 (--poll):   poll the container until it exits, then fetch
                    results.json / device_info.txt / sdaa_run.log into the
                    local --out dir and clean up (docker rm, rm tmp, rmdir
                    lock).  Each poll call is <60s; call it repeatedly.

Usage:
  python3 host_run_bg.py --start --case c02 --src <dir> --adapter <py> \
      --out <dir> [--adapter-args "..."]
  python3 host_run_bg.py --poll --tag <tag> --out <dir> [--timeout 1200]
"""
import argparse
import json
import os
import subprocess
import sys
import time

HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
IMG = "lbm_test:snap_1114"


def ssh(args, stdin=None, timeout=120):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True, timeout=timeout + 10)


def start(args):
    tag = f"{args.case}_{int(time.time())}"
    wt = f"/tmp/adnum_sdaa_{tag}"
    out = f"/tmp/adnum_sdaa_out_{tag}"
    cname = f"adnum_{args.case}_sdaa_{tag}"

    # ① transfer pinned source (tar over pipe = the only stdin)
    tar = subprocess.run(["tar", "czf", "-", "-C", args.src, "."],
                         capture_output=True)
    assert tar.returncode == 0, tar.stderr.decode()[:200]
    r = ssh(f"mkdir -p {wt}/src_repo {out} && tar xzf - -C {wt}/src_repo && "
            f"mkdir -p /tmp/sdaa_locks", stdin=tar.stdout, timeout=180)
    assert r.returncode == 0, r.stderr.decode()[-300:]

    # ② transfer adapter
    adapter = open(args.adapter, "rb").read()
    r = ssh(f"cat > {wt}/run_adapter.py", stdin=adapter)
    assert r.returncode == 0, r.stderr.decode()[-200:]

    # ③ card lock (auto-pick free card)
    card = -1
    for c in range(32):
        r = ssh(f"mkdir /tmp/sdaa_locks/card{c} 2>/dev/null && echo OK")
        if r.returncode == 0 and b"OK" in r.stdout:
            card = c
            break
    assert card >= 0, "32 卡全忙"
    print(f"[sdaa] case={args.case} card={card} tag={tag}", flush=True)

    # ④ launch container (detached)
    env = f"-e {args.case.upper()}_SRC=/work/src_repo -e {args.case.upper()}_OUT=/out"
    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v {wt}:/work -v {out}:/out {env} {IMG} "
            f"bash -c 'source /opt/tecoai/setvars.sh 2>/dev/null; "
            f"python3 /work/run_adapter.py --src /work/src_repo --out /out "
            f"{args.adapter_args}'")
    assert r.returncode == 0, r.stderr.decode()[:-300]
    print(f"[sdaa] container={cname} started (tag={tag})", flush=True)
    # persist the tag for the poll step
    with open(os.path.join(args.out, ".sdaa_tag"), "w") as f:
        f.write(tag)
    return 0


def poll(args):
    """One-shot poll: check the container; if still running return 2 (caller
    re-polls), if exited collect results and clean up."""
    tag = args.tag
    wt = f"/tmp/adnum_sdaa_{tag}"
    out = f"/tmp/adnum_sdaa_out_{tag}"
    cname = f"adnum_{args.case}_sdaa_{tag}"
    r = ssh(f"docker ps -a --filter name={cname} --format '{{{{.Status}}}}'")
    status = r.stdout.decode(errors="ignore").strip()
    if not status:
        print(f"[sdaa] container {cname} not found (already cleaned?)", flush=True)
        return 1
    if "Exited" not in status:
        print(f"[sdaa] still running: {status[:60]}", flush=True)
        return 2

    # ⑤ collect
    os.makedirs(args.out, exist_ok=True)
    rlog = ssh(f"docker logs {cname} 2>&1 | tail -200")
    open(f"{args.out}/sdaa_run.log", "w").write(
        f"case={args.case} tag={args.tag}\n" + rlog.stdout.decode(errors="ignore"))
    rj = ssh(f"cat {out}/results.json 2>/dev/null")
    rdev = ssh(f"cat {out}/device_info.txt 2>/dev/null")
    ok = False
    if rj.stdout:
        try:
            j = json.loads(rj.stdout.decode(errors="ignore").strip())
            json.dump(j, open(f"{args.out}/results.json", "w"), indent=2)
            ok = True
        except Exception as e:
            print(f"[sdaa] results parse failed: {e}", flush=True)
    if rdev.stdout:
        open(f"{args.out}/device_info.txt", "wb").write(rdev.stdout)

    # ⑥ cleanup
    ssh(f"docker rm -f {cname} >/dev/null 2>&1; rm -rf {wt} {out}; "
        f"rmdir /tmp/sdaa_locks/card* 2>/dev/null; true")
    print(f"[sdaa] DONE result_json={'OK' if ok else 'MISSING'} -> {args.out}/", flush=True)
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", action="store_true")
    ap.add_argument("--poll", action="store_true")
    ap.add_argument("--case", required=True, choices=["c01", "c02"])
    ap.add_argument("--src", default="")
    ap.add_argument("--adapter", default="")
    ap.add_argument("--out", default=".")
    ap.add_argument("--adapter-args", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--timeout", type=int, default=1200)
    args = ap.parse_args()

    if args.start:
        return start(args)
    elif args.poll:
        if not args.tag:
            # read the persisted tag
            tp = os.path.join(args.out, ".sdaa_tag")
            if os.path.exists(tp):
                args.tag = open(tp).read().strip()
            else:
                print("[sdaa] no tag found; pass --tag", flush=True)
                return 1
        return poll(args)
    else:
        print("need --start or --poll", flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
