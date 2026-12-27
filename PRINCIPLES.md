# Tensor Vision 2.0 — Principles / 基本思想

Status: proposed research and engineering principles, 2026-12-27. [Vision](VISION.md) · [Theory](WORLD_MODEL_THEORY.md) · [Roadmap](RESEARCH_ROADMAP.md)

| ID | Principle | Meaning | Epistemic status |
|---|---|---|---|
| P01 | 世界统一性 / world unity | Tasks and modalities are descriptions chosen by observers; do not make them an absolute boundary of knowledge. | Research framing |
| P02 | 观测角色等价性 / observational role equivalence | Inputs, outputs and labels can be assigned conditioning or target roles. This does not imply equal information, noise, dimensions, access or causal status. | Formal modeling choice |
| P03 | 预测统一性 / prediction unity | Same-modality, cross-modality, spatial and temporal prediction share a conditional-inference form. | Mathematical framing, not performance evidence |
| P04 | 事件整体性 / event formation | Learn event boundaries and shared latent factors from heterogeneous observations without requiring event labels at inference. | Hypothesis H1 |
| P05 | 知识递归性 / recursive knowledge | Inferred events/relations may become higher-level observations; provenance, uncertainty and counterevidence must persist. | Hypothesis H2 |
| P06 | 认知持续性 / continual cognition | New experience should yield transferable gains while retaining old knowledge within a measured forgetting budget. | Hypothesis H3 |
| P07 | 任务派生性 / task derivation | Define tasks by available observations, desired targets and context; new tasks should not always require new models. | Hypothesis H4 |
| P08 | 真实性 / reality grounding | Test predictions against independent references, numerical convergence, experiments and applicable domain constraints; retain failed results. | Required operating principle |
| P09 | 主动探索性 / active exploration | Agents may propose informative new measurements, simulations and hypotheses, subject to permission, cost and falsification. | Hypothesis H5 + policy constraint |
| P10 | 生态共演性 / ecosystem co-evolution | Agents, tools, solvers, data, knowledge and models may improve each other through reviewed evidence. | Strategic goal H6 |

## Evidence ladder (never conflate)

- **E0 proposal:** design, hypothesis, theory or roadmap; no empirical claim.
- **E1 implementation:** inspectable code, immutable revision and executable path.
- **E2 reproduced:** recorded commands, inputs, environment, seeds, failure records and reproducible results.
- **E3 independent validation:** independent adjudication against preregistered metrics, uncontaminated event-level holdouts, strong baselines and uncertainty; scope explicitly limited.
- **E4 application acceptance:** relevant physical/engineering checks, risk and permission gates, operational acceptance and accountable approval.

A formal identity is not E2; a merged PR and a green CI are not E3/E4. A failed test is evidence about a bounded hypothesis, not grounds to hide it. Record in existing knowledge/evidence contracts: claim, evidence, provenance, independent review, status, applicability, counterexamples and next gate. Model confidence is not evidence by itself.

## Governance

Preserve existing [contribution policy](docs/governance/AGENT_CONTRIBUTION_POLICY.md), [license governance](docs/governance/LICENSE_GOVERNANCE.md) and [architecture contract](docs/architecture/TENSOR_ECOSYSTEM_AI_ERA_VISION.md). Use existing data/catalog/knowledge/benchmark contracts rather than introducing a second source of truth. Private observations, weights, credentials and unpublished evidence stay within their authorization boundary. No automatic approval, task dispatch, training on unapproved assets or deployment follows from adoption of these principles.
