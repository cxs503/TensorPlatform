"""Read-only forensic evidence for failures observed before a GitHub merge.

Consume REST pull and workflow-run objects, not a current CI badge. The last
update of a completed run is a conservative time bound, not its exact finish
instant. Never infer an authorized merge from this diagnostic.
"""
from datetime import datetime
import re


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None and value != "0" * 40


def _time(value):
    if not isinstance(value, str):
        raise ValueError("missing timestamp")
    try:
        t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("invalid timestamp") from exc
    if t.utcoffset() is None:
        raise ValueError("timestamp lacks timezone")
    return t


def _repo(obj):
    name = obj.get("full_name") if isinstance(obj, dict) else None
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", name):
        raise ValueError("invalid repository identity")
    return name.casefold()


def _association(pr, run):
    """Separate exact-head evidence from an explicit GitHub PR association."""
    refs = run.get("pull_requests")
    if refs is None or refs == []:
        return "head_only"
    if not isinstance(refs, list) or any(
            not isinstance(ref, dict) or type(ref.get("number")) is not int
            or ref["number"] <= 0 for ref in refs):
        raise ValueError("invalid workflow PR association")
    matches = [ref for ref in refs if ref["number"] == pr["number"]]
    if len(matches) != 1:
        raise ValueError("workflow PR association missing or ambiguous")
    ref = matches[0]
    head, base = ref.get("head"), ref.get("base")
    if not isinstance(head, dict) or not isinstance(base, dict):
        raise ValueError("incomplete workflow PR association")
    if head.get("sha") != pr["head"]["sha"]:
        raise ValueError("workflow PR association head mismatch")
    if not pr["base"].get("ref") or base.get("ref") != pr["base"]["ref"]:
        raise ValueError("workflow PR association base mismatch")
    repo_id = pr["base"].get("repo", {}).get("id")
    if type(repo_id) is not int or repo_id <= 0 or base.get("repo", {}).get("id") != repo_id:
        raise ValueError("workflow PR association repository mismatch")
    return "explicit_pr"


def audit_merge_timeline(pr, runs):
    """Classify exact-head PR runs; incomplete evidence never establishes compliance.

    A failure observed before merge does not identify the merger, certify that
    a required job was involved, or exclude other attempts not supplied here.
    """
    if not isinstance(pr, dict) or pr.get("merged") is not True:
        raise ValueError("actual merged PR required")
    head, base = pr.get("head"), pr.get("base")
    sha = head.get("sha") if isinstance(head, dict) else None
    if not _sha(sha) or not _sha(pr.get("merge_commit_sha")):
        raise ValueError("invalid immutable PR identity")
    if not isinstance(base, dict) or type(pr.get("number")) is not int or pr["number"] <= 0:
        raise ValueError("invalid PR identity")
    repo = _repo(base.get("repo"))
    merged = _time(pr.get("merged_at"))
    if not isinstance(runs, list):
        raise ValueError("workflow runs must be a list")
    evidence, seen = [], set()
    for run in runs:
        if not isinstance(run, dict) or type(run.get("id")) is not int or run["id"] <= 0 or run["id"] in seen:
            raise ValueError("invalid or duplicate workflow run")
        seen.add(run["id"])
        if (_repo(run.get("repository")) != repo or run.get("head_sha") != sha
                or run.get("event") != "pull_request"):
            raise ValueError("workflow run is not bound to this PR head and repository")
        association = _association(pr, run)
        for key in ("workflow_id", "run_attempt"):
            if type(run.get(key)) is not int or run[key] <= 0:
                raise ValueError("invalid workflow or attempt identity")
        created, updated = _time(run.get("created_at")), _time(run.get("updated_at"))
        if created > updated:
            raise ValueError("inconsistent workflow timestamps")
        if run.get("status") != "completed" or run.get("conclusion") != "failure":
            classification = "no_failure_proof"
        elif updated < merged:
            classification = "failure_observed_before_merge"
        else:
            classification = "failure_timing_unproven"
        # Creation after the merge rules out this run as pre-merge evidence.
        # A still-pending first attempt observed after merge is distinct from a
        # pending rerun, which may have an earlier completed attempt. Neither
        # observation establishes which workflows were required or who merged.
        timing = "timing_unproven"
        if created > merged:
            timing = "run_created_after_merge"
        elif (run["run_attempt"] == 1 and run.get("conclusion") is None
              and run.get("status") in ("queued", "in_progress", "pending", "waiting", "requested")):
            timing = "first_attempt_still_incomplete"
        elif run.get("status") == "completed" and updated < merged:
            conclusion = run.get("conclusion")
            if conclusion == "success":
                timing = "success_observed_before_merge"
            elif conclusion == "failure":
                timing = "failure_observed_before_merge"
            elif conclusion in ("cancelled", "timed_out", "action_required", "neutral",
                                "skipped", "stale", "startup_failure"):
                # A non-success is not necessarily a scientific failure or a
                # required check. Preserve that distinction in classification.
                timing = "terminal_non_success_observed_before_merge"
        evidence.append({"id": run["id"], "workflow_id": run["workflow_id"],
                         "run_attempt": run["run_attempt"], "association": association,
                         "status": run.get("status"), "conclusion": run.get("conclusion"),
                         "created_at": run["created_at"], "updated_at": run["updated_at"],
                         "classification": classification, "timing_evidence": timing,
                         "merge_minus_creation_seconds": (merged - created).total_seconds(),
                         "merge_minus_update_seconds": (merged - updated).total_seconds()})
    return {"repo": repo, "pr": pr["number"], "head_sha": sha,
            "merge_sha": pr["merge_commit_sha"], "merged_at": pr["merged_at"],
            "runs": evidence, "compliance_verified": False}


