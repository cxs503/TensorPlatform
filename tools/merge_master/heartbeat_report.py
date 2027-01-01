"""Publish cycle evidence without mistaking incomplete discovery for health."""


def heartbeat_payload(rep, *, pid, identity):
    payload = {"pid": pid, "cycle": rep.cycle,
               "at": rep.generated_at, "counts": rep.counts(),
               "dry_run": rep.dry_run,
               "audit_seq": rep.audit.get("seq", 0),
               "audit_head": rep.audit.get("head"),
               "startup_identity": identity}
    # The engine preserves discovery errors in the cycle audit summary.
    # Keep successful work and the terminal audit receipt, but never mark
    # incomplete discovery as healthy. Do not copy external error details.
    errors = rep.audit.get("queue_discovery_errors")
    if errors:
        payload["error"] = "queue_discovery_incomplete"
        payload["queue_discovery_error_count"] = len(errors)
    reconcile_errors = rep.audit.get("reconciliation_error_count", 0)
    if reconcile_errors:
        payload.setdefault("error", "reconciliation_incomplete")
        payload["reconciliation_error_count"] = reconcile_errors
    pending = rep.audit.get("writeback_pending_count", 0)
    if pending:
        payload.setdefault("error", "mission_writeback_pending")
        payload["writeback_pending_count"] = pending
    return payload
