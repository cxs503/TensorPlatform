# Tensor Vision 2.0 — Research Roadmap / 研究路线图

Status: proposed gates; no task dispatch or compute budget approval. [Vision](VISION.md) · [Principles](PRINCIPLES.md) · [Theory](WORLD_MODEL_THEORY.md)

## Priority clarification: recursive holistic cognition

TV2-03 and TV2-04 are the central research gates. TV2-02 is a method-comparison work package that supports them, not a prerequisite definition of cognition. Keep the existing TV2 identifiers and evidence ladder. Negative prediction results do not by themselves falsify recursive cognition; positive prediction results do not establish it. Likewise, good grouping alone does not establish recursive composition.

## Work packages and exit gates

| Stage | Owner / reuse | Required experiment and exit evidence |
|---|---|---|
| TV2-01 observation baseline | Model research + TensorData, TensorPhysics, solver repos | Cylinder-flow first; group geometry, conditions, fields, force, time, text and permitted intervention by source episode. Immutable split and provenance, verified numerical references and train-only transforms. Separate genuinely missing from masked data. |
| TV2-02 alternative learning mechanisms (H1/H2/H4) | Model research + TensorBench | Compare existing mask/future-only predictors, contrastive association, competitive grouping, generative reconstruction, temporal consistency and abstract/relational variants. Match capacity, target exposure and compute or document mismatch. Measure both prediction and whole/relationship quality. Retain matched specialists and untrained controls. |
| TV2-03 autonomous whole formation (H1) | Model research + knowledge governance | Separate supplied event grouping from inferred events. Blind membership/boundaries/identity and null association, unknown counts, shuffled and oracle controls; adversarial decoys, independent events with shared context, measure grouping quality and failure modes. |
| TV2-04 recursive organization (H2) | Model research + TensorKnowledge | Hold out unseen compositions of previously encountered wholes and relations; compare flat, shuffled relation, disabled recursion and recursive candidates under matched budgets. Test relations as wholes, overlap, revision from new observations, provenance, contradictions and composition accuracy. |
| TV2-05 continual pretraining (H3) | Model research + TensorData / platform model lifecycle | Keep pure model and pretrained-language-model-assisted arms; inherit archived checkpoints through five or more proposed stages, record dataset and model hashes, replay, baseline and parent pointers. Report new-task gains, old-task forgetting, transfer, costs and rollback; no automatic promotion. |
| TV2-06 observation extension and active sampling (H4/H5) | Model research + TensorPhysics and specialist solvers | Introduce a new observation type and a second physics family; compare frozen/scratch/adapted models and uniform vs active acquisition. Demonstrate holdout benefit under approved budget; test rejection and uncertainty. |
| TV2-07 scientific feedback (H6) | TensorPhysics + solvers + TensorBench | Back-couple learned candidates to original solver or experiment, verify numerical/physical tolerances, independent references, conservation and complete cost against strongest traditional method. Use permitted application preview only; engineering release remains separate. |
| TV2-08 ecosystem generality | TensorPlatform, discovery/catalog layer and domain owners | Reuse agent mission, permission, evidence and lifecycle contracts in science and a materially different domain. No domain formulas in platform core; independently demonstrate authorized execution and quality evaluation. |

Stages may overlap; dependencies and approvals still apply. Thresholds (minimum gain, forgetting budget, uncertainty, tolerance, cost, resource caps), seeds, splits and statistical plan must be frozen by experiment owner and independent reviewer **before** each confirmation run; no retrospective relaxation. For small CPU experiments report individual event groups and uncertainty, not inflated sample counts; larger runs require separate budget. No mock result may count as scientific acceptance.

## RHC experimental sequence (subgates, not a parallel program)

- RWE-H01 masking; H02 contrast; H03 autonomous grouping; H04 spatiotemporal identity; H05 abstraction/compression: TV2-02/03.
- RWE-H06 recursive relations and novel compositions: TV2-04, with direct role of relation-as-whole and hierarchy/overlap controls.
- RWE-H07 intervention: TV2-06; H08 mechanism combination: TV2-02/03/04 with matched specialist baselines and measured cost; H09 continual evolution: TV2-05, revise and preserve old wholes/relations.
- All H01–H09 arms are optional research alternatives, not required sequential implementation. Model research retains the detailed private protocols, training archives and results. Before any confirmation, agree on independently scored whole formation, relation identification, novel composition, revision and retention targets; predefine thresholds and grouping unit to avoid inflated counts. Do not replace existing domain acceptance gates.

## Baseline and advancement rules

- This public roadmap records no private training results, datasets, artifact identifiers or unpublished quantitative findings. It claims no successful completion of TV2-01–08. Existing domain work must be mapped by its actual maintainers to these gates, with authorized evidence links and unresolved gaps, rather than restarted or relabelled.
- Compare against strong task-specific and classical methods; do not discard a baseline that wins. Separate predictive reconstruction, latent semantics, intervention validity, transfer, solver imitation, numerical verification and physical validation.
- Hold out complete source episodes/trajectories/geometries and all derived views together. Freeze candidate weights, predictions and hashes before test-label release. Keep train/dev/test and prior consumed test sets distinct. Report every failure and rejection; retain counterevidence.
- Advance from E0 to E1/E2/E3/E4 only on the applicable evidence ladder. If a hypothesis fails, narrow it, repeat under a new preregistered test, or close the route. No model promotion merely because training ran.
- Preserve existing mission scheduling, data rights, knowledge claim/evidence/provenance/review, capability registry and benchmark mechanisms. New adapters only for demonstrated gaps. Each work package identifies owner, code and artifact revision, commands, environment, metrics, cost, independent review, decision and next gate.

## Governance & synchronization

The existing architecture URL remains stable. Repositories already referencing it inherit the new strategic entry point without duplicating text. Repositories without a direct reference may add a short link after reviewing local charter constraints; do not replace local roadmaps or change domain ownership. Update the roadmap only when reviewed evidence or a new hypothesis warrants it. Track actual adoption through GitHub PRs, not inferred merges or claimed CI passes.
