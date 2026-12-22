"""m34564 — TensorPlatform mission-lifecycle state machine (LSM) formalisation.

Formal verification of the task-lifecycle state machine:
  * explicit state-transition table (derived from the contract SSOT + code provenance)
  * BFS model checking: deadlock-freedom, illegal-transition interception,
    budget-exhaustion safe termination
  * minimal counterexample generation for injected violations

Zero domain semantics: synthetic task IDs only; no physics vocabulary.
"""
