"""Canonicalize case-insensitive GitHub repo names within one discovery cycle."""
from __future__ import annotations


def canonical_queue_inputs(repos, extra_prs):
    """Retain configured spelling and stable order; deduplicate PR aliases.

    GitHub repository names are case-insensitive. Keep the first configured
    spelling for downstream manifest lookups and error quarantine. Extras
    outside the configured list remain eligible for the existing supplement
    path, but their case aliases share a single identity within the cycle.
    """
    canonical = {}
    for repo in repos:
        canonical.setdefault(repo.casefold(), repo)
    configured = list(canonical.values())
    extra = []
    seen = set()
    for repo, number in extra_prs or ():
        name = str(repo)
        identity = name.casefold()
        name = canonical.setdefault(identity, name)
        number = int(number)
        key = (identity, number)
        if key not in seen:
            seen.add(key)
            extra.append((name, number))
    return configured, extra
