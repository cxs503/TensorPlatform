# Coupling registry repair and shape verification (2026-12-26)

## Scope

Base main `c93bac349e21ee3724b14ba2d475dec21bfeb9c5`.
[PR #1654 CI 51947450352](https://github.com/cxs503/TensorPlatform/actions/runs/51947450352)
and [exact main CI 51943827125](https://github.com/cxs503/TensorPlatform/actions/runs/51943827125)
both report the same four new-red coupling-contract tests; the PR's Merge
Master sources do not cause those failures. Original [PR #734](https://github.com/cxs503/TensorPlatform/pull/734)
added seven v1 and two v2 contract JSON files, although its report and maps
specify nine v1 and three v2 overlays. Files were absent in the original PR.

A concurrent [PR #1655](https://github.com/cxs503/TensorPlatform/pull/1655)
submitted the missing declarations first, at head
`d83c99c403eb1de87ad38e49e403ee24661b159b`. This branch intentionally
adopts the three **identical Git blobs from #1655**, rather than competing
definitions:

| File | Blob |
|---|---|
| contracts/coupling/v1/manoeuvring.json | 5e1a0afe9b68b655299dc2bc879bfdc6333d864e |
| contracts/coupling/v1/seakeeping.json | dbd068528584e7043ec2d7e05e38495a4878f108 |
| contracts/coupling/v2/seakeeping.json | 843f5744e038b730e4aa89821e6c07abd589fe99 |

The archived legacy migration payload supplies scalar 12 kN wave-added
resistance, and its edge endpoints are now both scalar, preserving that
contract and avoiding any inferred direction. The two unused manoeuvring
outputs are proposed from native MMG and optional as in #1655, not recovered
historical bytes. The existing seakeeping migration note referred ambiguously
to vector direction; clarify **scalar magnitude**, not a scalar-to-vector
transformation. Structure's sway force remains a three-component vector.
Reusing the original Quantity constructor in generic migration validation
now catches rank mismatch as well as nonfinite values. This guard checks the
post-migration payload; no domain formulas are added to the platform core.
The original actual acceptance runner and original scalar test remain
unchanged. The initial branch alternative that required a vector for wave
added resistance is superseded by this consolidated version.

R2 (material versioned interface data). Accountable maintainer cxs503.
Producer/verifier: ChatGPT Dot, actual CPU replay; #1655 independently
provided the three declarations, source identified above. Separate review and
maintainer approval still required before merge/release. No DCO or human
approval claimed; model/run ID not exposed. No third-party asset/license
change. No actual seakeeping-to-manoeuvring dispatch, physical benchmark
qualification, solver deployment, or commercial approval.

## Reproducible verification

```sh
cd backend
python -m pytest -q tests/test_coupling_contracts.py tests/test_coupling_acceptance_evidence.py
```
Baseline first original test module **38 pass / 4 fail**, exactly the four
CI IDs. Consolidated candidate **84/84 pass in 0.49 s, zero skipped**,
including the complete two scoped modules. Eight added tests cover exact
ID roster/both maps, five bad scalar shapes, real native MMG force
computation followed by existing structural force unit/shape exchange, and
finite scalar rejected at a declared vector port. The 76 original tests were
not weakened. This is no proof of full backend or remote CI success.

```sh
# From root, unchanged actual original acceptance CLI
python tools/coupling_contracts/acceptance.py
```
All six gates a,b,c,d,e,positive_control true, 9 contracts / 10 edges, no
violations; 100 unit roundtrips max relative error 2.547975069248452e-16;
orthonormality max 2.220446049250313e-16; point roundtrip max
2.842170943040401e-14; 10/10 dimensional negative controls intercepted.
Raw acceptance JSON SHA256:
`062bd4002babbbf270feb72d28c37abfc3e6336b0de871f3db11e42ef68793b5`.
This is a CPU evidence digest, not a successful GitHub CI receipt.

## Remaining unrelated gates

Exact main and #1654 both fail Structural domain-surface P162-N10
(40 registered versus 42 raw modules, 4 source content drifts and 5
unregistered dependency sites). The manifest/gate must not be edited to
forgive actual architectural changes. No owner approval or domain
return-to-seam work is claimed. Full backend has 241 red on hosted CI (4 new),
root collection had 343 errors on #1654. This patch addresses the four named
new-red tests, not the entire repository. Fresh hosted checks are required.
