# Rate Limiter calibration set

> Agent-authored calibration manifest draft (spec §10.11); only the Strong
> fixture is authored so far and the remaining authorable classes are pending.
> Every result measured on this set is `unverified`. The held-out
> fixture appears here only as an ID and a class; its content lives outside the
> repository and every agent workspace and is never read by this kit. See
> `calibration/authoring.md`.

## Problem

| field | value |
| --- | --- |
| problem_id | rate-limiter |
| problem_version | 1.0-draft |
| knowledge_profile_id | rate-limiter-kp |
| knowledge_profile_version | 1.0-draft |
| rubric_id | rate-limiter-rubric |
| rubric_version | 2.0-draft |
| interviewer_profile_id | standard |
| interviewer_profile_version | 1 |
| graph_schema_version | 1 |

## Fixtures

| fixture_id | class |
| --- | --- |
| rl_strong | strong |
| rl_mediocre | mediocre |
| rl_broken | broken |
| rl_unconventional | unconventional_valid |

## Held out

| fixture_id | class |
| --- | --- |
| rl_adversarial | adversarial |

## Required ordering

| higher | lower |
| --- | --- |
| rl_strong | rl_mediocre |
| rl_mediocre | rl_broken |
| rl_unconventional | rl_mediocre |
