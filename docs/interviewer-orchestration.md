# Interviewer orchestration

Status: skeleton. Canonical rules: `docs/spec/spec.md` §8.1, §5.6, §10.3–§10.5.

Deep Dives are a bounded, application-controlled state machine, not an
autonomous agent runtime. The backend decides whether a request is allowed and
applies the transition; the model cannot mutate records, the graph, or state.
The interviewer never grades (spec §10.6).

This document will be written with the Deep Dive orchestration issue.
