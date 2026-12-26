"""Revalidate the current mission record at the live merge boundary."""
from . import gates as G
from .model import GateOutcome, Reason


def refresh_acceptance(ledger, pr, initial_snapshot):
    """Return current G1 and record; never treat stale acceptance as authority.

    The production PlatformLedger exposes find_fresh to bypass its cycle
    cache. Other ledger adapters must provide an authoritative find result.
    A changed record, including a new approving mission, gets a fresh full
    evaluation on the next cycle instead of inheriting the previous gates.
    """
    try:
        lookup = getattr(ledger, "find_fresh", None)
        current = (lookup if callable(lookup) else ledger.find)(pr.repo, pr.number)
        gate = G.gate_acceptance(current, pr=pr)
        if gate.ok and (initial_snapshot is None or current.to_json() != initial_snapshot):
            gate = GateOutcome(G.G1, False, "acceptance changed during evaluation",
                               dict(gate.evidence, reason=Reason.ACCEPTANCE_MISSING))
        return gate, current
    except Exception:
        # Do not expose transport bodies or credentials in the audit log.
        return GateOutcome(G.G1, False, "current acceptance unavailable",
                           {"reason": Reason.ACCEPTANCE_MISSING}), None
