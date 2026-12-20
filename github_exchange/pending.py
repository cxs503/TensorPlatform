"""Single-writer verification journal records for the v1 exchange."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .protocol import VerificationResult, WorkPackage, compute_event_key


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def scope(wp: WorkPackage) -> str:
    # Changes in label do not grant a different command, budget, target or attempt.
    fields = wp.to_dict()
    fields.pop("status", None)
    return digest(fields)


def authorized_verify(comment: dict) -> bool:
    return (comment.get("author_association") in ("OWNER", "COLLABORATOR", "MEMBER")
            and (comment.get("body") or "").strip() == "/verify")


@dataclass
class Pending:
    repo: str
    issue: int
    pr: int
    head: str
    base: str
    exchange: str
    attempt: int
    command_hash: str
    run: str
    scope_hash: str
    posted_pr: bool = False
    posted_issue: bool = False
    receipt_hash: str = ""

    def matches_pr(self, number, base, head):
        return (number, base, head) == (self.pr, self.base, self.head)

    def receipt(self, data: dict) -> VerificationResult | None:
        if not isinstance(data, dict) or type(data.get("pr_number")) is not int:
            return None
        if (not self.matches_pr(data["pr_number"], data.get("base_sha"), data.get("head_sha"))
                or type(data.get("schema_version", 1)) is not int
                or not self.exchange or data.get("exchange_id") != self.exchange
                or data.get("run_id") != self.run or type(data.get("attempt")) is not int
                or data["attempt"] != self.attempt or data.get("schema_version", 1) != 1
                or digest(data.get("command")) != self.command_hash
                or not isinstance(data.get("source_tree_id"), str) or not data["source_tree_id"].strip()
                or not isinstance(data.get("environment"), dict) or not data["environment"]
                or data.get("verdict") not in ("passed", "failed", "blocked", "cancelled")
                or type(data.get("exit_code")) is not int):
            return None
        event = compute_event_key(self.repo, self.pr, self.head)
        if data.get("event_key", event) != event:
            return None
        if data["verdict"] == "passed":
            if (data["exit_code"] != 0 or data.get("unverified_scope")
                    or any(type(data.get(k)) is not int or data[k] < 0
                           for k in ("tests_passed", "tests_skipped", "tests_failed"))
                    or not data["tests_passed"] or data["tests_failed"] or data["tests_skipped"]):
                return None
        result = VerificationResult(**{k: v for k, v in data.items()
                                      if k in VerificationResult.__dataclass_fields__})
        if self.receipt_hash and digest(result.to_dict()) != self.receipt_hash:
            return None
        return result
