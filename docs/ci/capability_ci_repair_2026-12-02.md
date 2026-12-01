# Capability CI repair — 2026-12-02

## Status and scope

The dependency, archive and submission-filter defects are repaired and locally
regressed. **The execution-evidence job remains blocked because its genuine
21-capability snapshot is unavailable.** No production snapshot, successful
deployment or new GitHub Actions result is claimed by this record.

Repair base: `e4f0c8f64cedc4499d797ef9bb0e52b9f361c4f1`.

This belongs in TensorPlatform's domain-neutral execution/evidence infrastructure.
It changes CI dependency installation, the versioned evidence transport contract,
snapshot integrity checks and the pusher's delivery completeness checks. It does
not change scientific formulas, capability acceptance thresholds, frozen baselines,
calibration labels or the existing C1-C7 acceptance implementation.

## Observed failure and why the prior remediation did not reach GitHub

The current main's [drift run 46641023095](https://github.com/cxs503/TensorPlatform/actions/runs/46641023095)
failed two dashboard tests with `ModuleNotFoundError: matplotlib` (53 passed).
The [execution-evidence run 46754749094](https://github.com/cxs503/TensorPlatform/actions/runs/46754749094)
passed its self-tests (48 passed, 2 skipped), then failed to read
`artifacts/evidence_collection/summary.json`. Its upload found no execution-evidence
files. The independent static audit job succeeded.

[PR #1377](https://github.com/cxs503/TensorPlatform/pull/1377) had already exposed
the same two failures. The remediation ledger
[m20781_main_ci_triage.md](m20781_main_ci_triage.md) claimed a local snapshot
recovery, but the actual [published m20781 commit](https://github.com/cxs503/TensorPlatform/commit/1757e6eb3f5e90d395ca6a15d72b2aa89354e552)
contains only five files and records 51 filtered files. None is the restored
snapshot. The [original m12475 publication](https://github.com/cxs503/TensorPlatform/commit/4031649db5cb3979097205fd45bd54feb7cf7f88)
likewise records 49 filtered files.

`ops/taskplane/tp_pusher.py` excluded every `artifacts/` path. Its additional
path, file-size and file-count filters could also silently truncate a bundle.
The old CI upload listed only three top-level JSON files; even a successful
upload would omit the per-capability acceptance files, tables and ledger view.

The original commit named by the remediation ledger, `643d41e57`, could not be
retrieved from GitHub. Checks of the original publication, remediation heads and
their Actions artifacts found no complete execution snapshot. Existing prose
and static audit reports cannot reconstruct raw observations.

## Implemented changes

### Dependencies and drift selection

`tools/capability_drift/requirements-ci.txt` pins the directly used packages:
`pytest==9.1.1` and `matplotlib==3.10.8`. These are already used elsewhere in the
repository; no external source is vendored. CI uses the noninteractive `Agg`
backend and still runs both plotting tests. Both capability-audit jobs also pin
the tested pytest version.

Invalid Git comparison ranges now produce a nonzero result and diagnostic JSON.
The monitor no longer silently falls back to only the last commit. A NUL-delimited
diff and explicit add/delete treatment retain both sides of renamed paths.
Changes to the active registry, monitoring implementation, dependencies or workflow
run all registered capabilities. Other paths retain capability-specific matching.
The demo workflow still checks its one registered synthetic selfcheck capability;
this is not evidence that every platform capability has been exercised.

Missing baselines, failed cases and absent metrics remain unverifiable/yellow and
now return exit code 2. Detected drift returns 1. Passing checks and explicitly
unaffected changes return 0. No 5% threshold or whitelist is relaxed.

### Durable evidence input and integrity

`evidence_collection.archive.v1` stores its manifest at
`data/evidence_collection/snapshot/manifest.json` and immutable UTF-8 objects at
`objects/<sha256>.txt`. Hash-only filenames avoid treating capability identifiers
as domain-source filenames. The original runtime paths remain in the manifest.

The spec defines the complete inventory: summary, ledger view and acceptance/table
pairs for every capability (44 source files for the current 21 capabilities).
The manifest binds original collection time, explicit full source commit,
spec fingerprint, ruleset, output location, every file's size and byte digest.
`archive` preserves existing bytes; `restore` validates and replaces the runtime
directory only after the full chain has passed. Both use the same frozen buffers
for verification and writing.

Verification checks exact capability coverage, the spec and declared sources,
acceptance self-digests, replayed grades, summary/ledger consistency, reconstructed
tables and stored probe criteria. Missing or empty inputs fail. Acceptance adds
C0 integrity before the unchanged C1-C7 criteria and rejects alternate unchecked
summary/ledger paths. Skipped or unexecuted tests no longer count as executed
evidence. A historical bundle with inconsistent counts must fail rather than be
silently rewritten.

Hash integrity is relative to the reviewed manifest. It is not a digital signature,
proof of actual execution, or proof that the historical service remains deployed.
Source-commit provenance still requires review; no fresh production certification
is created by replaying old data.

### Submission filters and diagnostics

Runtime copies and diagnostics are generated under the narrowly ignored
`artifacts/evidence_collection/`. A genuine newly collected runtime bundle must
match a complete archive byte for byte before the pusher may publish its associated
changes. Force-added raw evidence is rejected with an instruction to archive it.

The pusher preserves ordinary artifact/domain filters and its existing file limits.
For archive deliveries it additionally checks exact inventory, hashes, text bytes,
no symlinks, a 4 MiB aggregate bound, and known remote overlap. Missing members,
filtering, the 80-file cap, remote compare failure/truncation or concurrent archive
changes block the entire publication before any remote objects are created.
Verified bytes are cached for publication; post-verification local edits cannot
replace them. Content requiring the pusher's existing redaction is rejected before
sealing rather than rewritten inside a hashed evidence bundle.

CI runs the evidence and pusher regression suites, restores the archive, verifies it
and evaluates acceptance. Failed stages retain JSON diagnostics; uploads include
the full archive, full runtime bundle and JUnit output. Missing uploads are errors.

## Actual local regression

Environment: CPython **3.11.18**, pytest **9.1.1**, matplotlib **3.10.8**.
This matches the workflow's Python 3.11 series. Test data is temporary and synthetic
where stated; it has not been committed as production evidence.

| Check | Observed result |
|---|---|
| Original 55 drift tests in a clean pytest-only Python 3.11 environment | 2 failed, 53 passed; both failures are missing matplotlib |
| Original evidence self-tests | 48 passed, 2 skipped |
| Original evidence `verify` | Exit 1, missing summary traceback reproduced |
| Fixed drift suite | 71 passed |
| Fixed evidence suite | 88 passed, 2 skipped |
| Pusher delivery regressions | 21 passed; all external GitHub calls stubbed |
| Combined three repaired suites | **180 passed, 2 skipped in 9.97s** |
| Existing static capability audit suite | **64 passed** (two existing deprecation warnings) |
| Total distinct targeted tests | **244 passed, 2 skipped** |
| Static spec regeneration | 21 capabilities; generated spec has no Git diff |
| Static golden audit | Agreement 1.0; acceptance PASS |
| Golden REAL→MOCK negative controls | 2/2 detected, worktree unchanged |
| Real-ledger REAL→MOCK negative control | 1/1 detected, worktree unchanged |
| Existing real-ledger static audit | Gate PASS, acceptance PASS; 20 WITHHELD, 1 REAL |
| Drift CLI, explicit full run | One registered selfcheck executed, GREEN, exit 0 |
| Drift CLI, only active gate configuration changed | One selfcheck executed, GREEN, exit 0 |
| Drift CLI, invalid comparison base | Exit 2 with diagnostic JSON |
| Actual repository archive restore | Exit 1, `ARCHIVE_UNAVAILABLE` |
| Actual repository snapshot verify | Exit 1, `SNAPSHOT_UNAVAILABLE`, verified 0/21 |
| Actual repository execution acceptance | Exit 1, C0 integrity failure |
| Baselines, spec, calibration, threshold configs and C1-C7 gate implementation | No diff |
| Workflow YAML, dependency consistency and `git diff --check` | Passed |

The two skips are existing tests conditional on a committed production snapshot
and its ledger block. Neither exists. Separate CLI integrity and acceptance gates
still fail, so the skips cannot turn production acceptance green.

New negative controls cover missing/truncated input, empty capability sets, wrong
spec/source metadata, altered tables, tampered hashes and ledgers, unsafe paths,
symlinks, alternate input directories, undeclared objects, concurrent byte changes,
file-limit truncation and incomplete remote comparison. A local HTTP integration
test sends real loopback GET/POST requests to an explicitly synthetic three-capability
server, verifies 3/3 records and restores all eight source files byte for byte. It
tests pipeline mechanics and is not substituted for deployment evidence.

Reproduction commands (from the repository root):

```bash
python -m pip install -r tools/capability_drift/requirements-ci.txt
python -m pytest -q tools/capability_drift/tests tests/evidence_collection \
  tests/test_ci_evidence_delivery.py tests/capability_audit_gate
python -m scripts.gen_capability_audit_spec
git diff --exit-code -- config/capability_audit_gate/spec.json
python -m tools.capability_audit_gate.cli audit \
  --spec config/capability_audit_gate/golden/spec.json \
  --root config/capability_audit_gate/golden --out /tmp/capability-golden \
  --enforce-acceptance
python -m tools.capability_audit_gate.cli drill \
  --spec config/capability_audit_gate/golden/spec.json \
  --root config/capability_audit_gate/golden --out /tmp/capability-drill-golden
python -m tools.capability_audit_gate.cli drill \
  --spec config/capability_audit_gate/spec.json --root . \
  --out /tmp/capability-drill-real
python -m tools.capability_audit_gate.cli audit \
  --spec config/capability_audit_gate/spec.json --root . \
  --out /tmp/capability-real --baseline config/capability_audit_gate/baseline.json \
  --contrast artifacts/capability_ledger/capability_ledger_resolved.json \
  --fail-on-gate --enforce-acceptance
python -m tools.capability_drift.ci \
  --registry-dir config/capability_drift/demo --all
# The following remain nonzero until authentic, acceptable input is supplied:
python -m tools.evidence_collection.cli restore
python -m tools.evidence_collection.cli verify
python -m tools.evidence_collection.cli acceptance
```

## Remaining acceptance prerequisite

Recover the complete original bundle from the deployment host, or perform a real
new collection against the actual service and bound tests. Follow
[the collection/archive instructions](../../tools/evidence_collection/README.md).
Review the recorded source commit and observations, submit all manifest objects
as one change, then run the unchanged C1-C7 acceptance gate. New observations may
expose real capability regressions; those must be investigated, not waived.

No missing production observation is reconstructed from reports. The runtime
pusher changes have not been deployed to the external host by this work. No merge
into main, external PR message or newly successful GitHub Actions execution is
represented by these local results.

## Agent provenance and review

- Accountable human maintainer: `cxs503` (Tensor project maintainer).
- Producer: ChatGPT / GPT-6 Astra Pro; runtime build identifier unavailable.
- Work package: `capability-ci-evidence-20261202`; branch
  `fix/capability-ci-evidence-20261202`.
- Parallel roles: historical remote-log audit, drift implementation, evidence
  implementation, root integration/pusher repair. Separate reviewer agents checked
  drift and the evidence/pusher changes; findings on input mixing, symlink writes,
  source bindings, byte buffering and unknown remote overlap were fixed and retested.
- Risk: R2, because this adds a versioned evidence transport contract and changes
  publication failure behavior. No automatic merge or external runtime deployment.
- Upstream material: existing repository source and tests; GitHub's
  [artifact upload contract](https://github.com/actions/upload-artifact) and
  [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).
  No third-party source copied or vendored; existing license notices unchanged.
- Agent review is quality evidence, not a human signature or DCO attestation.
