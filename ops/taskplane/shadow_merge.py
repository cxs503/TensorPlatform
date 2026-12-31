#!/usr/bin/env python3
# 影子合并试运行 (owner 2026-10-31 批准; L3 无人合并晋级证据生产线)
# 只读 GitHub: 对 open agent PR 计算门禁裁决(CI绿+实质增量+可合并+非纯记录),
# 记本地台账 shadow_merge.json; PR 离开 open 后回填实际结局, 统计一致率。
# 绝不写 GitHub (无评论/无合并/无状态变更)。
import json, re, time, urllib.request, urllib.error, pathlib
STATE = pathlib.Path("/srv/tensor/agent/shadow_merge.json")
LOG = "/var/log/tp-shadow-merge.log"
POLL = 1800
REPOS = ["TensorLBM", "TensorPlatform", "TensorPhysics", "TensorBEM", "TensorSPH",
         "TensorDG", "TensorCAD", "TensorFVM", "TensorFEM", "TensorDEM"]
RECORD_DIR = re.compile(r"^(benchmarks/|agent_work/|runs/|artifacts/|docs/benchmarks/|results/|reports/|\.benchmarks/)")
RECORD_FILE = re.compile(r"(result\.json|evidence.*\.json|diagnosis.*\.(json|md)|DIAGNOSIS.*\.md|_diagnostic\.json)$|\.png$|\.csv$")
CODE_EXT = (".py", ".ts", ".js", ".vue", ".c", ".h", ".cpp", ".hpp", ".rs", ".go", ".java", ".sh", ".triton")

def log(m): open(LOG, "a").write(time.strftime("[%F %T] ") + m + "\n")

def tok():
    for line in open("/root/.git-credentials"):
        m = re.search(r"//[^:]+:([^@]+)@", line)
        if m: return m.group(1)
    return None
TOK = tok()

