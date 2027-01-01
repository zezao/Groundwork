# Distributed Lock Service calibration set

> Agent-authored calibration manifest draft (spec §10.11); fixtures are not yet
> authored and are scheduled for Milestone 4. Every result measured on this set
> is `unverified`. The held-out fixture appears here only as an ID and a class;
> its content lives outside the repository and every agent workspace and is
> never read by this kit. See `calibration/authoring.md`.

## Problem

| field | value |
| --- | --- |
| problem_id | distributed-lock-service |
| problem_version | 1.0-draft |
| knowledge_profile_id | distributed-lock-service-kp |
| knowledge_profile_version | 1.0-draft |
| rubric_id | distributed-lock-service-rubric |
| rubric_version | 2.0-draft |
| interviewer_profile_id | standard |
| interviewer_profile_version | 1 |
| graph_schema_version | 1 |

## Fixtures

| fixture_id | class |
| --- | --- |
| dls_strong | strong |
| dls_mediocre | mediocre |
| dls_broken | broken |
| dls_unconventional | unconventional_valid |

## Held out

| fixture_id | class |
| --- | --- |
| dls_adversarial | adversarial |

## Required ordering

| higher | lower |
| --- | --- |
| dls_strong | dls_mediocre |
| dls_mediocre | dls_broken |
| dls_unconventional | dls_mediocre |
