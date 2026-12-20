# Independent Mission integration replay · 2026-12-20

This evidence branch records a local combination of #1512 (bdbd81d0), the exchange changes in #1511 (2d190f55), and the PostgreSQL dispatch test in #1506 (8a1b2058). The tree parent is #1512. The combined sources were exercised in a separate temporary checkout. This is a scoped integration run. No production changes or approvals were made.

## Verification

The selected test_dispatch_reuse, test_reuse_preflight and test_verification_tracking suites passed 26 tests with 21 subtests. The tests ran with pytest --noconftest. Real local Git and SQLite were used. The resident-binding runner compiled the pinned API Git object under a Mission lease, then assigned the blob verification to a separate principal. Both reports remained pending. A fresh PostgreSQL and ASGI factory ran the TensorDEM benchmark with 10,000 steps. A pending report returned 404 for capability credit. The first local attempt omitted a transitive import in the sparse checkout. After restoring the pinned source dependencies it ran to completion.

To reproduce, use the #1512 revision and the dependencies in its reuse-preflight workflow. Overlay the three files in #1511 and tests/github_exchange/run_dispatch_postgres.py from #1506. Use a separate TensorDEM checkout at e60c638e3583fef10b1d39419dc4847612b06aee. With PYTHONPATH set to .:backend:tests run these commands from the Platform root.

```sh
python -m pytest --noconftest -q tests/github_exchange/test_dispatch_reuse.py tests/github_exchange/test_reuse_preflight.py tests/github_exchange/test_verification_tracking.py
python tests/github_exchange/run_resident_binding.py . output/resident.json
python tests/github_exchange/run_dispatch_postgres.py ../TensorDEM output
```

The recorded [Actions artifact](https://github.com/cxs503/TensorPlatform/actions/runs/50583659201/artifacts/17349300430) comes from the #1512 test merge. Run `python -I compare.py /path/to/dispatch-evidence.zip` from this directory. The script checks the original ZIP digest and both raw result digests before comparing fields. Run identities differ. Only the combined local runner adds the pending capability check. The values and traces match apart from generation time and runtime. Both figures and the verdict match byte for byte. The local head and hosted test merge pins are checked separately.

This is the public floating-disk hydrostatic test. It provides no validation of icebreaking resistance or fracture. The 5% gate is unchanged. Codex prepared the replay for cxs503 review.