def gh(method, path, body=None, tries=3):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request("https://api.github.com" + path, data=data, method=method,
        headers={"Authorization": "token " + TOK, "Accept": "application/vnd.github+json"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError:
            raise
        except Exception:
            time.sleep(3 + i * 3)
    return None, {}

def _classify_ci_observation(status, data, sha):
    """Observed PR runs only; never a required-policy or merge decision."""
    if status != 200 or not isinstance(data, dict):
        return False, "ci:unavailable"
    runs = data.get("workflow_runs")
    if not isinstance(runs, list) or not runs:
        return False, "ci:none"
    if type(data.get("total_count")) is not int or data["total_count"] != len(runs):
        return False, "ci:incomplete"
    for run in runs:
        if (not isinstance(run, dict) or run.get("head_sha") != sha
                or run.get("event") != "pull_request"):
            return False, "ci:identity_mismatch"
        if run.get("status") != "completed":
            return False, "ci:pending"
        if run.get("conclusion") != "success":
            return False, "ci:" + str(run.get("conclusion"))
    return True, "ci:observed_success"


def ci_gate(full, sha):
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        return False, "ci:invalid_sha"
    s, d = gh("GET", f"/repos/{full}/actions/runs?head_sha={sha}&event=pull_request&per_page=100")
    return _classify_ci_observation(s, d, sha)


def _terminal_outcome(status, detail, sha):
    """Do not turn an incomplete open-list response into a closed PR."""
    if status != 200 or not isinstance(detail, dict) or detail.get("state") != "closed":
        return None
    head = detail.get("head")
    if not isinstance(head, dict) or head.get("sha") != sha:
        return None
    if "merged_at" not in detail:
        return None
    return "merged" if detail["merged_at"] else "closed"


def substance(full, head_ref):
    s, d = gh("GET", f"/repos/{full}/compare/main...{head_ref}")
    files = d.get("files", [])
    code_main = 0; doc_add = 0; all_record = bool(files)
    for f in files:
        path = f.get("filename", "")
        if RECORD_DIR.match(path) or RECORD_FILE.search(path):
            continue
        all_record = False
        add, dele = f.get("additions", 0), f.get("deletions", 0)
        if path.endswith(CODE_EXT) and add + dele >= 5: code_main += 1
        elif path.endswith(".md"): doc_add += add
    if all_record: return False, "纯记录类"
    if code_main >= 1: return True, f"code_files={code_main}"
    if doc_add >= 120: return True, f"doc+{doc_add}"
    return False, "无实质增量"

def judge(full, p):
    reasons = []
    if p.get("draft") is not False: return "跳过", ["draft_or_unknown"]
    if p.get("mergeable") is not True: reasons.append("mergeability:unconfirmed")
    sha = p["head"]["sha"]
    ok, why = ci_gate(full, sha)
    if not ok: reasons.append(why)
    ok2, why2 = substance(full, p["head"]["ref"])
    if ok2 is False: reasons.append(why2)
    return ("可合" if not reasons else "不可合"), (reasons or ["observed_shadow_checks_only:not_merge_authorization"])

def main():
    log("shadow merge 线启动 (只读)")
    st = {"entries": {}, "stats": {}} if not STATE.exists() else json.loads(STATE.read_text())
    while True:
        cur_open = set()
        ts = time.strftime("%F %T")
        for repo in REPOS:
            full = f"cxs503/{repo}"
            try:
                s, prs = gh("GET", f"/repos/{full}/pulls?state=open&per_page=100")
            except Exception as e:
                log(f"{repo} list ERR {e}"); continue
            for p in prs:
                ref = p.get("head", {}).get("ref", "")
                if not ref.startswith("agent/"): continue
                key = f"{repo}#{p['number']}"
                cur_open.add(key)
                sha = p["head"]["sha"]
                e = st["entries"].get(key)
                # Runs and draft/mergeability may change without a new head.
                try:
                    detail_status, detail = gh("GET", f"/repos/{full}/pulls/{p['number']}")
                    if (detail_status != 200 or not isinstance(detail, dict)
                            or detail.get("state") != "open"
                            or (detail.get("head") or {}).get("sha") != sha):
                        v, why = "不可合", ["pr:identity_unconfirmed"]
                    else:
                        v, why = judge(full, detail)
                except Exception as ex:
                    log(f"{key} judge ERR {ex}")
                    v, why = "不可合", ["pr:observation_unavailable"]
                st["entries"][key] = {"repo": repo, "pr": p["number"], "last_sha": sha,
                    "verdict": v, "reasons": why,
                    "evidence_scope": "shadow_observation_v2_not_authorization",
                    "first_seen": (e or {}).get("first_seen", ts), "last_seen": ts,
                    "outcome": (e or {}).get("outcome")}
                time.sleep(0.4)
            time.sleep(0.4)
        for key, e in list(st["entries"].items()):
            if e.get("outcome") or key in cur_open: continue
            try:
                s, d = gh("GET", f"/repos/cxs503/{e['repo']}/pulls/{e['pr']}")
                outcome = _terminal_outcome(s, d, e.get("last_sha"))
                if outcome is not None:
                    e["outcome"] = outcome
                    e["outcome_ts"] = ts
            except Exception as ex:
                log(f"{key} outcome ERR {ex}")
            time.sleep(0.4)
        judged = [e for e in st["entries"].values() if e.get("outcome")]
        agree = sum(1 for e in judged if (e["verdict"] == "可合") == (e["outcome"] == "merged"))
        st["stats"] = {"ts": ts, "n_outcome": len(judged), "agree": agree,
                       "rate": round(100.0 * agree / max(len(judged), 1), 1),
                       "open_judged": sum(1 for k, e in st["entries"].items() if k in cur_open)}
        STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
        log(f"round done: open_judged={st['stats']['open_judged']} outcomes={len(judged)} agree={st['stats']['rate']}%")
        time.sleep(POLL)

main()
