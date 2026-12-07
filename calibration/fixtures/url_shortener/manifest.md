# URL Shortener calibration set

> Human-authored manifest (spec §10.11). The held-out fixture appears here only
> as an ID and a class; its content lives outside the repository and is never
> read by this kit. See `calibration/authoring.md`.

## Problem

| field | value |
| --- | --- |
| problem_id | url-shortener |
| problem_version | 1.0-draft |
| knowledge_profile_id | url-shortener-kp |
| knowledge_profile_version | 1.0-draft |
| rubric_id | url-shortener-rubric |
| rubric_version | 1.0-draft |
| interviewer_profile_id | standard |
| interviewer_profile_version | 1 |
| graph_schema_version | 1 |

## Fixtures

| fixture_id | class |
| --- | --- |
| us_strong | strong |
| us_mediocre | mediocre |
| us_broken | broken |
| us_unconventional | unconventional_valid |

## Held out

| fixture_id | class |
| --- | --- |
| us_adversarial | adversarial |

## Required ordering

| higher | lower |
| --- | --- |
| us_strong | us_mediocre |
| us_mediocre | us_broken |
| us_unconventional | us_mediocre |
