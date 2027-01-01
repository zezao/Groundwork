# Problem knowledge profiles

Status: skeleton. Canonical rules: `docs/spec/spec.md` §9, §14.

Versioned problem definitions, private facts, workload assumptions, knowledge
profiles, rubric versions, interviewer profiles, and reference solutions belong
to the `catalog` module. The bundled catalog contains URL Shortener
(`url-shortener`), Real-Time Chat (`real-time-chat`, with an agent-authored
profile and a board-reviewed fixture set; shipped `unverified` under the
recorded decision), and Distributed Lock Service (`distributed-lock-service`,
an agent-authored draft with its Strong fixture draft authored and the
remaining fixture classes pending). Stress
scenarios must exceed their baseline fact by their declared multiplier. The
current profile schema version is 2; reference solutions use ordered,
problem-authored `{key, title, content}` sections (see
`docs/problem-authoring.md`).
