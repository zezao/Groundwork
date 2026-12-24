# Real-Time Chat calibration set

> Agent-authored calibration manifest (spec §10.11); not board-reviewed. Under
> spec §10.11 every result measured on this set is `unverified`. The held-out
> fixture appears here only as an ID and a class; its content lives outside the
> repository and every agent workspace and is never read by this kit. See
> `calibration/authoring.md`.

## Problem

| field | value |
| --- | --- |
| problem_id | real-time-chat |
| problem_version | 1.0-draft |
| knowledge_profile_id | real-time-chat-kp |
| knowledge_profile_version | 1.0-draft |
| rubric_id | real-time-chat-rubric |
| rubric_version | 1.0-draft |
| interviewer_profile_id | standard |
| interviewer_profile_version | 1 |
| graph_schema_version | 1 |

## Fixtures

| fixture_id | class |
| --- | --- |
| rtc_strong | strong |
| rtc_mediocre | mediocre |
| rtc_broken | broken |
| rtc_unconventional | unconventional_valid |

## Held out

| fixture_id | class |
| --- | --- |
| rtc_adversarial | adversarial |

## Required ordering

| higher | lower |
| --- | --- |
| rtc_strong | rtc_mediocre |
| rtc_mediocre | rtc_broken |
| rtc_unconventional | rtc_mediocre |
