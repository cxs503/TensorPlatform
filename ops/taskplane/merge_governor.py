#!/usr/bin/env python3
"""merge_governor v1.0 — serial merge queue + main ratchet + optional dirty patrol.

Owner authorization 2026-11-04 ("ABC都上吧"), recorded in
memory/merge-pipeline-governance-20261104.md:
  * Machine-merge authority is granted ONLY for PRs on agent/m<id> branches
    whose mid exists in tp_pusher_state.json (pusher's own records), passing
    all gates below. Manual/arbitration PRs (hold list, non-agent branches)
    stay owner-merged. ONE merge per repo per cycle.

v1.0 (after DG campaign-2 review):
  * per-repo "order": domain-specific merge order (same-file chains MUST be
    arbitrated in order; oldest-first is wrong for sibling chains).
  * per-repo "patrol": "overlay" (opt-in) | "off" (default). Mechanical
    overlay re-apply has a SILENT-LOSS mode on same-file siblings: the
    re-applied branch version overwrites the just-merged sibling's file,
    CI goes GREEN (fewer tests) and content is lost. Same-file chains go
    through agent arbitration rounds; overlay patrol is only safe for
    repos/PRs with independent filesets. TODO: pr3way-based patrol.

Cycle per active repo:
  1. RATCHET: latest completed workflow runs on main must ALL be 'success'
     (run-level conclusion, so advisory jobs like FVM lint don't block).
     Red main => freeze merges for that repo this cycle.
  2. QUEUE: open PRs on agent/m* (mid in pusher state, not on hold list),
     sorted by (order index, number); first with mergeable=True AND all
     check-run conclusions 'success' (minus repo ignore list) => MERGE,
     then stop for this repo this cycle.
  3. PATROL (opt-in per repo, "overlay"): dirty agent/m* PRs get a
     mechanical re-apply via pr_rebuild --plan + --apply. CI is the safety
     net only for INDEPENDENT filesets (see silent-loss note above).

Modes: dryrun (default) logs intended actions only; active executes.
Audit: /srv/tensor/agent/merge_governor.log + state json. Lockfile prevents
concurrent runs. Config is re-read every cycle (no restart needed for
config-only changes; code changes require daemon restart).

v1.3 (owner "patrol明确授权" 2026-11-04):
  * per-repo "patrol": "heal" — a dirty PR gets ONE platform healing
    mission (marker 【治愈·repo#num】; agent does the three-way
    resolution, pushes back to the same agent/m<id> branch). This
    supersedes the overlay TODO above: NO mechanical re-apply, the
    silent-loss mode stays closed. Missing eco_admin.env creds or a
    dispatch failure degrade to dirty_wait — the queue itself never
    depends on the platform API.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = "/srv/tensor/agent"
CFG_PATH = BASE + "/merge_governor.json"
STATE_PATH = BASE + "/merge_governor_state.json"
LOG_PATH = BASE + "/merge_governor.log"
LOCK_PATH = "/tmp/merge_governor.lock"
TOOLS = BASE + "/tools"

RE_PUSH = re.compile(r"^agent/m(\d+)$")


def log(msg):
    line = "%s %s" % (datetime.now(timezone.utc).strftime("%m-%dT%H:%M:%SZ"), msg)
    print(line, flush=True)
    with open(LOG_PATH, "a") as f:
        f.write(line + "\n")


def tok():
    with open("/root/.git-credentials") as f:
        m = re.search(r"//[^:@\s]+:([^@\s]+)@github\.com", f.read())
    return m.group(1)


TOK = tok()


def api(url, method="GET", body=None):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + TOK,
        "Accept": "application/vnd.github+json",
        "User-Agent": "merge-governor"}, method=method)
    data = json.dumps(body).encode() if body is not None else None
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data) as r:
            raw = r.read()
            return r.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def record(state, **kw):
    kw["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state.setdefault("events", []).append(kw)
    state["events"] = state["events"][-2000:]
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


def main_green(repo, expected_sha=None):
    """Require complete, successful push-run evidence for the current main SHA."""
    root = "https://api.github.com/repos/cxs503/%s" % repo

    def main_sha():
        st, data = api(root + "/branches/main")
        commit = data.get("commit") if st == 200 and isinstance(data, dict) else None
        sha = commit.get("sha") if isinstance(commit, dict) else None
        return sha if isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha) else None

    sha = main_sha()
    if sha is None:
        return False, "main head unavailable"
    if expected_sha is not None and sha != expected_sha:
        return False, "main head differs from PR base"
    st, data = api(root + "/actions/runs?branch=main&event=push&head_sha=" + sha + "&per_page=100")
    if st != 200 or not isinstance(data, dict):
        return False, "main runs unavailable"
    runs = data.get("workflow_runs")
    if not isinstance(runs, list) or not runs:
        return False, "no current-main push runs"
    if type(data.get("total_count")) is not int or data["total_count"] != len(runs):
        return False, "incomplete main runs"
    for run in runs:
        if (not isinstance(run, dict) or run.get("head_sha") != sha
                or run.get("head_branch") != "main" or run.get("event") != "push"):
            return False, "main run identity mismatch"
        if run.get("status") != "completed" or run.get("conclusion") != "success":
            return False, "%s:%s/%s@%s" % (run.get("name"), run.get("status"),
                                           run.get("conclusion"), sha[:8])
    if main_sha() != sha:
        return False, "main head changed during verification"
    return True, "all observed main push runs green@" + sha


def pr_checks_green(repo, sha, ignore):
    st, cr = api("https://api.github.com/repos/cxs503/%s/commits/%s/check-runs"
                 "?per_page=100" % (repo, sha))
    if st != 200 or not isinstance(cr, dict):
        return False, "check runs unavailable"
    checks = cr.get("check_runs")
    if not isinstance(checks, list) or not checks:
        return False, "no check runs yet"
    # Do not accept a partial page or an unverified response as green.
    if type(cr.get("total_count")) is not int or cr["total_count"] != len(checks):
        return False, "incomplete check runs"
    bad, pend = [], []
    evaluated = 0
    for c in checks:
        if not isinstance(c, dict) or c.get("head_sha") != sha:
            return False, "check run head mismatch"
        name = c.get("name")
        if not isinstance(name, str) or not name:
            return False, "invalid check name"
        # Legacy ignore patterns cannot exempt any failed or unfinished check.
        if not any(p in name for p in ignore):
            evaluated += 1
        if c.get("status") != "completed":
            pend.append(name)
        elif c.get("conclusion") != "success":
            bad.append("%s=%s" % (name, c.get("conclusion")))
    if not evaluated:
        return False, "all check runs ignored"
    if bad:
        return False, "failing: " + ",".join(bad)
    if pend:
        return False, "pending: " + ",".join(pend)
    return True, "green"


ART_RE = re.compile(r"(outputs|figures|artifacts|__pycache__)/|\.png$|\.npz$|\.pt$|\.vti$|\.pdf$|\.pyc$")


def pr_artifact_bytes(repo, num, cap_kb, sha):
    """Measure artifact bytes at the checked PR head; -1 means unknown/HOLD."""
    root = "https://api.github.com/repos/cxs503/%s" % repo
    pull = root + "/pulls/%d" % num

    def changed_count():
        st, d = api(pull)
        if st != 200 or not isinstance(d, dict):
            return None
        head = d.get("head")
        count = d.get("changed_files")
        if (not isinstance(head, dict) or head.get("sha") != sha
                or type(count) is not int or not 0 <= count <= 3000):
            return None
        return count

    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        return -1, []
    count = changed_count()
    if count is None:
        return -1, []
    total, names, seen = 0, [], set()
    for page in range(1, (count + 99) // 100 + 1):
        st, files = api(pull + "/files?per_page=100&page=%d" % page)
        expected = min(100, count - (page - 1) * 100)
        if st != 200 or not isinstance(files, list) or len(files) != expected:
            return -1, names[:5]
        for f in files:
            if not isinstance(f, dict):
                return -1, names[:5]
            path, status = f.get("filename"), f.get("status")
            if (not isinstance(path, str) or not path or path in seen
                    or status not in ("added", "modified", "removed", "renamed", "copied", "changed", "unchanged")):
                return -1, names[:5]
            seen.add(path)
            if not ART_RE.search(path) or status == "removed":
                continue
            blob = f.get("sha")
            st2, cd = api(root + "/contents/" + urllib.parse.quote(path) + "?ref=" + sha)
            if (not isinstance(blob, str) or not re.fullmatch(r"[0-9a-f]{40}", blob)
                    or st2 != 200 or not isinstance(cd, dict) or cd.get("sha") != blob
                    or cd.get("type") != "file" or type(cd.get("size")) is not int or cd["size"] < 0):
                return -1, names[:5]
            total += max(cd["size"], 1)
            names.append(path.split("/")[-1][:30])
            if total > cap_kb * 1024:
                return total, names[:5]
    if len(seen) != count or changed_count() != count:
        return -1, names[:5]
    return total, names[:5]


def load_pusher_mids():
    try:
        with open(BASE + "/tp_pusher_state.json") as f:
            st = json.load(f)
    except Exception as e:
        return {}, "state read err %s" % e
    mids = {}
    for k, v in st.items():
        if isinstance(v, dict) and ("pr" in v or "push" in str(v.get("status", ""))):
            mids[k] = v.get("pr")
    return mids, ""


# ---------------------------------------------------------------------------
# v1.3 heal patrol: dirty PR -> ONE platform healing mission
# ---------------------------------------------------------------------------

PAPI = "http://127.0.0.1:8010/api/v1"
HEAL_ENV = BASE + "/eco_admin.env"


def _papi_token():
    """Platform token for mission dispatch (creds in eco_admin.env, 600).

    Returns None on any failure — heal patrol degrades to dirty_wait and
    the merge queue keeps working (it never depends on this API)."""
    try:
        env = {}
        for line in open(HEAL_ENV):
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.strip().split("=", 1)
                env[k] = v
        body = json.dumps({"username": env["ECO_ADMIN_USER"],
                           "password": env["ECO_ADMIN_PASS"]}).encode()
        r = urllib.request.Request(PAPI + "/auth/login", data=body, method="POST")
        r.add_header("Content-Type", "application/json")
        return json.load(urllib.request.urlopen(r, timeout=30))["access_token"]
    except Exception as e:
        log("heal: platform auth unavailable (%r)" % e)
        return None


def dispatch_heal(repo, num, mid):
    """Open ONE healing mission for a dirty PR.

    Dedup: if an active mission already carries the marker for this PR,
    return None (heal already in flight). Returns mission id or None."""
    tokp = _papi_token()
    if not tokp:
        return None
    marker = "【治愈·%s#%d】" % (repo, num)
    try:
        r = urllib.request.Request(
            PAPI + "/tensor/missions?limit=200&offset=0",
            headers={"Authorization": "Bearer " + tokp})
        ms = json.load(urllib.request.urlopen(r, timeout=30))
        for m in (ms.get("items") or []):
            if (m.get("status") in ("queued", "running")
                    and marker in (m.get("goal") or "")):
                return None
        goal = marker + (
            "PR #%d（分支 agent/m%s）对 main 变脏（mergeable=false）。步骤：\n"
            "1) 建工作树，拉本仓 main 与 agent/m%s 分支；\n"
            "2) 三方合并 agent/m%s → main，逐文件解冲：语义并集保双方内容，"
            "任何一侧的新增/删除不得静默丢失（机械 overlay 有静默丢内容前科，禁止）；\n"
            "3) 本地跑核心测试，不得低于 main 基线；\n"
            "4) 推回同分支 agent/m%s（记录旧/新 SHA）；\n"
            "5) 报告论文级入库：冲突文件清单+逐文件解法+测试证据。\n"
            "merge_governor 下一周期自动复验合并。"
        ) % (num, mid, mid, mid, mid)
        r = urllib.request.Request(
            PAPI + "/tensor/missions", method="POST",
            data=json.dumps({"goal": goal, "repo": repo, "origin": "owner",
                             "runner": "native", "priority": 1}).encode(),
            headers={"Authorization": "Bearer " + tokp,
                     "Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(r, timeout=30))
        return d.get("id")
    except Exception as e:
        log("heal: dispatch failed %r" % e)
        return None


def cycle(cfg):
    state = {}
    if os.path.exists(STATE_PATH):
        try:
            state = json.load(open(STATE_PATH))
        except Exception:
            state = {}
    pusher_mids, err = load_pusher_mids()
    if err:
        log("ABORT " + err)
        return
    for repo, rcfg in cfg["repos"].items():
        if not rcfg.get("active"):
            continue
        try:
            one_repo(cfg, state, repo, pusher_mids)
        except Exception as e:
            log("%s ERROR %r" % (repo, e))


def one_repo(cfg, state, repo, pusher_mids):
    mode = cfg["mode"]
    rcfg = cfg["repos"][repo]
    ignore = cfg.get("ignore_checks", {}).get(repo, [])
    hold = set(cfg.get("hold_mids", []))
    patrol = rcfg.get("patrol", "off")
    order_map = {n: i for i, n in enumerate(rcfg.get("order", []))}

    green, why = main_green(repo)
    log("%s ratchet: green=%s (%s)" % (repo, green, why))
    # v1.2 healing PRs: coordinator-listed fix PRs are exempt from the
    # ratchet (they ARE the fix for a red main; DG#42 precedent) and jump
    # the order queue. Still gated on: pusher record + mergeable + checks
    # green + artifact cap. healing_only: merge nothing else until the
    # chain order is arbitrated (unordered same-file merging loses content).
    healing = set(rcfg.get("healing_prs", []))

    st, prs = api("https://api.github.com/repos/cxs503/%s/pulls?state=open&per_page=100" % repo)
    if st != 200:
        log("%s pulls api %s" % (repo, st))
        return
    cands = []
    for p in prs:
        m = RE_PUSH.match(p["head"]["ref"])
        if not m:
            continue
        mid = m.group(1)
        # A mission ID alone is not authorization: the pusher records the
        # canonical PR URL, and may also record errors or no-PR outcomes.
        expected = "https://github.com/cxs503/%s/pull/%d" % (repo, p["number"])
        if pusher_mids.get(mid) not in ("PR " + expected, "PR 已开 " + expected):
            continue
        head_repo = p["head"].get("repo")
        if not isinstance(head_repo, dict) or head_repo.get("full_name") != "cxs503/" + repo:
            continue  # a same-named branch in a fork is not a pusher branch
        if int(mid) in hold:
            continue
        cands.append((p["number"], int(mid), p))
    healing_cands = [t for t in cands if t[0] in healing]
    if healing_cands:
        log("%s healing candidates: %s" % (repo, [t[0] for t in healing_cands]))
    if rcfg.get("healing_only"):
        cands = healing_cands
    else:
        cands.sort(key=lambda t: (order_map.get(t[0], 900), t[0]))
        if healing_cands:
            cands = healing_cands + [t for t in cands if t[0] not in healing]
        if not green:
            record(state, repo=repo, action="ratchet_freeze", why=why)
            if not healing_cands:
                return
            cands = healing_cands  # frozen main: only the healing PR may merge

    def eligible(d, p):
        # A draft or retargeted PR is not authorized for main's merge queue.
        if not isinstance(d, dict) or d.get("state") != "open" or d.get("draft") is not False:
            return False
        head, base = d.get("head"), d.get("base")
        if not isinstance(head, dict) or not isinstance(base, dict):
            return False
        hr, br = head.get("repo"), base.get("repo")
        return (isinstance(hr, dict) and isinstance(br, dict)
                and hr.get("full_name") == br.get("full_name") == "cxs503/" + repo
                and head.get("ref") == p["head"]["ref"]
                and head.get("sha") == p["head"].get("sha")
                and base.get("ref") == "main"
                and isinstance(base.get("sha"), str)
                and re.fullmatch(r"[0-9a-f]{40}", base["sha"]) is not None)

    strict = bool(order_map)  # ordered repo: first non-ready PR blocks the
    merged_one = False        # whole chain (same-file sibling ordering is
    for num, mid, p in cands:  # domain-arbitrated, skipping ahead inverts it)
        if merged_one:
            break
        # recompute mergeable
        d = {}
        for _ in range(4):
            st, d = api("https://api.github.com/repos/cxs503/%s/pulls/%d" % (repo, num))
            if st == 200 and isinstance(d, dict) and d.get("mergeable") is not None:
                break
            time.sleep(2)
        mk = d.get("mergeable") if st == 200 and isinstance(d, dict) else None
        if mk is not None and not eligible(d, p):
            record(state, repo=repo, pr=num, mid=mid, action="pr_identity_hold")
            if strict:
                break
            continue
        if mk is False:
            # dirty: overlay re-apply is OPT-IN (silent-loss risk on
            # same-file sibling chains — those go through agent rounds)
            if mode == "active" and patrol == "overlay":
                log("%s #%d m%d dirty -> re-apply" % (repo, num, mid))
                r1 = subprocess.run([sys.executable, TOOLS + "/pr_rebuild.py",
                                     repo, str(num), str(mid), "--plan"],
                                    capture_output=True, text=True, timeout=900)
                r2 = subprocess.run([sys.executable, TOOLS + "/pr_rebuild.py",
                                     repo, str(num), str(mid), "--apply"],
                                    capture_output=True, text=True, timeout=900)
                ok = r1.returncode == 0 and r2.returncode == 0
                log("%s #%d m%d re-apply rc=%s%s" % (
                    repo, num, mid, ok, "" if ok else " NEEDS_HUMAN"))
                record(state, repo=repo, pr=num, mid=mid,
                       action="reapply" if ok else "needs_human",
                       tail=(r2.stderr or r2.stdout)[-300:])
            elif mode == "active" and patrol == "heal":
                # v1.3: dirty -> platform healing mission (three-way by an
                # agent, no mechanical overlay). Dedup inside dispatch_heal.
                h = dispatch_heal(repo, num, mid)
                if h:
                    log("%s #%d m%d dirty -> heal mission m%s"
                        % (repo, num, mid, h))
                    record(state, repo=repo, pr=num, mid=mid,
                           action="heal_dispatched", heal_mid=h)
                else:
                    log("%s #%d m%d dirty (heal: mission open or dispatch failed)"
                        % (repo, num, mid))
                    record(state, repo=repo, pr=num, mid=mid, action="dirty_wait")
            else:
                log("%s #%d m%d dirty (patrol=%s: agent arbitration round)"
                    % (repo, num, mid, patrol))
                record(state, repo=repo, pr=num, mid=mid, action="dirty_wait")
            if strict:
                break
            continue
        # HOLD unless GitHub confirms clean mergeability; mergeable=True alone
        # does not imply that policy checks are satisfied.
        sha = d.get("head", {}).get("sha") if isinstance(d, dict) and isinstance(d.get("head"), dict) else None
        if (mk is not True or d.get("mergeable_state") != "clean"
                or not isinstance(sha, str)
                or not re.fullmatch(r"[0-9a-f]{40}", sha)
                or sha != p["head"].get("sha")):
            record(state, repo=repo, pr=num, mid=mid, action="head_or_mergeability_hold")
            if strict:
                break
            continue
        ok, why = pr_checks_green(repo, sha, ignore)
        if not ok:
            log("%s #%d m%d checks: %s%s" % (repo, num, mid, why,
                " [strict: holding chain]" if strict else ""))
            if strict:
                break
            continue
        # v1.1 artifact gate (owner discipline: raw outputs stay out of git)
        cap_kb = cfg.get("max_artifact_kb", 200)
        abytes, anames = pr_artifact_bytes(repo, num, cap_kb, sha)
        if abytes < 0:
            log("%s #%d m%d artifact evidence unavailable" % (repo, num, mid))
            record(state, repo=repo, pr=num, mid=mid, action="artifact_evidence_hold",
                   head_sha=sha, files=anames)
            if strict:
                break
            continue
        if abytes > cap_kb * 1024:
            log("%s #%d m%d artifact_hold %dKB>%dKB %s" % (
                repo, num, mid, abytes // 1024, cap_kb, ",".join(anames)))
            record(state, repo=repo, pr=num, mid=mid, action="artifact_hold",
                   kbytes=abytes // 1024, files=anames)
            if strict:
                break
            continue
        # The cycle-start ratchet may refer to a different main commit.
        # Revalidate the exact PR base before ordinary merge decisions; keep
        # the existing explicitly configured healing-PR exception.
        if num not in healing:
            ok, why = main_green(repo, expected_sha=d["base"]["sha"])
            if not ok:
                record(state, repo=repo, pr=num, mid=mid, action="main_evidence_hold",
                       base_sha=d["base"]["sha"], head_sha=sha, why=why)
                if strict:
                    break
                continue
        # Re-read mutable PR metadata after the evidence checks. The merge API
        # binds the head SHA, but not the target branch or draft state.
        st, latest = api("https://api.github.com/repos/cxs503/%s/pulls/%d" % (repo, num))
        if (st != 200 or not eligible(latest, p) or latest.get("mergeable") is not True
                or latest.get("mergeable_state") != "clean"
                or latest["base"]["sha"] != d["base"]["sha"]):
            record(state, repo=repo, pr=num, mid=mid, action="pr_identity_hold")
            if strict:
                break
            continue
        # ready: merge (B) — one per repo per cycle
        if mode == "active":
            st, res = api("https://api.github.com/repos/cxs503/%s/pulls/%d/merge"
                          % (repo, num), "PUT",
                          {"merge_method": cfg["merge_method"], "sha": sha,
                           "commit_title": "Merge #%d (m%s) via merge-governor" % (num, mid)})
            log("%s #%d m%d MERGE api=%s %s" % (repo, num, mid, st, res.get("message", "")))
            merged = st == 200 and res.get("merged") is True
            record(state, repo=repo, pr=num, mid=mid, head_sha=sha,
                   action="merged" if merged else "merge_failed",
                   http=st, msg=res.get("message", "")[:200])
            if merged:
                merged_one = True
            elif strict:
                break
        else:
            log("%s #%d m%d READY (dryrun: would merge)" % (repo, num, mid))
            record(state, repo=repo, pr=num, mid=mid, action="would_merge", head_sha=sha)
            merged_one = True  # dry-run: still one decision per cycle


def acquire_lock():
    if os.path.exists(LOCK_PATH):
        try:
            pid = int(open(LOCK_PATH).read().strip())
            os.kill(pid, 0)
            return False  # alive
        except (ValueError, ProcessLookupError, PermissionError):
            pass
    with open(LOCK_PATH, "w") as f:
        f.write(str(os.getpid()))
    return True


def release_lock():
    try:
        os.remove(LOCK_PATH)
    except OSError:
        pass


if __name__ == "__main__":
    once = "--once" in sys.argv
    if not acquire_lock():
        print("another governor holds the lock")
        sys.exit(0)
    if not os.path.exists(CFG_PATH):
        with open(CFG_PATH, "w") as f:
            json.dump({"mode": "dryrun", "poll_seconds": 300,
                       "merge_method": "merge", "repos": {}}, f, indent=1)
        print("wrote default config", CFG_PATH)
    while True:
        cfg = json.load(open(CFG_PATH))
        try:
            cycle(cfg)
        except Exception as e:
            log("CYCLE ERROR %r" % e)
        if once:
            break
        time.sleep(cfg.get("poll_seconds", 300))
    release_lock()
