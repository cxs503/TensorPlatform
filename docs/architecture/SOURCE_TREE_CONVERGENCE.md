# Source-tree convergence: TAC-01 / TAC-08, increment 1

This is a domain-neutral repository-hygiene control, not a scientific acceptance
gate or a replacement for the existing domain-surface manifest, branch hygiene,
reuse preflight, capability ledger, or benchmark gates.

## Evidence and rules

The scanner reads **committed Git blobs** (no imports, network or working-tree
inspection). Python duplicate counts include regular tracked .py files larger
than 100 bytes; identical Git object IDs form a group. The excess count is
\(\sum(n-1)\), not duplicated lines or a deletion authorization.

Two narrow blocking rules apply to new or modified tracked paths:
- `TRACKED_WORKSPACE`: root staging, scratch, cache and tmp directories, or a
  cluster job `cj<digits>/repo/` checkout at any depth.
- `EXACT_SOURCE_MIRROR`: a nontrivial exact copy of a canonical source path
  under an additional directory prefix. E.g. `src/package/kernel.py` and
  `backup/src/package/kernel.py`.

Canonical roots are explicit, repeatable inputs; default `src`. A root-level
package can be selected with `--canonical-root package`. The Platform workflow
uses `src` and `backend`. Arbitrary same-content Python files with different
paths (e.g. repeated test fixtures) are inventoried but not automatically
blocked. Existing findings remain visible; deleting debt passes, moving it
or changing a flagged workspace produces a new/changed path violation.
A previously unchanged mirror becoming detectable because its source changed
is reported, not used to block an unrelated PR.

## Run locally

```sh
python tests/test_source_tree_gate.py -v
python tools/audit/source_tree_gate.py --repo . --canonical-root src \
  --canonical-root backend --json /tmp/source-census.json scan
python tools/audit/source_tree_gate.py --repo . --canonical-root src \
  --canonical-root backend --json /tmp/source-gate.json check --base origin/main --head HEAD
```

An authorized operator can also use the GitHub Git Trees API's complete
recursive tree JSON with `scan --tree-json FILE`. Truncated or malformed
input is withheld. This offline mode is inventory-only, never merge evidence.
The PR workflow compares the PR merge commit against its base SHA
using local Git; it does not accept a hand-edited baseline file.

Exit codes: 0 = pass (or inventory-only), 1 = new/modified forbidden paths,
2 = withheld/error. JSON contains explicit verdict and tracked path evidence.
The job uploads findings even when the gate fails. Branch protection and
cross-repository rollout are separate maintainer decisions.

## First real public-repository census (2026-12-31)

The scanner was run against complete recursive GitHub tree responses pinned
to the returned object IDs. Entries below are observational, not a
permissive baseline; the PR gate always compares real commits.

| Repository | Object ID | Tracked blobs | Python duplicate excess | Workspace findings | Mirror findings | Unique flagged paths |
|---|---|---:|---:|---:|---:|---:|
| TensorPlatform | 13eb0887398af617b6ff074f91352e0e3ee0c3ec | 10983 | 127 | 4 | 1 | 5 |
| TensorDEM | 1b9a392e676a77aaf7dba2a8fe544c6e030a46fc | 9534 | 2219 | 2423 | 2009 | 2430 |
| TensorSPH | 6d87dc044fdbaec7e4aae27446f067742e0cbd0d | 6738 | 972 | 2197 | 0 | 2197 |
| TensorBEM | f2c5a2b57f9efcc105aa28620bc835131913ccb7 | 5810 | 179 | 118 | 129 | 176 |
| TensorPhysics | 28a8fda5f93079197239613e4373426280077d34 | 5694 | 2 | 3 | 0 | 3 |

The counts overlap between rules, and general duplicate groups may include
legitimate independent evidence. No private-repository paths, identities or
results are published here.

## Controlled retirement (TAC-02)

Prioritize TensorDEM's two large staged trees and TensorSPH's cluster
checkout. Do not remove a staged tree selectively just because some files
match: it may be an executable historical reproducer. Before retirement:

1. Pin the originating commit and produce a complete path/blob inventory,
   separating exact canonical matches from unique/divergent content.
2. Audit references in executable scripts, tests, evidence manifests, and
   published benchmark/knowledge links. Preserve or migrate referenced
   reproducer and results, including negative results; record immutable
   source and artifact references. Do not rewrite history.
3. Replace active-copy consumers with canonical public APIs or pinned
   historical checkouts rather than breaking them.
4. In a scoped PR, run affected real CPU regression and benchmark commands
   at unchanged tolerances, compare outputs, and retain a rollback path.
5. Re-scan before/after and keep the original evidence in its owning
   repository/approved data store. Independent verification is required.
   Do not conflate code reduction with numerical accuracy.

## Boundaries and limitations

This increment detects exact object duplication and configured workspace
patterns only. It cannot detect semantic duplication, copied code with
edits, unconfigured naming schemes, untracked local files, runtime import
shadowing, or verify numerical results. Git submodules are not traversed.
A new project with nonstandard layout requires explicit canonical roots.
Do not lower an existing gate or publish private census data to enable
rollout. For authority and policy review, see the canonical ecosystem
vision, project charter, structural domain-surface gate and agent
contribution policy.

Provenance: producer ChatGPT (OpenAI), model identifier not exposed for
repository attestation; task TAC-01/TAC-08 increment 1; accountable human
maintainer cxs503. New code authored for this task; no third-party code
copied or new dependencies introduced. Local standard-library real Git
regression: 13 tests passed. Independent reviewer and GitHub CI are pending.
Risk R2: new cross-domain governance capability, maintainer approval required
before merge. No human sign-off or approval is asserted.

CI follow-up: PR #1730's real Git control cases all passed, but the
root-wide `unittest discover` also imported the unrelated
`tests/test_coupling/__init__.py` and failed because NumPy is intentionally not
installed in this standard-library-only job (run 52975085871). Invoke the
specific test file directly instead. This changes no gate criteria or tests.
The original PR was merged by existing merge-master automation before its
source-tree check concluded; do not interpret that merge as acceptance.