def audit_merge_job_timeline(pr, run, snapshot):
    """Audit job start and completion times for one exact-head workflow attempt.

    A workflow's updated_at is only an upper time bound. Job completed_at
    can establish that the observed attempt finished after a merge. A running
    or completed job with a later start also proves it did not finish before
    the merge, even when completed_at is absent. Earlier
    attempts, required policy and production authorization remain unverified.
    Only a complete single-page REST jobs snapshot is accepted.
    """
    timeline = audit_merge_timeline(pr, [run])
    merged = _time(timeline["merged_at"])
    created = _time(run["created_at"])
    updated = _time(run["updated_at"])
    if not isinstance(snapshot, dict):
        raise ValueError("invalid jobs snapshot")
    total, jobs = snapshot.get("total_count"), snapshot.get("jobs")
    if (type(total) is not int or not 0 <= total <= 100
            or not isinstance(jobs, list) or len(jobs) != total):
        raise ValueError("incomplete jobs snapshot")
    evidence, seen = [], set()
    for job in jobs:
        if (not isinstance(job, dict) or type(job.get("id")) is not int
                or job["id"] <= 0 or job["id"] in seen
                or type(job.get("run_id")) is not int or job["run_id"] != run["id"]
                or type(job.get("run_attempt")) is not int
                or job["run_attempt"] != run["run_attempt"]
                or job.get("head_sha") != timeline["head_sha"]
                or not isinstance(job.get("name"), str) or not job["name"].strip()):
            raise ValueError("invalid or duplicate job identity")
        seen.add(job["id"])
        start = _time(job["started_at"]) if job.get("started_at") is not None else None
        finish = _time(job["completed_at"]) if job.get("completed_at") is not None else None
        if ((start is not None and (start < created or start > updated))
                or (finish is not None and (finish < created or finish > updated))
                or (start is not None and finish is not None and start > finish)):
            raise ValueError("inconsistent job timestamps")
        status, conclusion = job.get("status"), job.get("conclusion")
        if status == "completed":
            if finish is None or not isinstance(conclusion, str) or not conclusion:
                raise ValueError("completed job lacks completion evidence")
            timing = ("completed_before_merge" if finish < merged else
                      "completed_after_merge" if finish > merged else "same_second_unproven")
        else:
            if finish is not None or conclusion is not None:
                raise ValueError("non-completed job has terminal evidence")
            timing = "completion_unproven"
        # Queued jobs may expose timestamps that do not establish execution.
        start_timing = "start_unproven"
        if start is not None and status in ("in_progress", "completed"):
            start_timing = ("started_before_merge" if start < merged else
                            "started_after_merge" if start > merged else "same_second_unproven")
        evidence.append({
            "id": job["id"], "name": job["name"], "status": status,
            "conclusion": conclusion, "started_at": job.get("started_at"),
            "completed_at": job.get("completed_at"), "timing_evidence": timing,
            "start_timing_evidence": start_timing,
            "start_minus_merge_seconds": (start - merged).total_seconds() if start_timing != "start_unproven" else None,
            "completion_minus_merge_seconds": (finish - merged).total_seconds() if finish else None,
            "first_attempt_job_incomplete_at_merge": bool(
                run["run_attempt"] == 1 and created <= merged and
                (timing == "completed_after_merge" or start_timing == "started_after_merge")),
        })
    return {
        "repo": timeline["repo"], "pr": timeline["pr"], "head_sha": timeline["head_sha"],
        "merge_sha": timeline["merge_sha"], "merged_at": timeline["merged_at"],
        "run_id": run["id"], "run_attempt": run["run_attempt"],
        "association": timeline["runs"][0]["association"], "jobs": evidence,
        "all_observed_jobs_succeeded_before_merge": bool(evidence and all(
            j["timing_evidence"] == "completed_before_merge" and j["conclusion"] == "success"
            for j in evidence)),
        "required_policy_verified": False, "compliance_verified": False,
    }
