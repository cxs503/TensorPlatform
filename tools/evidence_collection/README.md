# Evidence collection snapshots

The collection pipeline and the offline replay gate have separate roles.
`collect` records observations on the host that actually runs the service and
bound tests. CI restores and checks a historical snapshot; it does not claim to
have contacted that service or validated a deployment.

## Durable archive contract

The committed input is `data/evidence_collection/snapshot/manifest.json` and
the content-addressed text objects listed by that manifest. The generated
working copy remains `artifacts/evidence_collection/`.

The manifest has schema `evidence_collection.archive.v1` and records:

- The full source commit supplied by the collector/operator.
- The original `summary.json` collection timestamp.
- The canonical spec SHA256, ruleset and runtime output path.
- The byte SHA256, byte size and object path of every required file.

The complete inventory is `summary.json`, `ledger_view.json`, and one
`acceptance.json` plus `criteria_table.md` for **every capability declared in
the spec**. Object filenames contain only hashes, keeping capability names
out of path-based submission filters. The original bytes are retained.
No normalization, templating or regrading is applied during restoration.

Manifest hashes establish integrity relative to the reviewed manifest. They
are not signatures or independent proof that an operator actually ran a
service. Review the source commit, collection provenance and observations
before accepting a new archive. Old snapshots establish historical replay
only; a matching spec hash is not a claim of current deployment freshness.

## Collect and archive real observations

On the host with the actual configured service and test environment:

```bash
python -m tools.evidence_collection.cli collect \
  --spec config/evidence_collection/spec.json \
  --base-url "$EVIDENCE_BASE_URL"
python -m tools.evidence_collection.cli verify
python -m tools.evidence_collection.cli acceptance
python -m tools.evidence_collection.cli archive \
  --source-commit "$ACTUAL_COLLECTED_SOURCE_COMMIT" \
  --out data/evidence_collection/snapshot
```

`ACTUAL_COLLECTED_SOURCE_COMMIT` must be the full 40-character commit of the
source actually observed, not a guessed value or the commit of a later report.
The archive command requires existing consistent evidence and refuses an
existing output directory; use a new staging directory for a replacement and
review its manifest diff before replacing the committed archive. Archive and
submit all listed objects together. Archive creation can preserve a genuine
failed observation, but does not bypass the separate C1–C7 acceptance gate.

If the service cannot be reached, the collector records that fact. Do not run
against a stub server, use unit-test fixtures, invent responses, or replace a
missing snapshot with an offline run to make production acceptance pass.
Do not change the frozen baseline, calibration labels or tolerances to hide
missing evidence. A fresh real collection may legitimately fail the existing
acceptance criteria; those failures require separate investigation.

## Offline CI / recovery

```bash
python -m tools.evidence_collection.cli restore
python -m tools.evidence_collection.cli verify
python -m tools.evidence_collection.cli acceptance
python -m pytest -q tests/evidence_collection
```

Restore validates exact inventory, safe paths, object sizes and byte hashes,
then verifies the reconstituted snapshot before replacing the runtime
directory. Verification checks the spec fingerprint, full capability set,
acceptance self-digests, grade replay, declared source metadata, summary and
ledger consistency, reconstructed tables, and stored probe responses and
criteria. It never treats an empty capability set as a successful verification.

Acceptance first checks these same inputs. An alternate, unchecked ledger
view cannot replace the verified one. The existing C1–C7 rules, baseline and
tolerances then apply unchanged.

Missing or invalid archives return a nonzero exit status and a structured
`restore.json`; failed verification emits `verify.json`; acceptance emits
`acceptance_checks.json`. CI uploads the complete restored bundle and archive,
including failure diagnostics, even when a preceding check fails. There is no
fallback that manufactures missing evidence.

## Known recovery gap

At the repair base `e4f0c8f64cedc4499d797ef9bb0e52b9f361c4f1`, the repository has
no complete execution snapshot. The historical remediation ledger cites
`643d41e57`, but that source object and its complete bundle could not be
retrieved from the remote repository. No replacement observations are included
in this change. Until the deployment host supplies its genuine original
bundle or a new accepted collection, the execution-evidence CI job must remain
blocked with `ARCHIVE_UNAVAILABLE`; passing self-tests alone does not close
that gap.
