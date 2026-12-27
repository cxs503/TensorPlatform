# Tensor Vision 2.0 — World Model Theory / 递归整体认知

Status: research formulation, not a proven universal learning theorem. [Vision](VISION.md) · [Principles](PRINCIPLES.md) · [Roadmap](RESEARCH_ROADMAP.md)

## 0. Research object: recursive holistic cognition (RHC)

The objective is learning *wholes and relationships that can become wholes*, rather than optimizing a particular prediction objective. RHC is a working research name, not a claim of originality or an established cognitive theory.

Let \(O\) denote observations and \(\mathcal H_k\) a collection of candidate whole representations at an association step \(k\). A whole may include a latent representation, member references, context, identity, uncertainty and provenance. An illustrative factorization is

$\mathcal H_0 = F_\theta(O,c),\qquad
R_k = A_\theta(\mathcal H_k,O,c),$

$\mathcal H_{k+1} = U_\theta(\mathcal H_k,R_k,O,c).$

\(F\) proposes wholes, \(A\) proposes typed relationships (possibly higher-arity, not only pairs), and \(U\) may reify relations as candidate wholes, compose members, retain existing ones, split, revise or reject hypotheses. These are conceptual operators, not a required network or sequential execution recipe. The observed data remain grounded; latent claims and derived summaries do not become independent evidence. \(k\) describes an association step, not a mandatory semantic hierarchy. Overlap, cycles in relational graphs, alternative explanations and non-hierarchical relationships are allowed; provenance dependencies must remain auditable. No fixed maximum semantic depth or modality list is prescribed, but finite computation and stopping gates are required in every experiment.

Operational criteria: independently measure inferred membership/identity and boundaries, distinguish true and unrelated relations (including null), demonstrate generalization to unseen compositions with intact-vs-disabled recursion, and revise incorrect wholes using new information without unnecessary damage to correct ones. Test for degenerate solutions (one whole for everything, singleton for every observation, shortcut IDs, duplicated observations, latent collapse, arbitrary hierarchy and excessive proliferation). A recursion loop or explicit graph alone is not evidence. The truth used to score these claims is kept from candidate inference, and any labels used for training must be declared. No unique correct unsupervised decomposition is assumed in ambiguous settings; score alternative hypotheses/calibration or use independent physical criteria.

## 1. Observations and conditional prediction (one family of methods)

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

## 2a. Alternative learning mechanisms and what they can establish

| Candidate mechanism | Intended role | Essential control or limitation |
|---|---|---|
| Masked / unmasked conditional prediction | Recover properties of a whole from partial evidence; anticipate change | Match target exposure, distribution and compute; good prediction can coexist with poor grouping |
| Contrastive association | Same/different whole or relation; discriminability | Explicit sampling assumptions, hard negatives, false negatives and identity shortcuts; no oracle pairs unless separately labeled |
| Generative reconstruction | Explain observed parts using candidate wholes | Compare flat decoder and permutation/overlap controls; reconstruction need not identify causal factors |
| Clustering / competitive binding | Infer membership, unknowns and candidate count | One-cluster/singleton, fixed-count and oracle controls; avoid assuming true partitions during inference |
| Temporal coherence, invariance and equivariance | Preserve identity across transformations while retaining meaningful state changes | Time-shuffled and decoy controls; test changed state separately from identity |
| Information compression / abstraction | Transfer shared structure across different wholes | Match distortion and model-description/representation budget; verify on unseen combinations, avoid trivial compression |
| Relational and compositional learning | Reify relations and combine wholes into new wholes | Flat capacity/compute-matched, shuffled relation and disabled-recursion controls; no fixed hierarchy as hidden ground truth |
| Controlled interventions / causal modeling | Distinguish association from causal effect where identifiable | Randomized or otherwise justified interventions, confounding controls and independent effect reference |
| Active and continual learning | Select new observations, repair prior beliefs and retain usable knowledge | Equal acquisition budget, fresh held-out episodes and historical regression; rollback on failed gates |

A multi-objective candidate can optimize one or several of these objectives; weights, schedule, gradient conflict and compute accounting are empirical decisions. A summed loss is not necessarily a valid joint optimization. Separate shared representations, heads, schedule or selective update mechanisms may outperform joint training. Do not infer a scientific mechanism from gradient cosine alone.

## 3. Testable research hypotheses

- **H1 event formation:** learn latent whole membership/boundaries, identity and shared factors from incomplete observations, without ground-truth event IDs as inference inputs. Evaluate on sealed event boundaries or intervention correspondence; distinguish given event grouping from autonomous discovery. Compare modality-only, shuffled pairing, fixed pooling, explicit event labels (oracle) and object/event alternatives. Control for temporal, geometry and metadata shortcuts.
- **H2 recursive knowledge:** let inferred whole variables \(Z^{(1)}\) be inputs to inferred relations or higher-level events \(Z^{(2)},\ldots\). Keep typed provenance, uncertainty, counterevidence; reify relationships as candidates, allow overlapping compositions, compare flat capacity-matched, shuffled-relation and disabled-recursion models on unseen compositions. A deep network alone is not proof of structured knowledge.
- **H3 continual evolution:** initialize from archived parent \(\theta_k\), train on new authorized observations to form candidate \(\theta_{k+1}\), compare against scratch, frozen, sequential without retention, rehearsal and joint-training oracle with equal reporting of compute and old data exposure. Track forward/backward transfer, old-task forgetting, new-task gains, calibration and immutable checkpoint lineage. Failure blocks promotion and permits rollback. Updating weights is not proof of accumulation.
- **H4 general tasks/new observations:** evaluate arbitrary held-out masks and new observation adapters; compare fixed-task predictors and matched multimodal mask baselines. No claim of all possible data support. Explicitly preserve informative null/unknown predictions and reject out-of-domain requests.
- **H5 active exploration:** pick additional observations or solver experiments using uncertainty/value of information under a frozen budget and compare uniform/space-filling sampling. Check calibration and confounding; seek causal evidence via controlled interventions where permitted.
- **H6 scientific feedback:** compare model-assisted warm starts, designs or hypothesis selection to strong conventional alternatives under identical physical tolerances; include data generation, training, validation, rejected predictions, fallback and re-solve costs. Preserve independent solver/experiment acceptance.

## 4. Relation to prior research and boundaries

General conditional prediction, masked modeling and autoregression are established ideas, not claims of Tensor originality. Relevant references: [4M](https://arxiv.org/abs/2312.06647) (multimodal masked prediction), [I-JEPA](https://arxiv.org/abs/2301.08243) (latent prediction), [Poseidon](https://arxiv.org/abs/2405.19101) (PDE foundation model). They motivate matched baselines, not an assertion that Tensor surpasses them. Related methods also include [Slot Attention](https://arxiv.org/abs/2006.15055) (object-centric iterative binding) and [Contrastive Learning of Structured World Models](https://arxiv.org/abs/1911.12247) (object/relational representations by contrastive learning). Survey recursive composition, continual learning, event/object-centric models and arbitrary-conditional generation before any novelty claim. The potential contribution is the jointly tested event/recursive/continual/scientific-loop mechanism and its measured advantages, if any.

Physical observations are first proving grounds because quantitative field/force errors, conservation, grid sensitivity and independent references can constrain claims. Simulated observations inherit solver assumptions/errors; held-out simulation imitation is not experimental validation. Never infer causation, mechanism, engineering readiness or general intelligence from reconstruction alone.
