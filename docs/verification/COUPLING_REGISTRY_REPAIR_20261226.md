# Coupling registry repair and shape verification (2026-12-26)

## Scope and provenance

Base main `c93bac349e21ee3724b14ba2d475dec21bfeb9c5`.
[PR #1654 CI 51947450352](https://github.com/cxs503/TensorPlatform/actions/runs/51947450352)
and [exact main CI 51943827125](https://github.com/cxs503/TensorPlatform/actions/runs/51943827125)
both report the same four new-red coupling-contract tests; the PR's three Merge
Master sources do not cause those failures. Original [PR #734](https://github.com/cxs503/TensorPlatform/pull/734)
added seven v1 and two v2 contract JSON files, although its report and edge maps
specify nine v1 and three v2 overlays. The missing seakeeping and manoeuvring
files were not present in the original PR file listing. This change is a **new
proposed definition**, not a claim that missing historical bytes were recovered.

- Seakeeping names, count and variant are bound to
  `docs/reports/m7212/report.md`, `contracts/coupling/coupling-map.v{1,2}.json`,
  `migrations.v1_to_v2.json`, the original migration test and existing
  `backend/api/domain/ship_seakeeping.py` angle/RAO units. Follow the registered
  frame and existing structure/stability units. Explicit force vector is
  required instead of inferring direction from a signed or unsigned magnitude.
- Manoeuvring names, reference force group and count come from m7212 and the
  maps. The two additional names yaw_rate/yaw_moment are the proposed fields
  from the native MMG state r and force N in `backend/methods/manoeuvring/model.py`;
  they are not represented as recovered legacy data. The reference length
  must be explicitly supplied; overall length is not silently equated with
  perpendicular length. Sway force is passed as a three-component force; no
  scalar-to-vector coercion. This is a data/interface repair in an existing
  registry, **not** a new specialist algorithm in the platform core.
- The old scalar added-resistance migration example was inconsistent with the
  vector edge. Preserve the angle conversion and rename, but make the positive
  input and expectation an explicit three-component vector. Reject scalar,
  short, long and nested invalid loads by reusing the normal Quantity
  constructor during post-migration validation; do not synthesize direction.
- R2 (material versioned interface data); maintainer cxs503 accountable.
  Producer/verifier: ChatGPT Dot, local actual CPU replay; separate review
  and maintainer approval required before merge/release. No DCO or human
  approval claimed; model/run ID not exposed. No third-party asset or license
  changes. No actual seakeeping-to-manoeuvring solver dispatch, field
  integration, physical benchmark qualification or commercial approval.

## Reproducible verification

Exact baseline command from original suite:
```sh
cd backend
python -m pytest -q tests/test_coupling_contracts.py
```
Baseline **38 pass / 4 fail** with the same four CI IDs. The three candidate
contract files alone made the unchanged suite 42/42 pass, but the scalar
fixture exposed a payload shape gap. After the stronger migration guard and
seven new cases, **49/49 pass, no skipped tests**. Added controls check exact
ID roster and both maps, five malformed force shapes, and real native MMG
force computation followed by unit/shape exchange into the existing structural
force port. No substitute solver or mocked result.

```sh
# from repository root; actual original acceptance CLI
python tools/coupling_contracts/acceptance.py
```
All six gates a,b,c,d,e,positive_control true, 9 contracts / 10 edges, no
violations; 100 unit roundtrips max relative error 2.547975069248452e-16;
orthonormality max 2.220446049250313e-16; point roundtrip max
2.842170943040401e-14; 10/10 dimensional negative controls intercepted.
Both newly declared disciplines have eight ports, rank 3, five independent
nondimensional groups and one declared group, matching the report's counts.
New raw acceptance JSON SHA256:
`5693930bee14234af9e3d353f05efb3e929dd40a1f65561bd64ca53194dc031e`.
This is a CPU evidence hash, not a successful GitHub CI receipt.

## Remaining unrelated gates

Exact main and #1654 both fail Structural domain-surface P162-N10
(40 registered versus 42 raw modules, 4 source content drifts and 5
unregistered dependency sites). The report/gate must not be edited to
forgive those actual architectural changes. No owner approval or domain
return-to-seam work is claimed by this repair. Full backend has 241 red
reported by hosted CI (4 new), root collection had 343 errors on #1654.
This patch targets the four named new-red contract tests, not the entire
repository. Fresh hosted checks are required.
