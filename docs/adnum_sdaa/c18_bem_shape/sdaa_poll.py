#!/usr/bin/env python3
"""C18 SDAA poll: check container status, fetch results when done, clean up."""
import subprocess, sys, os, time, os

CRED = os.environ.get("SDAA_CRED_FILE", "")  # read from approved sdaa_fs_probe channel
HOST = "<host-user>@10.71.12.REDACTED"
WORKDIR = "/root/tp-agent/work/m32034/docs/adnum_sdaa/c18_bem_shape"
CNAME = "sdaa_c18_bench"

def ssh(cmd, stdin=None, timeout=120):
    r = subprocess.run(
        ["timeout", str(timeout), "sshpass", "-f", CRED, "ssh",
         "-o", "StrictHostKeyChecking=no", HOST, cmd],
        input=stdin, capture_output=True, timeout=timeout+10)
    return r

# check status
r = ssh(f"docker ps -a --filter name={CNAME} --format '{{{{.Status}}}}'")
status = r.stdout.decode().strip()
print("status:", status, flush=True)

if "Exited" in status:
    # fetch logs
    r = ssh(f"docker logs {CNAME} 2>&1 | tail -80")
    print("=== CONTAINER LOGS ===", flush=True)
    print(r.stdout.decode(errors="ignore"), flush=True)
    # fetch results
    for fname in ("results.json", "timings.csv"):
        r = ssh(f"cat /tmp/adnum_sdaa_c18b/{fname} 2>/dev/null")
        if r.stdout:
            out_path = f"{WORKDIR}/{fname}"
            with open(out_path, "wb") as fh:
                fh.write(r.stdout)
            print(f"  saved {fname}: {len(r.stdout)} bytes", flush=True)
        else:
            print(f"  {fname}: MISSING", flush=True)
    # clean up
    r = ssh(f"docker rm -f {CNAME} >/dev/null 2>&1; "
            f"find /tmp/adnum_sdaa_c18b -type f -delete 2>/dev/null; "
            f"find /tmp/adnum_sdaa_c18b -type d -empty -delete 2>/dev/null; "
            f"rmdir /tmp/sdaa_locks/card* 2>/dev/null; true")
    print("cleaned", flush=True)
else:
    # still running - show recent logs
    r = ssh(f"docker logs {CNAME} 2>&1 | tail -15")
    print("=== RECENT LOGS ===", flush=True)
    print(r.stdout.decode(errors="ignore"), flush=True)
    print("still running", flush=True)
