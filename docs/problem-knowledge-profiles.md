# Problem knowledge profiles

Status: skeleton. Canonical rules: `docs/spec/spec.md` §9, §14.

Versioned problem definitions, private facts, workload assumptions, knowledge
profiles, rubric versions, interviewer profiles, and reference solutions belong
to the `catalog` module. The bundled catalog currently contains URL Shortener
(`url-shortener`) and Real-Time Chat (`real-time-chat`, with an agent-authored
profile and a board-reviewed fixture set; shipped `unverified` under the
recorded decision), and Rate Limiter (`rate-limiter`, an agent-authored additional
practice problem outside the V1 release requirements, with an agent-authored
Strong fixture draft and the remaining classes pending). Distributed Lock
Service is not yet authored. Stress
scenarios must exceed their baseline fact by their declared multiplier. The
current profile schema version is 2; reference solutions use ordered,
problem-authored `{key, title, content}` sections (see
`docs/problem-authoring.md`).
