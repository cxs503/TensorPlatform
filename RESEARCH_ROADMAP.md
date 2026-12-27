# Tensor Vision 2.0 — Research Roadmap / 研究路线图

Status: proposed gates; no task dispatch or compute budget approval. [Vision](VISION.md) · [Principles](PRINCIPLES.md) · [Theory](WORLD_MODEL_THEORY.md)

## Work packages and exit gates

| Stage | Owner / reuse | Required experiment and exit evidence |
|---|---|---|
| TV2-01 observation baseline | Model research + TensorData, TensorPhysics, solver repos | Cylinder-flow first; group geometry, conditions, fields, force, time, text and permitted intervention by source episode. Immutable split and provenance, verified numerical references and train-only transforms. Separate genuinely missing from masked data. |
| TV2-02 unified prediction (H4) | Model research + TensorBench | Compare fixed label/future-only, same-modality, cross-modal, arbitrary-mask and capacity-matched 4M/latent-prediction style baselines; equal target supervision and compute or document mismatch. Test unseen masks, paraphrases, geometry and parameter combinations; report paired errors, calibration and worst group. |
| TV2-03 event formation (H1) | Model research + knowledge governance | Separate supplied event grouping from inferred events. Blind event membership/boundary, shuffled and oracle controls, measure grouping quality, downstream transfer and failure under decoys. |
| TV2-04 recursive organization (H2) | Model research + TensorKnowledge | Hold out unseen compositions of previously encountered events, compare flat, shuffled hierarchy and structured candidates under matched budgets. Test representation reuse, provenance, contradictions and composition accuracy. |
| TV2-05 continual pretraining (H3) | Model research + TensorData / platform model lifecycle | Keep pure model and pretrained-language-model-assisted arms; inherit archived checkpoints through five or more proposed stages, record dataset and model hashes, replay, baseline and parent pointers. Report new-task gains, old-task forgetting, transfer, costs and rollback; no automatic promotion. |
| TV2-06 observation extension and active sampling (H4/H5) | Model research + TensorPhysics and specialist solvers | Introduce a new observation type and a second physics family; compare frozen/scratch/adapted models and uniform vs active acquisition. Demonstrate holdout benefit under approved budget; test rejection and uncertainty. |
| TV2-07 scientific feedback (H6) | TensorPhysics + solvers + TensorBench | Back-couple learned candidates to original solver or experiment, verify numerical/physical tolerances, independent references, conservation and complete cost against strongest traditional method. Use permitted application preview only; engineering release remains separate. |
| TV2-08 ecosystem generality | TensorPlatform, discovery/catalog layer and domain owners | Reuse agent mission, permission, evidence and lifecycle contracts in science and a materially different domain. No domain formulas in platform core; independently demonstrate authorized execution and quality evaluation. |

Stages may overlap; dependencies and approvals still apply. Thresholds (minimum gain, forgetting budget, uncertainty, tolerance, cost, resource caps), seeds, splits and statistical plan must be frozen by experiment owner and independent reviewer **before** each confirmation run; no retrospective relaxation. For small CPU experiments report individual event groups and uncertainty, not inflated sample counts; larger runs require separate budget. No mock result may count as scientific acceptance.

## Baseline and advancement rules

- This public roadmap records no private training results, datasets, artifact identifiers or unpublished quantitative findings. It claims no successful completion of TV2-01–08. Existing domain work must be mapped by its actual maintainers to these gates, with authorized evidence links and unresolved gaps, rather than restarted or relabelled.
- Compare against strong task-specific and classical methods; do not discard a baseline that wins. Separate predictive reconstruction, latent semantics, intervention validity, transfer, solver imitation, numerical verification and physical validation.
- Hold out complete source episodes/trajectories/geometries and all derived views together. Freeze candidate weights, predictions and hashes before test-label release. Keep train/dev/test and prior consumed test sets distinct. Report every failure and rejection; retain counterevidence.
- Advance from E0 to E1/E2/E3/E4 only on the applicable evidence ladder. If a hypothesis fails, narrow it, repeat under a new preregistered test, or close the route. No model promotion merely because training ran.
- Preserve existing mission scheduling, data rights, knowledge claim/evidence/provenance/review, capability registry and benchmark mechanisms. New adapters only for demonstrated gaps. Each work package identifies owner, code and artifact revision, commands, environment, metrics, cost, independent review, decision and next gate.

## Governance & synchronization

The existing architecture URL remains stable. Repositories already referencing it inherit the new strategic entry point without duplicating text. Repositories without a direct reference may add a short link after reviewing local charter constraints; do not replace local roadmaps or change domain ownership. Update the roadmap only when reviewed evidence or a new hypothesis warrants it. Track actual adoption through GitHub PRs, not inferred merges or claimed CI passes.
