# Dispatch a reviewed research work package

The adapter uses the established MissionCreate route, tenant advisory lock,
token-scoped claim, frozen acceptance and approval workflow. No server schema,
repository allowlist, role or approval changes.

Obtain independent, current main SHA observations and a scoped Hub receipt.
Keep both under the appropriate access controls. The trusted operator supplies
a target binding, three or more concrete problems, baseline, gap, mandatory
metrics and budget. Metric names must be unique. Use finite numeric targets and
finite non-negative numeric tolerances. See tests/github_exchange/dispatch_public_admission.json.
The project must match the repository's bare name and exist in the factory
workspace. V1 rejects unresolved work-package dependencies. Only submit trusted,
reviewed files. Verify the sources and worker settings before submission.

    PYTHONPATH=backend python -m github_exchange.dispatch_reuse \
      request.json receipt.json heads.json admission.json

For submission, append `--apply --api-base https://YOUR-FACTORY/api/v1`.
Supply an authorized ENGINEER, MANAGER or ADMIN bearer via TENSOR_MISSION_TOKEN
in the protected environment. The CLI never claims, executes or approves work.
The operator controls the trusted API origin. The request pins the base SHA.
The exchange ID supplies a stable task key. The server freezes all original
statements, metrics and digests of the receipt, work package and admission.
Replay identical inputs after an uncertain response. A changed package on
the same key requires conflict review. A successful POST can outlive a failed
readback. The client checks the persisted mission before emitting its receipt.
The goal carries the allowed paths for the worker. A production worker must
enforce write scope and verify its checkout independently.

## Repeat the integration run

Use an isolated Python 3.12 environment with requirements-factory-dev.txt,
SciPy and CPU PyTorch 2.6.0. Use a TensorDEM checkout at
e60c638e3583fef10b1d39419dc4847612b06aee with src/tensordem and
benchmarks/DEM-ICE-FLOE-ARCHIMEDES-DRAFT. The replay uses the existing public
reference snapshot. A deployment must refresh its observations.

    export PYTHONPATH=.:backend:tests
    python -m unittest discover -s tests/github_exchange -p 'test*reuse*.py' -v
    python tests/github_exchange/run_dispatch_postgres.py /path/to/TensorDEM evidence

This creates an isolated TCP PostgreSQL database and calls the FastAPI app
in-process with separate roles. Checks cover authorization, replay, conflict,
exclusive claim, heartbeat and frozen criteria. The runner stages Git source
and case inputs into an empty scratch tree, runs the upstream benchmark,
generates both plots from the fresh result, recomputes errors against the
frozen metrics and asks for acceptance. It verifies that changed criteria,
missing artifacts and reuse of a released lease are rejected with 409, 422
and 403 respectively. It checks the report ID, attempt,
pending approval, server artifact audit and result. CI archives only public
outputs. The upstream case hardcodes its historical benchmark ID 31811.
The dispatch, attempt and report IDs in local_dispatch_run.json belong to
a temporary database. The optional memory hook was unavailable locally.
No production job or human approval is recorded. This benchmark covers a
single component. Broader domain validation remains separate.
