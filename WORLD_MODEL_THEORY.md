# Tensor Vision 2.0 — World Model Theory / 统一观测关联学习

Status: research formulation, not a proven universal learning theorem. [Vision](VISION.md) · [Principles](PRINCIPLES.md) · [Roadmap](RESEARCH_ROADMAP.md)

## 1. Observations and conditional prediction

Represent a candidate episode by indexed records \(O=\{(i,o_i,m_i)\}_{i\in I}\), with metadata \(m_i\) including modality, units, coordinates, time, provenance, validity and uncertainty. \(I\) is not a fixed list of required modalities. Equations, labels and derived summaries can participate as representations; validity and rights are still typed. Missing data are not automatically negative labels. Context \(c\) may include known conditions and interventions.

Sample disjoint conditioning and target sets \(S,T\subseteq I\), \(S\cap T=\varnothing\), \(T\ne\varnothing\), from a mask distribution \(q\). A model estimates a joint conditional distribution

$$p_\theta(O_T\mid O_S,S,T,c).$$

A general conditional objective is

$$\mathcal L_{\rm pred}=\mathbb E_{O,c,(S,T)\sim q}[-\log p_\theta(O_T\mid O_S,S,T,c)].$$

For heterogeneous targets use normalized per-type proper likelihoods or calibrated prediction losses with preregistered weights; deterministic MSE corresponds to a fixed-variance Gaussian assumption, not an arbitrary likelihood. Latent predictive objectives need separate collapse-prevention and decoding/evaluation checks. A shared objective does not require one tokenizer, identical loss scale, one decoder, or a single architecture. Factorized heads need not represent the full joint distribution. Mask probabilities, effective target counts and modality balancing are experimental variables.

## 2. Existing predictive paradigms as constrained instances

| Paradigm | Conditioning \(S\) | Target \(T\) / additional restriction |
|---|---|---|
| Supervised classification/regression | features x | label y only; prescribed labeled pairs and likelihood |
| Autoregressive sequence training | positions before t | token at t; fixed causal order and token likelihood |
| Masked language/image modeling | unmasked observed tokens/patches | randomized held-out tokens/patches |
| Cross-modal prediction | available source modalities | designated target modality; no mathematical distinction from within-modality hiding |
| Forecasting | observed past | future, with no future-derived features |
| Learned physical forward map / neural operator | geometry, initial and boundary conditions, parameters | solution field or observable |
| Learned inverse map / data assimilation | measurements and known conditions | latent parameters/state with posterior uncertainty or regularization |
| Semi-supervised prediction | observed features and eligible context | labeled targets where present, separate unlabeled objective where appropriate |

Supervised learning is a special case **of this conditional predictive formulation** when q places all probability on conditioning on x and predicting y; this is not a claim that all existing training algorithms reduce exactly to masking. Traditional numerical solvers solve equations and need not be learning systems. An inverse problem may be nonidentifiable. Unpaired data do not magically identify cross-modal relationships: overlapping events, common causes, shared anchors or other explicit assumptions may be necessary. No fixed image/text anchor is a design goal, not the absence of statistical alignment.

Contrastive learning adds similarity/discrimination; RL adds actions, rewards and policy/value objectives; causal learning needs intervention or identification assumptions; clustering adds latent structure; active and continual learning add acquisition, memory and update policies. Conditional prediction can contribute to these, but does not prove equivalence or sufficiency. In particular \(p(Y\mid A=a)\) is not generally \(p(Y\mid do(A=a))\).

## 3. Testable research hypotheses

- **H1 event formation:** learn latent event membership/boundaries and shared factors from incomplete observations, without ground-truth event IDs as inference inputs. Evaluate on sealed event boundaries or intervention correspondence; distinguish given event grouping from autonomous discovery. Compare modality-only, shuffled pairing, fixed pooling, explicit event labels (oracle) and object/event alternatives. Control for temporal, geometry and metadata shortcuts.
- **H2 recursive knowledge:** let inferred event variables \(Z^{(1)}\) be inputs to inferred relations or higher-level events \(Z^{(2)},\ldots\). Keep typed provenance, uncertainty, counterevidence; compare flat capacity-matched and shuffled-hierarchy models on unseen event compositions. A deep network alone is not proof of structured knowledge.
- **H3 continual evolution:** initialize from archived parent \(\theta_k\), train on new authorized observations to form candidate \(\theta_{k+1}\), compare against scratch, frozen, sequential without retention, rehearsal and joint-training oracle with equal reporting of compute and old data exposure. Track forward/backward transfer, old-task forgetting, new-task gains, calibration and immutable checkpoint lineage. Failure blocks promotion and permits rollback. Updating weights is not proof of accumulation.
- **H4 general tasks/new observations:** evaluate arbitrary held-out masks and new observation adapters; compare fixed-task predictors and matched multimodal mask baselines. No claim of all possible data support. Explicitly preserve informative null/unknown predictions and reject out-of-domain requests.
- **H5 active exploration:** pick additional observations or solver experiments using uncertainty/value of information under a frozen budget and compare uniform/space-filling sampling. Check calibration and confounding; seek causal evidence via controlled interventions where permitted.
- **H6 scientific feedback:** compare model-assisted warm starts, designs or hypothesis selection to strong conventional alternatives under identical physical tolerances; include data generation, training, validation, rejected predictions, fallback and re-solve costs. Preserve independent solver/experiment acceptance.

## 4. Relation to prior research and boundaries

General conditional prediction, masked modeling and autoregression are established ideas, not claims of Tensor originality. Relevant references: [4M](https://arxiv.org/abs/2312.06647) (multimodal masked prediction), [I-JEPA](https://arxiv.org/abs/2301.08243) (latent prediction), [Poseidon](https://arxiv.org/abs/2405.19101) (PDE foundation model). They motivate matched baselines, not an assertion that Tensor surpasses them. Survey continual learning, event/object-centric models and arbitrary-conditional generation before any novelty claim. The potential contribution is the jointly tested event/recursive/continual/scientific-loop mechanism and its measured advantages, if any.

Physical observations are first proving grounds because quantitative field/force errors, conservation, grid sensitivity and independent references can constrain claims. Simulated observations inherit solver assumptions/errors; held-out simulation imitation is not experimental validation. Never infer causation, mechanism, engineering readiness or general intelligence from reconstruction alone.
