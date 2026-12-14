#!/usr/bin/env python3
"""Host-side SDAA runner for ADNUM C13 (detached docker + short polling).

The local machine is only an SSH client (no heavy compute).  The remote docker
container runs detached so it survives between short local poll commands.

Subcommands:
  launch <phase> [card]   stage + lock card + docker run -d  -> prints RUNID
  poll   <runid>          status + log tail (short)
  collect <runid> <phase> collect /out artifacts + cleanup (unlock card)

Never prints credential contents.
"""
import os, subprocess, sys, time, tarfile, shutil

HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
IMG = "lbm_test:snap_1114"
HERE = os.path.dirname(os.path.abspath(__file__))
STAGE = os.path.join(HERE, "_stage")
META = os.path.join(HERE, "sdaa_runs")


def ssh(args, stdin=None, timeout=120):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", HOST, args]
    return subprocess.run(cmd, input=stdin, capture_output=True, timeout=timeout + 15)


def stage():
    if os.path.exists(STAGE):
        shutil.rmtree(STAGE)
    os.makedirs(STAGE)
    for f in ("sdaa_c13_driver.py", "bfl_sdaa.py"):
        shutil.copy(os.path.join(HERE, f), STAGE)
    for f in ("torch_jvp_shim.py", "sitecustomize.py"):
        shutil.copy(os.path.join(HERE, "src", f), STAGE)
    src = os.path.join(HERE, "src", "src", "tensorlbm")
    dst = os.path.join(STAGE, "src", "tensorlbm")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copytree(src, dst)
    tar = os.path.join(HERE, "_stage.tar.gz")
    with tarfile.open(tar, "w:gz") as t:
        t.add(STAGE, arcname=".")
    return tar


def cmd_launch(phase, card):
    runid = int(time.time()) % 1000000
    wt = f"/tmp/adnum_sdaa_c13_work_{runid}"
    out = f"/tmp/adnum_sdaa_c13_out_{runid}"
    cname = f"sdaa_c13_{phase}_{runid}"
    tar = stage()
    r = ssh(f"mkdir -p {wt} {out} && tar xzf - -C {wt}",
            stdin=open(tar, "rb").read(), timeout=240)
    assert r.returncode == 0, r.stderr.decode()[-300:]
    if card < 0:
        for c in range(32):
            r = ssh(f"mkdir /tmp/sdaa_locks/card{c} 2>/dev/null && echo OK")
            if "OK" in r.stdout.decode():
                card = c
                break
        if card < 0:
            raise SystemExit("NO_FREE_CARD")
    else:
        r = ssh(f"mkdir /tmp/sdaa_locks/card{card} 2>/dev/null && echo OK")
        assert "OK" in r.stdout.decode(), f"card{card} locked"
    env = ("-e C13_OUT=/out -e PYTHONPATH=/work/src:/work "
           "-e OMP_NUM_THREADS=1 -e TORCH_DEVICE_BACKEND_AUTOLOAD=0 "
           "-e PYTHONDONTWRITEBYTECODE=1")
    r = ssh(f"docker run -d --name {cname} --device /dev/tcaicard{card} "
            f"-v {wt}:/work -v {out}:/out {env} {IMG} "
            f"bash -c 'source /opt/tecoai/setvars.sh >/dev/null 2>&1; "
            f"cd /work && python3 sdaa_c13_driver.py {phase} > /out/driver.log 2>&1'")
    assert r.returncode == 0, r.stderr.decode()[-300:]
    os.makedirs(META, exist_ok=True)
    meta = {"runid": runid, "phase": phase, "card": card, "cname": cname,
            "wt": wt, "out": out, "launched": time.time()}
    import json
    open(os.path.join(META, f"{runid}.json"), "w").write(json.dumps(meta))
    print(f"RUNID={runid} CARD={card} CNAME={cname}", flush=True)


def _meta(runid):
    import json
    return json.load(open(os.path.join(META, f"{runid}.json")))


def cmd_poll(runid):
    m = _meta(runid)
    r = ssh(f"docker ps -a --filter name={m['cname']} --format '{{{{.Status}}}}' && "
            f"docker logs --tail 6 {m['cname']} 2>&1 | tail -6")
    txt = r.stdout.decode(errors="ignore")
    print(txt.strip(), flush=True)
    if "Exited" in txt:
        print("STATE=EXITED", flush=True)
    else:
        print("STATE=RUNNING", flush=True)


def cmd_collect(runid, phase):
    m = _meta(runid)
    local_out = os.path.join(HERE, "sdaa_out", phase)
    os.makedirs(local_out, exist_ok=True)
    for fn in ("results.json", "timings.csv", "driver.log"):
        r = ssh(f"cat {m['out']}/{fn} 2>/dev/null")
        if r.returncode == 0 and r.stdout:
            open(os.path.join(local_out, fn), "wb").write(r.stdout)
            print(f"collected {fn} ({len(r.stdout)} bytes)", flush=True)
    r = ssh(f"docker logs {m['cname']} 2>&1 | tail -60")
    open(os.path.join(local_out, "docker.log"), "w").write(r.stdout.decode(errors="ignore"))
    ssh(f"docker rm -f {m['cname']} >/dev/null 2>&1; rm -rf {m['wt']} {m['out']} 2>/dev/null; "
        f"rmdir /tmp/sdaa_locks/card{m['card']} 2>/dev/null; true", timeout=120)
    print(f"cleanup done (card{m['card']} unlocked)", flush=True)


if __name__ == "__main__":
    sub = sys.argv[1]
    if sub == "launch":
        card = int(sys.argv[3]) if len(sys.argv) > 3 else -1
        cmd_launch(sys.argv[2], card)
    elif sub == "poll":
        cmd_poll(sys.argv[2])
    elif sub == "collect":
        cmd_collect(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit("usage: launch|poll|collect")
