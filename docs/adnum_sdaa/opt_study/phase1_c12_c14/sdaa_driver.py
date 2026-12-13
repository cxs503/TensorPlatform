#!/usr/bin/env python3
"""Local driver: launch remote hostcmd.sh jobs on the 99 host in the
background (nohup) and poll for completion. Each ssh call is short so it
stays under the local 120s run_shell limit.

usage:
  sdaa_driver.py launch <tag> <dev> <src> <script> <subcmd> [args...]
  sdaa_driver.py poll <tag> [--wait]
  sdaa_driver.py tail <tag> [n]
"""
import subprocess
import sys
import time

HOST = "test002@10.71.12.99"
CRED = "/root/.lws702_cred"
W = "/tmp/adnum_sdaa_m31971"


def ssh(args, timeout=60):
    cmd = ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
           "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
           HOST, args]
    return subprocess.run(cmd, capture_output=True, timeout=timeout + 10)


def launch(tag, dev, src, script, subcmd, args):
    inner = (f"cd {W} && bash hostcmd.sh {tag} {dev} {src} {script} {subcmd} "
             f"{' '.join(args)} > run_{tag}.log 2>&1; "
             f"echo LAUNCH_DONE_RC=$? >> run_{tag}.log")
    r = ssh(f"nohup bash -c '{inner}' > /dev/null 2>&1 & echo launched_{tag}")
    print(r.stdout.decode().strip())
    if r.returncode != 0:
        print("LAUNCH FAILED:", r.stderr.decode()[-300:])
        sys.exit(1)


def poll(tag, wait=False):
    while True:
        r = ssh(f"tail -3 {W}/run_{tag}.log 2>/dev/null; "
                f"grep -c LAUNCH_DONE_RC {W}/run_{tag}.log 2>/dev/null")
        out = r.stdout.decode(errors="ignore")
        done = out.strip().splitlines()[-1].strip() == "1"
        print(f"[poll {tag}] {out.strip()[:200]}")
        if done:
            return 0
        if not wait:
            return 1
        time.sleep(20)


def tail(tag, n=15):
    r = ssh(f"tail -{n} {W}/run_{tag}.log 2>/dev/null")
    print(r.stdout.decode(errors="ignore"))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "launch":
        launch(a[1], a[2], a[3], a[4], a[5], a[6:])
    elif a[0] == "poll":
        wait = "--wait" in a
        sys.exit(poll(a[1], wait))
    elif a[0] == "tail":
        n = int(a[2]) if len(a) > 2 else 15
        tail(a[1], n)
