# Scoped capability discovery handoff (v1)

Goal: let an authorized inventory consumer prepare an existing WorkPackage
without adding a parallel scheduler, registry or mission status vocabulary.
The receipt is private runtime input, not a permission grant. The adapter does
not read credentials, contact remote services, create issues, claim leases or
approve results.

Inputs: tensor.reuse-receipt/1 (target_repo, target_sha, catalog_sha256,
findings of repo/path/snapshot_sha/observed_sha/state, decision, blockers,
scientific_verdict=null, authorization=false); a separately observed GitHub
main head map; a request with the existing WorkPackage fields. V1 permits only
main, exact located existing paths and nonempty original criteria. The receipt
digest is retained in verification_profile for audit, not authentication.
Caller must verify source, authorization, freshness, acceptance and existing
mission/admission policy before any submission. Negative inventory results are
not proof of missing capability.

    python -m github_exchange.reuse_preflight request.json receipt.json heads.json

Output is a normal tensor-exchange:v1 block in needs-strong-model state.
It never mutates mission status, claims or approvals. The established exchange
reconciler remains the sole execution mechanism. This is a preparation seam;
automatic dispatch and production enforcement are separate integration work.
The public regression fixture contains only public repository references;
no private discovery content belongs in this repository.

Contribution: ChatGPT agent, model identifier unavailable, accountable
maintainer cxs503; R2 feature, independent verifier challenged target branch,
dependency type and delimiter handling; corrected with regression tests.
No third-party code/dependencies or license change. Human approval required
before merge/release.
