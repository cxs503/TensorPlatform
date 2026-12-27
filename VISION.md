# Tensor Vision 2.0 | Tensor 生态愿景

**Status / 状态:** Proposed strategic direction for maintainer approval, 2026-12-27. Effective upon approved merge; not a declaration of implemented capability.

## North star / 长期愿景

**Build open, domain-neutral infrastructure through which intelligence can observe, understand, explore and improve the world continuously, with verifiable outcomes.**

**构建开放、领域无关、可持续演化的智能基础设施，使智能能够认识世界、探索世界、创造能力，并经独立证据检验不断发展。**

Tensor retains its AI-era infrastructure mission: agents discover and compose capabilities, build missing tools, coordinate complex work, evaluate outcomes and preserve knowledge. Science and engineering are the first rigorous proving grounds, not the outer boundary. Creative work, education, humanities and other domains retain their own methods and evaluators.

## World learning / 世界认知

Text, images, audio, video, geometry, equations, fields, tensors, graphs, time series, programs, actions, experimental and numerical records, and derived knowledge are different forms of observation. This is an extensible research framing, not a claim that all data types are currently supported or that all sources are equally trustworthy.

A label is an observation occupying a target role rather than an intrinsically different kind of data. In the conditional prediction formulation, supervised learning fixes the label as the prediction target; autoregression fixes a causal ordering; within-modality and cross-modality masks differ in selection rather than in their abstract prediction objective. We aspire to learn relationships across arbitrary available observation subsets rather than fixing tasks in advance.

我们研究从观测关系中自主形成事件整体、概念与规律；将已形成的知识作为更高层次观测，递归组织、组合和修正；继承已有模型，在新经验中积累认知。上述自主形成、递归组织、持续认知增益是待证伪的研究假设。关联不等于因果，模型输出不等于科学真理。

## The scientific intelligence loop / 科学智能闭环

```text
Question / goal -> authorized agents -> experiment / numerical solver
 -> governed observations and provenance -> world-model learning
 -> prediction / hypothesis / proposed tool improvement
 -> independent physical and engineering evaluation
 -> governed knowledge + approved model/tool release -> next question
```

Negative results and failures also feed this loop. Model-based proposals do not replace validation or authorization. The loop may be iterative or concurrent; it is not a mandate to build identical stacks in every repository.

## Ownership and authority

This repository already hosts the [ecosystem architecture and boundary contract](docs/architecture/TENSOR_ECOSYSTEM_AI_ERA_VISION.md). Vision 2.0 is the strategic entry point; that existing document remains the detailed ownership contract and stable compatibility link. The four companion documents are maintained only here, not forked into domain repositories:

- [PRINCIPLES.md](PRINCIPLES.md): durable principles, epistemic status and governance.
- [WORLD_MODEL_THEORY.md](WORLD_MODEL_THEORY.md): mathematical research framing, limitations and prior work.
- [RESEARCH_ROADMAP.md](RESEARCH_ROADMAP.md): falsifiable experiments and exit gates.

TensorPlatform remains the general agent harness, policy and shared lifecycle infrastructure. TensorPhysics owns scientific workflow and acceptance; specialist solvers own their numerical methods; geometry, data governance, knowledge governance, evidence/benchmarking, model research, visualization and application systems retain their existing domain responsibilities. Capability discovery is not a second authority for scientific truth. No responsibility, repository visibility, license, budget or release authorization changes by this vision.

The accountable maintainer approves strategic changes through PRs. Other repositories link here or the stable architecture document, and maintain only their local scope, integration and evidence. Existing project charters, security and contribution policies remain in force. Resolve conflicts explicitly before changing contracts.

## Success

Measure durable verified capability, learning and transfer efficiency, physical correctness and calibration, reproducible independent evidence, effective total cost, recovery, knowledge reuse, and domain-neutral composability—not parameter count, modality count, PR volume or agent count. Universal cognition, general autonomous discovery and deployment readiness are aspirations, not achievements.
