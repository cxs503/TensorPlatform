"""Distinguish known blanket approval from independent review evidence."""


def approval_channel(note):
    """Classify the recorded decision note; never certify reviewer independence.

    TP_AUTO_APPROVE_DEV_ACCEPTANCE explicitly approves every pending dev
    acceptance. Its marker is evidence of that policy, not of a review.
    A different or missing note cannot establish independence either.
    """
    if not isinstance(note, str) or not note.strip():
        return "unknown"
    normalized = " ".join(note.casefold().split())
    if normalized.startswith("[auto-approve] tp_auto_approve_dev_acceptance:"):
        return "blanket_auto_approval"
    if normalized.startswith("[auto-approve]"):
        return "other_auto_approval_unverified"
    return "unverified"
