"""Deep Dive orchestration module (spec §8.1, §10.3–§10.5).

Owns the bounded, application-controlled state machine, context builder, probe
selection and generation, follow-up orchestration, turn persistence, budgets,
and artifact-reference validation. It is not an autonomous agent runtime.
"""
