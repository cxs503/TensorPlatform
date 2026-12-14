#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Host-side orchestration for C01/C02 real SDAA runs (m32106).

Uses the approved sdaa_fs_probe.py channel: sshpass to the 99 host,
atomic card lock (/tmp/sdaa_locks/card<N>), isolated docker container
(lbm_test:snap_1114) with --device /dev/tcaicard<N>, finally cleanup.

Usage:
  python3 host_run_sdaa.py --case c01 --src <pinned-src-dir> --adapter <adapter.py>
                            [--card N] [--out <local-out-dir>]

The adapter script + pinned source are tar'd over the ssh pipe (the only
stdin), extracted on the host, then the container runs the adapter with
the source mounted at /work/src_repo and output at /out.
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


def ssh(args, stdin=None, timeout=600):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True, timeout=timeout + 10)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True, choices=["c01", "c02"])
    ap.add_argument("--src", required=True, help="pinned source dir (local)")
    ap.add_argument("--adapter", required=True, help="adapter script (local)")
    ap.add_argument("--card", type=int, default=-1)
    ap.add_argument("--out", default=".", help="local output dir")
    ap.add_argument("--poll", type=int, default=30)
    ap.add_argument("--adapter-args", default="", help="extra args for the adapter")
    ap.add_argument("--timeout", type=int, default=1500)
    args = ap.parse_args()

    tag = f"{args.case}_{int(time.time())}"
    wt = f"/tmp/adnum_sdaa_{tag}"
    out = f"/tmp/adnum_sdaa_out_{tag}"
    cname = f"adnum_{args.case}_sdaa_{tag}"

    # ① 打包传输（tar 过管道=该 ssh 的唯一 stdin）
    tar = subprocess.run(["tar", "czf", "-", "-C", args.src, "."],
                         capture_output=True)
    assert tar.returncode == 0, tar.stderr.decode()[:200]
    # extract the pinned source under {wt}/src_repo so the container sees it
    # at /work/src_repo (the adapter's --src contract); adapter goes at {wt}/run_adapter.py
    r = ssh(f"mkdir -p {wt}/src_repo {out} && tar xzf - -C {wt}/src_repo && "
            f"mkdir -p /tmp/sdaa_locks", stdin=tar.stdout, timeout=180)
    assert r.returncode == 0, r.stderr.decode()[-300:]

    # ② 卡锁（自动挑闲卡）
    card = args.card
    if card < 0:
        for c in range(32):
            r = ssh(f"mkdir /tmp/sdaa_locks/card{c} 2>/dev/null && echo OK")
            if r.returncode == 0 and b"OK" in r.stdout:
                card = c
                break
        assert card >= 0, "32 卡全忙"
    else:
        r = ssh(f"mkdir /tmp/sdaa_locks/card{card} 2>/dev/null && echo OK")
        assert b"OK" in r.stdout, f"卡{card}被占"
    print(f"[sdaa] case={args.case} card={card} tag={tag}", flush=True)

    # ③ 传适配脚本
    adapter = open(args.adapter, "rb").read()
    r = ssh(f"cat > {wt}/run_adapter.py", stdin=adapter)
    assert r.returncode == 0, r.stderr.decode()[-200:]

    # ④ 起容器
    env = f"-e {args.case.upper()}_SRC=/work/src_repo -e {args.case.upper()}_OUT=/out"
    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v {wt}:/work -v {out}:/out {env} {IMG} "
            f"bash -c 'source /opt/tecoai/setvars.sh 2>/dev/null; "
            f"python3 /work/run_adapter.py --src /work/src_repo --out /out {args.adapter_args}'")
    assert r.returncode == 0, r.stderr.decode()[:-300]
    print(f"[sdaa] container={cname} started", flush=True)

    # ⑤ 轮询到容器退出
    t0 = time.time()
    while True:
        r = ssh(f"docker ps -a --filter name={cname} --format '{{{{.Status}}}}' "
                f"&& docker logs --tail 3 {cname} 2>&1 | tail -3")
        log_tail = r.stdout.decode(errors="ignore")
        if "Exited" in log_tail.split("\n")[0] if "\n" in log_tail else False:
            break
        if "Exited" in log_tail:
            break
        if time.time() - t0 > args.timeout:
            print("[sdaa] TIMEOUT, killing")
            ssh(f"docker rm -f {cname}")
            break
        print(f"[sdaa] polling {int(time.time()-t0)}s: "
              f"{log_tail.strip().splitlines()[-1][:100] if log_tail.strip() else ''}",
              flush=True)
        time.sleep(args.poll)

    # ⑥ 回收 + 清场
    os.makedirs(args.out, exist_ok=True)
    rlog = ssh(f"docker logs {cname} 2>&1 | tail -200")
    rj = ssh(f"cat {out}/results.json 2>/dev/null")
    rdev = ssh(f"cat {out}/device_info.txt 2>/dev/null")
    open(f"{args.out}/sdaa_run.log", "w").write(
        f"case={args.case} card={card} tag={tag}\n"
        + rlog.stdout.decode(errors="ignore"))
    ok = False
    try:
        j = json.loads(rj.stdout.decode(errors="ignore").strip())
        json.dump(j, open(f"{args.out}/results.json", "w"), indent=2)
        ok = True
    except Exception:
        pass
    if rdev.stdout:
        open(f"{args.out}/device_info.txt", "wb").write(rdev.stdout)
    ssh(f"docker rm -f {cname} >/dev/null 2>&1; rm -rf {wt} {out}; "
        f"rmdir /tmp/sdaa_locks/card{card} 2>/dev/null; true")
    print(f"[sdaa] DONE case={args.case} result_json={'OK' if ok else 'MISSING'} "
          f"-> {args.out}/", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
