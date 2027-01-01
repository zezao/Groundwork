# Twitter Timeline calibration set

> Agent-authored calibration manifest draft (spec §10.11); only the Strong
> fixture is authored so far and the remaining authorable classes are pending.
> Every result measured on this set is `unverified`. The held-out
> fixture appears here only as an ID and a class; its content lives outside the
> repository and every agent workspace and is never read by this kit. See
> `calibration/authoring.md`.

## Problem

| field | value |
| --- | --- |
| problem_id | twitter |
| problem_version | 1.0-draft |
| knowledge_profile_id | twitter-kp |
| knowledge_profile_version | 1.0-draft |
| rubric_id | twitter-rubric |
| rubric_version | 2.0-draft |
| interviewer_profile_id | standard |
| interviewer_profile_version | 1 |
| graph_schema_version | 1 |

## Fixtures

| fixture_id | class |
| --- | --- |
| tw_strong | strong |
| tw_mediocre | mediocre |
| tw_broken | broken |
| tw_unconventional | unconventional_valid |

## Held out

| fixture_id | class |
| --- | --- |
| tw_adversarial | adversarial |

## Required ordering

| higher | lower |
| --- | --- |
| tw_strong | tw_mediocre |
| tw_mediocre | tw_broken |
| tw_unconventional | tw_mediocre |
