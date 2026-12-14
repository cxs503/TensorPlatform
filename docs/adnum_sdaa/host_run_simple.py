#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Simple host runner for C01/C02 SDAA benchmark (m32106).

Transfers the pinned source + adapter to the 99 host, runs the adapter in
an isolated SDAA container, then copies results back. No polling loop --
just waits for the container to exit (with a hard timeout).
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


def ssh(args, stdin=None, timeout=900):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True, timeout=timeout + 10)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True, choices=["c01", "c02"])
    ap.add_argument("--src", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", default=".")
    ap.add_argument("--adapter-args", default="")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()

    tag = f"{args.case}_{int(time.time())}"
    wt = f"/tmp/adnum_sdaa_{tag}"
    out = f"/tmp/adnum_sdaa_out_{tag}"
    cname = f"adnum_{args.case}_sdaa_{tag}"

    # ① transfer source (tar over pipe)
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

    # ③ card lock
    card = -1
    for c in range(32):
        r = ssh(f"mkdir /tmp/sdaa_locks/card{c} 2>/dev/null && echo OK")
        if r.returncode == 0 and b"OK" in r.stdout:
            card = c
            break
    assert card >= 0, "no free card"
    print(f"[sdaa] case={args.case} card={card} tag={tag}", flush=True)

    # ④ run container (blocking)
    cmd = (f"docker run --rm --name {cname} --device /dev/tcaicard{card} "
           f"-v {wt}:/work -v {out}:/out {IMG} "
           f"bash -c 'source /opt/tecoai/setvars.sh 2>/dev/null; "
           f"python3 /work/run_adapter.py --src /work/src_repo --out /out "
           f"{args.adapter_args}'")
    t0 = time.time()
    r = ssh(cmd, timeout=args.timeout)
    wall = time.time() - t0
    print(f"[sdaa] container finished wall={wall:.1f}s rc={r.returncode}", flush=True)

    # ⑤ collect results
    os.makedirs(args.out, exist_ok=True)
    rlog = ssh(f"docker logs {cname} 2>&1 | tail -200")
    open(f"{args.out}/sdaa_run.log", "w").write(
        f"case={args.case} card={card} tag={tag}\n" + rlog.stdout.decode(errors="ignore"))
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
        f"rmdir /tmp/sdaa_locks/card{card} 2>/dev/null; true")
    print(f"[sdaa] DONE result_json={'OK' if ok else 'MISSING'} -> {args.out}/", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
