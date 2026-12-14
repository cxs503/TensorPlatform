#!/usr/bin/env python3
"""在目标 GPU 主机的 lane 根目录下运行：按 manifests/<Repo>-<sha12>.{sha,tree,lstree.gz} 拉同一提交的 GitHub tarball，
解包到 src/<Repo>-<sha12>/，并用 镜像节点的 ls-tree 清单逐文件比对 git blob 哈希与 mode
（双向：缺文件 / 多文件 / 哈希或 mode 不符 任一非零即 FAIL）。只写 lane 根目录；不打印凭据。"""
import glob
import gzip
import hashlib
import os
import stat
import subprocess
import sys
import tarfile
import time
import urllib.request

ROOT = os.environ.get("ADNUM_ROOT", os.getcwd())
MAN = f"{ROOT}/manifests"
SRC = f"{ROOT}/src"
ARC = f"{ROOT}/archives"


def load_manifest(base):
    entries = {}
    with gzip.open(base + ".lstree.gz", "rb") as f:
        for rec in f.read().split(b"\0"):
            if not rec:
                continue
            meta, path = rec.split(b"\t", 1)
            mode, typ, sha = meta.decode().split()
            if typ == "blob":
                entries[path.decode()] = (mode, sha)
    return entries


def file_blob_sha(path):
    if os.path.islink(path):
        data = os.readlink(path).encode()
        return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    size = os.path.getsize(path)
    h = hashlib.sha1(b"blob %d\0" % size)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_mode(path):
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        return "120000"
    return "100755" if st.st_mode & 0o111 else "100644"


def verify(repo_dir, entries):
    miss, extra, bad = [], [], []
    for path, (mode, sha) in entries.items():
        p = os.path.join(repo_dir, path)
        if not os.path.lexists(p):
            miss.append(path)
        elif git_mode(p) != mode or file_blob_sha(p) != sha:
            bad.append(path)
    have = set(entries)
    for dp, dn, fn in os.walk(repo_dir):
        for name in fn:
            rel = os.path.relpath(os.path.join(dp, name), repo_dir)
            if rel not in have and not os.path.basename(name).startswith(".adnum_"):
                extra.append(rel)
        for d in dn:
            p = os.path.join(dp, d)
            if os.path.islink(p) and os.path.relpath(p, repo_dir) not in have:
                extra.append(os.path.relpath(p, repo_dir))
    return {"manifest_files": len(entries), "missing": len(miss), "extra": len(extra), "mismatch": len(bad),
            "missing_eg": miss[:5], "extra_eg": extra[:5], "mismatch_eg": bad[:5]}


def download(url, dst, attempts=6):
    for i in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=90) as r, open(dst + ".part", "wb") as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            os.replace(dst + ".part", dst)
            return True
        except Exception as e:  # noqa: BLE001
            print(f"   attempt {i + 1} failed: {type(e).__name__}: {str(e)[:140]}", flush=True)
            time.sleep(10 * (i + 1))
    return False


def extract(tgz, dst):
    os.makedirs(dst)
    with tarfile.open(tgz, "r:gz") as tf:
        for m in tf:
            parts = m.name.split("/", 1)
            if len(parts) < 2 or not parts[1]:
                continue
            rel = parts[1]
            if rel.startswith("/") or ".." in rel.split("/"):
                raise SystemExit(f"unsafe path in tarball: {m.name}")
            m.name = rel
            tf.extract(m, dst, filter="tar")


def main():
    os.makedirs(SRC, exist_ok=True)
    os.makedirs(ARC, exist_ok=True)
    bases = sorted(glob.glob(f"{MAN}/*.sha"))
    if len(sys.argv) > 1:
        bases = [b for b in bases if any(a in b for a in sys.argv[1:])]
    fails = 0
    for base in bases:
        name = os.path.basename(base)[:-4]
        repo, short = name.rsplit("-", 1)
        with open(base) as f:
            full = f.read().strip()
        with open(base[:-4] + ".tree") as f:
            root_tree = f.read().strip()
        dst = f"{SRC}/{name}"
        mark = f"{dst}/.adnum_source_sha"
        t0 = time.time()
        if not (os.path.exists(mark) and open(mark).read().strip() == full):
            tgz = f"{ARC}/{name}.tar.gz"
            url = f"https://codeload.github.com/cxs503/{repo}/tar.gz/{full}"
            if not download(url, tgz):
                print(f"{name}: DOWNLOAD FAILED", flush=True)
                fails += 1
                continue
            arc_sha = subprocess.run(["sha256sum", tgz], capture_output=True, text=True).stdout.split()[0]
            tmp = f"{dst}.tmp"
            subprocess.run(["rm", "-rf", tmp], check=True)
            extract(tgz, tmp)
            subprocess.run(["rm", "-rf", dst], check=True)
            os.rename(tmp, dst)
            for fn, val in ((".adnum_source_sha", full), (".adnum_archive_sha256", arc_sha), (".adnum_origin", url)):
                with open(os.path.join(dst, fn), "w") as f:
                    f.write(val + "\n")
            print(f"{name}: downloaded+extracted in {time.time() - t0:.0f}s", flush=True)
        entries = load_manifest(base[:-4])
        res = verify(dst, entries)
        res.update({"repo": repo, "sha": full, "root_tree": root_tree})
        ok = res["missing"] == 0 and res["extra"] == 0 and res["mismatch"] == 0
        with open(f"{dst}/.adnum_verified", "w") as f:
            f.write(("PASS" if ok else "FAIL") + "\n" + repr(res) + "\n")
        fails += 0 if ok else 1
        print(f"{name}: {'PASS' if ok else 'FAIL'} {res['manifest_files']} files "
              f"(miss {res['missing']} extra {res['extra']} bad {res['mismatch']}) {time.time() - t0:.0f}s", flush=True)
        if not ok:
            print("   ", {k: res[k] for k in ("missing_eg", "extra_eg", "mismatch_eg")}, flush=True)
    print(f"done fails={fails}", flush=True)


if __name__ == "__main__":
    main()
