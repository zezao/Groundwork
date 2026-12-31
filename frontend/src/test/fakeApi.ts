import { vi } from "vitest";

import type {
  CatalogProblem,
  ClarificationAnswer,
  ClarificationHistory,
  DeepDiveState,
  DeepDiveTurnView,
  EvaluatorInfo,
  GateResult,
  GateSummary,
  ProbeView,
  ScorecardCriterion,
  ScorecardResponse,
  SessionResponse,
  SubmissionArtifactSection,
  SubmissionReviewResponse,
} from "../lib/api";
import type {
  ArtifactRef,
  GraphDocument,
  GraphLayout,
  SnapshotArtifacts,
  StaticFinding,
} from "../contracts";
import { emptyArtifacts } from "../lib/artifacts";

let counter = 0;

function now(): string {
  return "2026-12-06T12:00:00.000Z";
}

function fakeHash(input: string): string {
  let hash = 2166136261;
  for (let index = 0; index < input.length; index += 1) {
    hash ^= input.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  const chunk = (hash >>> 0).toString(16).padStart(8, "0");
  return chunk.repeat(8);
}

function numericTarget(artifacts: SnapshotArtifacts): boolean {
  return artifacts.non_functional_requirements.some(
    (nfr) =>
      (nfr.threshold !== null && nfr.threshold.trim().length > 0) ||
      /\d/.test(nfr.text),
  );
}

function gate(phase: number, passed: boolean, message: string): GateResult {
  return {
    phase,
    passed,
    issues: passed ? [] : [{ code: `phase_${phase}.blocked`, message, artifact_refs: [] }],
  };
}

export function computeGates(
  artifacts: SnapshotArtifacts,
  nodes: number,
  edges: number,
): GateSummary {
  const phase1 = gate(
    1,
    artifacts.functional_requirements.filter((item) => item.text.trim().length > 0).length >= 2 &&
      numericTarget(artifacts),
    "Add at least two functional requirements and one NFR with a numeric target.",
  );
  const hasEntity = artifacts.entities.some((entity) => entity.name.trim().length > 0);
  const hasOperation = artifacts.api_operations.some(
    (operation) =>
      operation.path_or_name.trim().length > 0 &&
      (operation.interface_type !== "rest" || Boolean(operation.method?.trim())),
  );
  const phase2 = gate(
    2,
    hasEntity && hasOperation,
    "Add at least one entity and one API/interface operation.",
  );
  const phase3 = gate(
    3,
    nodes >= 2 && edges >= 1,
    "Connect at least two nodes with one edge.",
  );
  return { phase_1: phase1, phase_2: phase2, phase_3: phase3 };
}

export function makeProblem(overrides: Partial<CatalogProblem> = {}): CatalogProblem {
  return {
    id: "url-shortener",
    title: "URL Shortener",
    difficulty: "easy",
    public_prompt:
      "Design a service that turns long URLs into short links and redirects visitors.",
    problem_version: "1.0",
    knowledge_profile_id: "url-shortener-kp",
    knowledge_profile_version: "1.0",
    rubric_id: "url-shortener-rubric",
    rubric_version: "1.0",
    interviewer_profile_id: "standard",
    interviewer_profile_version: "1",
    ...overrides,
  };
}

export function makeSession(overrides: Partial<SessionResponse> = {}): SessionResponse {
  const artifacts = overrides.artifacts ?? emptyArtifacts();
  const graph = overrides.graph_document ?? {
    schema_version: 1,
    nodes: [],
    edges: [],
  };
  const gates =
    overrides.gates ?? computeGates(artifacts, graph.nodes.length, graph.edges.length);
  return {
    id: "session-1",
    problem_id: "url-shortener",
    current_phase: 1,
    unlocked_phase: gates.phase_1.passed ? (gates.phase_2.passed ? 3 : 2) : 1,
    revision: 0,
    versions: {
      problem: { id: "url-shortener", version: "1.0" },
      knowledge_profile: { id: "url-shortener-kp", version: "1.0" },
      rubric: { id: "url-shortener-rubric", version: "1.0" },
      interviewer_profile: { id: "standard", version: "1" },
    },
    artifacts,
    graph_document: graph,
    graph_layout: { schema_version: 1, positions: {} },
    content_hash: "a".repeat(64),
    semantic_content_hash: "b".repeat(64),
    gates,
    created_at: now(),
    updated_at: now(),
    ...overrides,
  };
}

export function makeMockEvaluator(): EvaluatorInfo {
  return {
    kind: "mock",
    label: "Mocked evaluator (not a real model)",
    provider: "mock",
    model: "mock-evaluator",
    capability_tier: "mock",
    calibration_status: "unverified",
    verified: false,
    is_mock: true,
    notice:
      "This scorecard was produced by a deterministic mock evaluator, not a language model. It is not verified and does not reflect real model judgment.",
  };
}

/**
 * A real model evaluator as the running application returns it after the real
 * judge runs. Tests use this to exercise the scorecard's registry-derived
 * verified/unverified label without turning the mock back on in the app.
 */
export function makeModelEvaluator(
  overrides: Partial<EvaluatorInfo> = {},
): EvaluatorInfo {
  return {
    kind: "model",
    label: "deepseek/deepseek-chat",
    provider: "deepseek",
    model: "deepseek-chat",
    capability_tier: "B",
    calibration_status: "unverified",
    verified: false,
    is_mock: false,
    notice:
      "This model has not been checked against Groundwork's calibration set. Treat the scorecard as indicative.",
    ...overrides,
  };
}

function submissionSection(
  key: string,
  title: string,
  count: number,
  detail: string,
): SubmissionArtifactSection {
  return {
    key,
    title,
    status: count > 0 ? "included" : "skipped",
    count,
    detail,
  };
}

export function makeSubmissionReview(
  session: SessionResponse,
  overrides: Partial<SubmissionReviewResponse> = {},
): SubmissionReviewResponse {
  const artifacts = session.artifacts;
  const sections = [
    submissionSection(
      "requirements",
      "Requirements",
      artifacts.functional_requirements.length,
      `${artifacts.functional_requirements.length} items`,
    ),
    submissionSection(
      "nfrs",
      "NFRs",
      artifacts.non_functional_requirements.length,
      `${artifacts.non_functional_requirements.length} targets`,
    ),
    submissionSection(
      "assumptions",
      "Assumptions",
      artifacts.assumptions.length,
      `${artifacts.assumptions.length} notes`,
    ),
    submissionSection(
      "estimates",
      "Estimates",
      artifacts.estimates.length,
      `${artifacts.estimates.length} entries`,
    ),
    submissionSection(
      "entities",
      "Entities",
      artifacts.entities.length,
      `${artifacts.entities.length} tables`,
    ),
    submissionSection(
      "api",
      "API",
      artifacts.api_operations.length,
      `${artifacts.api_operations.length} endpoints`,
    ),
    submissionSection(
      "architecture",
      "Architecture",
      session.graph_document.nodes.length,
      `${session.graph_document.nodes.length} nodes · ${session.graph_document.edges.length} edges`,
    ),
  ];
  const missing = sections
    .filter((section) => section.status === "skipped")
    .map((section) => `${section.title} were skipped.`);
  return {
    session_id: session.id,
    problem_id: session.problem_id,
    title: "URL Shortener",
    current_revision: session.revision,
    next_revision: 1,
    current_semantic_content_hash: session.semantic_content_hash,
    artifact_sections: sections,
    deep_dive_status: "partial",
    deep_dive_detail: "2 of 3 probes explored",
    missing_or_partial: missing,
    can_submit: true,
    confirmation_required: true,
    evaluator: makeMockEvaluator(),
    disclosure: { external_request: false, provider_host: null },
    ...overrides,
  };
}

export function makeScorecard(
  session: SessionResponse,
  overrides: Partial<ScorecardResponse> = {},
): ScorecardResponse {
  const artifacts = session.artifacts;
  const requirement = artifacts.functional_requirements[0];
  const entity = artifacts.entities[0];
  const node = session.graph_document.nodes[0];
  const rationalePrefix = (overrides.evaluator ?? makeMockEvaluator()).is_mock
    ? "Mocked evaluator (not a real model): "
    : "";

  const evidence = (
    reference: ArtifactRef,
    display_text: string,
  ): ScorecardCriterion["evidence"][number] => ({
    reference,
    excerpt: null,
    display_text,
  });

  const criteria: ScorecardCriterion[] = [
    {
      criterion_id: "scope.requirement_focus",
      dimension: "Scoping & NFRs",
      status: "pass",
      rationale:
        `${rationalePrefix}the submitted revision records functional requirements.`,
      evidence: requirement
        ? [
            evidence(
              {
                artifact_type: "requirement",
                artifact_id: requirement.id,
                field: "text",
              },
              requirement.text,
            ),
          ]
        : [],
      strengths: requirement ? ["Requirements are recorded."] : [],
      gaps: requirement ? [] : ["No functional requirements are recorded."],
      improvements: requirement
        ? []
        : ["Add the functional requirements for this problem."],
    },
    {
      criterion_id: "data.entities",
      dimension: "Data Model & APIs",
      status: entity ? "pass" : "fail",
      rationale: entity
        ? `${rationalePrefix}a core entity is recorded.`
        : `${rationalePrefix}no core entities are recorded.`,
      evidence: entity
        ? [
            evidence(
              { artifact_type: "entity", artifact_id: entity.id, field: "name" },
              entity.name,
            ),
          ]
        : [],
      strengths: entity ? ["A core entity is recorded."] : [],
      gaps: entity ? [] : ["No core entities are recorded."],
      improvements: entity
        ? []
        : ["Add the core entities and their relationships."],
    },
    {
      criterion_id: "arch.requirement_support",
      dimension: "Architecture, Deep Dives & Trade-offs",
      status: node ? "partial" : "fail",
      rationale: node
        ? `${rationalePrefix}the architecture graph records at least one component.`
        : `${rationalePrefix}the architecture graph has no nodes.`,
      evidence: node
        ? [
            evidence(
              {
                artifact_type: "graph_node",
                artifact_id: node.id,
                field: "label",
              },
              node.label,
            ),
          ]
        : [],
      strengths: node ? ["A component is recorded."] : [],
      gaps: node
        ? ["Connectivity is not assessed by the mock evaluator."]
        : ["The architecture graph has no nodes."],
      improvements: node
        ? ["Connect components with directed edges."]
        : ["Add components to the architecture canvas."],
    },
  ];

  const findings: StaticFinding[] = requirement
    ? [
        {
          finding_id: `requirements.unlinked_api:${requirement.id}`,
          kind: "requirements.unlinked_api",
          artifact_refs: [
            {
              artifact_type: "requirement",
              artifact_id: requirement.id,
              field: null,
            },
          ],
          fact_text: `${requirement.id} is not listed as supported by any API operation.`,
        },
      ]
    : [];

  return {
    evaluation_id: "eval-1",
    revision_id: "rev-1",
    revision_number: 1,
    evaluation_status: "completed",
    stale: false,
    current_revision: session.revision,
    evaluated_semantic_content_hash: session.semantic_content_hash,
    current_semantic_content_hash: session.semantic_content_hash,
    evaluator: makeMockEvaluator(),
    check_kind_set_version: "1",
    criteria,
    dimensions: [
      {
        dimension: "Scoping & NFRs",
        criteria_count: 1,
        pass_count: 1,
        partial_count: 0,
        fail_count: 0,
      },
      {
        dimension: "Data Model & APIs",
        criteria_count: 1,
        pass_count: entity ? 1 : 0,
        partial_count: 0,
        fail_count: entity ? 0 : 1,
      },
      {
        dimension: "Architecture, Deep Dives & Trade-offs",
        criteria_count: 1,
        pass_count: 0,
        partial_count: node ? 1 : 0,
        fail_count: node ? 0 : 1,
      },
    ],
    static_findings: findings,
    reference_solution_unlocked: true,
    reference_solution: {
      requirements_restated:
        "The service turns long URLs into short links and redirects visitors.",
      sections: [
        {
          key: "key_generation",
          title: "Key generation",
          content:
            "Generate a short base62 key, check for collisions, and store the mapping.",
        },
        {
          key: "storage",
          title: "Storage",
          content:
            "A durable key-value store maps short codes to long URLs with a small cache in front.",
        },
        {
          key: "write_path",
          title: "Write path",
          content:
            "Validate the URL, allocate a short key, and persist the mapping.",
        },
        {
          key: "redirect_path",
          title: "Redirect path",
          content:
            "Look up the short key and return a redirect response for the long URL.",
        },
        {
          key: "analytics_path",
          title: "Analytics path",
          content:
            "Append click events to an asynchronous queue for later aggregation.",
        },
        {
          key: "availability_and_failure_handling",
          title: "Availability & failure handling",
          content:
            "Cache misses fall back to the durable store; replicas tolerate a single node loss.",
        },
        {
          key: "capacity",
          title: "Capacity",
          content:
            "Assume 100M links and 10K redirects per second at peak; size the cache accordingly.",
        },
      ],
      alternatives: [
        {
          decision: "Key allocation",
          option_a: "Random base62",
          option_b: "Counter-based",
          trade_off:
            "Random keys avoid coordination; counters are compact but need a central allocator.",
        },
      ],
      strong_deep_dive: [
        "Discussed hot-key fan-out and cache replication.",
      ],
    },
    created_at: now(),
    completed_at: now(),
    ...overrides,
  };
}

function jsonResponse(status: number, body: unknown): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

const DEEP_DIVE_CONCERNS = [
  {
    concern_id: "scalability",
    topic: "Scalability & fan-out",
    category: "Scalability",
    title: "Scalability & fan-out",
    question_text:
      "Suppose a single short-code key becomes extremely hot. How does your design keep redirects fast for everyone else?",
    stress_scenario_id: "stress_hot_key" as string | null,
  },
  {
    concern_id: "reliability",
    topic: "Reliability & failure handling",
    category: "Reliability",
    title: "Reliability & failure handling",
    question_text:
      "What happens to redirects if the cache tier is briefly unavailable?",
    stress_scenario_id: null,
  },
  {
    concern_id: "consistency",
    topic: "Consistency & ordering",
    category: "Consistency",
    title: "Consistency & ordering",
    question_text:
      "How do you keep click analytics consistent with redirects without slowing the redirect path?",
    stress_scenario_id: null,
  },
];

function deepDiveStateOf(
  sessionId: string,
  status: DeepDiveState["status"],
  probes: ProbeView[],
  turns: DeepDiveTurnView[],
  revision = 0,
): DeepDiveState {
  const active =
    probes.find((probe) => probe.status === "active") ?? null;
  return {
    session_id: sessionId,
    status,
    revision,
    interviewer_profile_id: "standard",
    interviewer_profile_version: "1",
    max_primary_probes: 3,
    max_follow_ups_per_probe: 2,
    primary_probes_used: probes.length,
    remaining_primary_probes: Math.max(0, 3 - probes.length),
    active_probe_id: active?.probe_id ?? null,
    probes,
    turns,
  };
}

export interface FakeApi {
  fetch: ReturnType<typeof vi.fn>;
  session: SessionResponse;
  deepDive: DeepDiveState;
  problems: CatalogProblem[];
  clarifications: ClarificationAnswer[];
  saves: SnapshotArtifacts[];
  graphSaves: Array<{ document: GraphDocument; layout: GraphLayout }>;
  saveExpectedRevisions: Array<number | null>;
  /**
   * When set, artifact and graph save responses wait for this promise before
   * resolving, so tests can hold a save in flight and assert what the client
   * does while the save is unacknowledged.
   */
  saveGate: Promise<void> | null;
  failNextSaveWith: number | null;
  failNextClarificationWith: number | null;
  failNextDeepDiveTurnWith: number | null;
  failNextDeepDiveTurnValidation: boolean;
  failNextDeepDiveGenerateWith: number | null;
  failNextDeepDiveGenerateValidation: boolean;
  failNextSubmissionReviewWith: number | null;
  failNextRevisionWith: number | null;
  createCalls: number;
  phaseCalls: number[];
  revisionCalls: number;
  scorecards: ScorecardResponse[];
  lastScorecard: ScorecardResponse | null;
  /** Simulate another writer advancing the session revision. */
  advanceRevision: () => number;
  submittedSemanticHash: string | null;
}

export interface FakeApiOptions {
  problems?: CatalogProblem[];
  session?: SessionResponse | null;
  clarifications?: ClarificationAnswer[];
  maxQuestions?: number;
  probeReferences?: ArtifactRef[];
  /** Evaluator identity returned by the review and scorecard routes. */
  evaluator?: EvaluatorInfo;
}

/**
 * Installs a small in-memory backend that mirrors the real routes and the
 * deterministic gate rules. Tests that need a session set the stored session id
 * before rendering.
 */
export function installFakeApi(options: FakeApiOptions = {}): FakeApi {
  const problems = options.problems ?? [makeProblem()];
  let session =
    options.session === undefined ? null : options.session;
  const clarifications = [...(options.clarifications ?? [])];
  const maxQuestions = options.maxQuestions ?? 5;
  const deepDive = deepDiveStateOf(
    session?.id ?? "session-1",
    "not_started",
    [],
    [],
    session?.revision ?? 0,
  );
  const seenTurns = new Set<string>();

  function bumpRevision(): number {
    if (session === null) {
      throw new Error("fake session not configured");
    }
    session = { ...session, revision: session.revision + 1 };
    deepDive.revision = session.revision;
    return session.revision;
  }

  const api: FakeApi = {
    fetch: vi.fn(),
    get session() {
      if (session === null) {
        throw new Error("fake session not configured");
      }
      return session;
    },
    get deepDive() {
      return deepDive;
    },
    problems,
    clarifications,
    saves: [],
    graphSaves: [],
    saveExpectedRevisions: [],
    saveGate: null,
    failNextSaveWith: null,
    failNextClarificationWith: null,
    failNextDeepDiveTurnWith: null,
    failNextDeepDiveTurnValidation: false,
    failNextDeepDiveGenerateWith: null,
    failNextDeepDiveGenerateValidation: false,
    failNextSubmissionReviewWith: null,
    failNextRevisionWith: null,
    createCalls: 0,
    phaseCalls: [],
    revisionCalls: 0,
    scorecards: [],
    lastScorecard: null,
    advanceRevision: () => bumpRevision(),
    submittedSemanticHash: null,
  };

  async function handler(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method ?? "GET").toUpperCase();
    const path = url.replace(/^https?:\/\/[^/]+/, "");

    if (method === "GET" && path === "/api/catalog/problems") {
      return jsonResponse(200, problems);
    }

    if (method === "POST" && path === "/api/sessions") {
      api.createCalls += 1;
      session =
        options.session ??
        makeSession({
          id: `session-${++counter}`,
          artifacts: emptyArtifacts(),
        });
      return jsonResponse(201, session);
    }

    const sessionMatch = /^\/api\/sessions\/([^/]+)(\/.*)?$/.exec(path);
    if (sessionMatch === null) {
      return jsonResponse(404, { detail: { code: "not_found", message: "not found" } });
    }
    if (session === null) {
      return jsonResponse(404, {
        detail: { code: "session.not_found", message: "session does not exist" },
      });
    }
    const tail = sessionMatch[2] ?? "";

    if (method === "GET" && tail === "") {
      return jsonResponse(200, session);
    }

    if (method === "PUT" && tail === "/artifacts") {
      if (api.saveGate !== null) {
        await api.saveGate;
      }
      if (api.failNextSaveWith !== null) {
        const status = api.failNextSaveWith;
        api.failNextSaveWith = null;
        return jsonResponse(status, {
          detail: { code: "save.failed", message: "The save failed." },
        });
      }
      const body = JSON.parse(String(init?.body ?? "{}")) as {
        artifacts: SnapshotArtifacts;
        expected_revision: number | null;
      };
      api.saveExpectedRevisions.push(body.expected_revision);
      if (
        body.expected_revision !== null &&
        body.expected_revision !== session.revision
      ) {
        return jsonResponse(409, {
          detail: {
            code: "session.revision_conflict",
            message: "revision conflict",
            current_revision: session.revision,
          },
        });
      }
      api.saves.push(body.artifacts);
      api.submittedSemanticHash = null;
      session = {
        ...session,
        artifacts: body.artifacts,
        revision: session.revision + 1,
        semantic_content_hash: fakeHash(JSON.stringify(body.artifacts)),
        gates: computeGates(
          body.artifacts,
          session.graph_document.nodes.length,
          session.graph_document.edges.length,
        ),
      };
      session = {
        ...session,
        unlocked_phase: session.gates.phase_1.passed
          ? session.gates.phase_2.passed
            ? 3
            : 2
          : 1,
      };
      return jsonResponse(200, session);
    }

    if (method === "PUT" && tail === "/graph") {
      if (api.saveGate !== null) {
        await api.saveGate;
      }
      if (api.failNextSaveWith !== null) {
        const status = api.failNextSaveWith;
        api.failNextSaveWith = null;
        return jsonResponse(status, {
          detail: { code: "save.failed", message: "The save failed." },
        });
      }
      const body = JSON.parse(String(init?.body ?? "{}")) as {
        document: GraphDocument;
        layout: GraphLayout;
        expected_revision: number | null;
      };
      api.saveExpectedRevisions.push(body.expected_revision);
      if (
        body.expected_revision !== null &&
        body.expected_revision !== session.revision
      ) {
        return jsonResponse(409, {
          detail: {
            code: "session.revision_conflict",
            message: "revision conflict",
            current_revision: session.revision,
          },
        });
      }
      api.graphSaves.push({ document: body.document, layout: body.layout });
      api.submittedSemanticHash = null;
      session = {
        ...session,
        graph_document: body.document,
        graph_layout: body.layout,
        revision: session.revision + 1,
        semantic_content_hash: fakeHash(
          JSON.stringify(body.document) + JSON.stringify(body.layout),
        ),
        gates: computeGates(
          session.artifacts,
          body.document.nodes.length,
          body.document.edges.length,
        ),
      };
      return jsonResponse(200, session);
    }

    if (method === "PATCH" && tail === "/phase") {
      const body = JSON.parse(String(init?.body ?? "{}")) as {
        phase: number;
        expected_revision: number | null;
      };
      api.phaseCalls.push(body.phase);
      if (body.phase > session.unlocked_phase) {
        return jsonResponse(409, {
          detail: {
            code: "session.phase_blocked",
            message: "phase blocked",
            gates: session.gates,
          },
        });
      }
      session = { ...session, current_phase: body.phase };
      return jsonResponse(200, session);
    }

    if (method === "GET" && tail === "/clarifications") {
      const history: ClarificationHistory = {
        clarifications,
        max_questions: maxQuestions,
        remaining_questions: Math.max(0, maxQuestions - clarifications.length),
      };
      return jsonResponse(200, history);
    }

    if (method === "POST" && tail === "/clarifications") {
      if (api.failNextClarificationWith !== null) {
        const status = api.failNextClarificationWith;
        api.failNextClarificationWith = null;
        return jsonResponse(status, {
          detail: {
            code: "clarification.provider_failed",
            message: "The interviewer is temporarily unavailable.",
            category: "timeout",
          },
        });
      }
      const body = JSON.parse(String(init?.body ?? "{}")) as { question: string };
      if (clarifications.length >= maxQuestions) {
        return jsonResponse(409, {
          detail: { code: "clarification.limit_reached", message: "limit reached", limit: 5 },
        });
      }
      const answer: ClarificationAnswer = {
        id: `clar-${clarifications.length + 1}`,
        session_id: session.id,
        sequence: clarifications.length + 1,
        question: body.question,
        answer: "Short codes are exactly 7 characters.",
        supporting_fact_ids: ["F_CODE_FORMAT"],
        grounded: true,
        provider: "deepseek",
        model: "deepseek-chat",
        capability_tier: "B",
        created_at: now(),
        remaining_questions: Math.max(0, maxQuestions - clarifications.length - 1),
      };
      clarifications.push(answer);
      return jsonResponse(201, answer);
    }

    if (tail.startsWith("/deep-dive")) {
      if (method === "GET" && tail === "/deep-dive") {
        return jsonResponse(
          200,
          deepDiveStateOf(
            session.id,
            deepDive.status,
            deepDive.probes,
            deepDive.turns,
            session.revision,
          ),
        );
      }

      if (method === "GET") {
        const probeMatch = /^\/deep-dive\/probes\/([^/]+)$/.exec(tail);
        if (probeMatch !== null) {
          const probeId = decodeURIComponent(probeMatch[1] ?? "");
          const probe = deepDive.probes.find(
            (item) => item.probe_id === probeId,
          );
          if (probe === undefined) {
            return jsonResponse(404, {
              detail: { code: "deep_dive.probe_not_found", message: "no such probe" },
            });
          }
          return jsonResponse(200, {
            session_id: session.id,
            probe,
            turns: deepDive.turns.filter((turn) => turn.probe_id === probeId),
          });
        }
      }

      if (method === "POST" && tail === "/deep-dive/probes") {
        if (api.failNextDeepDiveGenerateWith !== null) {
          const status = api.failNextDeepDiveGenerateWith;
          api.failNextDeepDiveGenerateWith = null;
          return jsonResponse(status, {
            detail: {
              code: "deep_dive.provider_failed",
              message: "The interviewer could not respond.",
              category: "timeout",
            },
          });
        }
        if (api.failNextDeepDiveGenerateValidation) {
          api.failNextDeepDiveGenerateValidation = false;
          return jsonResponse(502, {
            detail: {
              code: "deep_dive.validation_failed",
              message: JSON.stringify({
                violations: [{ rule_id: "tier2.quantity_source" }],
              }),
              rule_ids: ["tier2.quantity_source"],
              operation: "generate_deep_dive_probe",
            },
          });
        }
        if (
          deepDive.status === "completed" ||
          deepDive.status === "finished_early"
        ) {
          return jsonResponse(409, {
            detail: { code: "deep_dive.finished", message: "Deep Dives are already finished." },
          });
        }
        if (deepDive.probes.some((probe) => probe.status === "active")) {
          return jsonResponse(409, {
            detail: { code: "deep_dive.probe_active", message: "a probe is active" },
          });
        }
        const index = deepDive.probes.length;
        if (index >= DEEP_DIVE_CONCERNS.length) {
          deepDive.status = "completed";
          return jsonResponse(
            200,
            deepDiveStateOf(
              session.id,
              deepDive.status,
              deepDive.probes,
              deepDive.turns,
              session.revision,
            ),
          );
        }
        const concern = DEEP_DIVE_CONCERNS[index]!;
        const firstNode = session.graph_document.nodes[0];
        const references =
          options.probeReferences ??
          (firstNode === undefined
            ? []
            : [
                {
                  artifact_type: "graph_node" as const,
                  artifact_id: firstNode.id,
                  field: null,
                },
              ]);
        const probe: ProbeView = {
          probe_id: `probe-${index + 1}`,
          order: index + 1,
          concern_id: concern.concern_id,
          topic: concern.topic,
          category: concern.category,
          title: concern.title,
          question_text: concern.question_text,
          references,
          stress_scenario_id: concern.stress_scenario_id,
          is_hypothetical: concern.stress_scenario_id !== null,
          status: "active",
          follow_up_count: 0,
          remaining_follow_ups: 2,
          created_at: now(),
          updated_at: now(),
        };
        deepDive.probes.push(probe);
        deepDive.turns.push({
          turn_id: `turn-${deepDive.turns.length + 1}`,
          probe_id: probe.probe_id,
          sequence: 1,
          role: "interviewer",
          content: concern.question_text,
          operation: "primary_probe",
          artifact_refs: references,
          created_at: now(),
        });
        deepDive.status = "active";
        bumpRevision();
        return jsonResponse(
          201,
          deepDiveStateOf(
            session.id,
            deepDive.status,
            deepDive.probes,
            deepDive.turns,
            session.revision,
          ),
        );
      }

      if (method === "POST" && tail === "/deep-dive/turns") {
        const body = JSON.parse(String(init?.body ?? "{}")) as {
          probe_id: string;
          content: string;
        };
        const probe = deepDive.probes.find(
          (item) => item.probe_id === body.probe_id,
        );
        const key = `${body.probe_id}:${body.content}`;
        const alreadySaved =
          seenTurns.has(key) ||
          deepDive.turns.some(
            (turn) =>
              turn.probe_id === body.probe_id &&
              turn.role === "candidate" &&
              turn.content === body.content,
          );
        if (!alreadySaved) {
          deepDive.turns.push({
            turn_id: `turn-${deepDive.turns.length + 1}`,
            probe_id: body.probe_id,
            sequence:
              deepDive.turns.filter(
                (turn) => turn.probe_id === body.probe_id,
              ).length + 1,
            role: "candidate",
            content: body.content,
            operation: "candidate_response",
            artifact_refs: [],
            created_at: now(),
          });
          seenTurns.add(key);
          // The backend commits the candidate turn and advances the session
          // revision before it calls the interviewer, so a failed provider or
          // validation response still leaves a newer revision behind.
          bumpRevision();
        }
        if (api.failNextDeepDiveTurnWith !== null) {
          const status = api.failNextDeepDiveTurnWith;
          api.failNextDeepDiveTurnWith = null;
          return jsonResponse(status, {
            detail: {
              code: "deep_dive.provider_failed",
              message: "The interviewer could not respond.",
              category: "timeout",
            },
          });
        }
        if (api.failNextDeepDiveTurnValidation) {
          api.failNextDeepDiveTurnValidation = false;
          return jsonResponse(502, {
            detail: {
              code: "deep_dive.validation_failed",
              message: JSON.stringify({
                violations: [{ rule_id: "tier2.quantity_source" }],
              }),
              rule_ids: ["tier2.quantity_source"],
              operation: "continue_deep_dive",
            },
          });
        }
        if (probe === undefined || probe.status !== "active") {
          return jsonResponse(409, {
            detail: { code: "deep_dive.not_active", message: "Deep Dives are not active." },
          });
        }
        if (probe.follow_up_count < 2) {
          probe.follow_up_count += 1;
          probe.remaining_follow_ups = 2 - probe.follow_up_count;
          deepDive.turns.push({
            turn_id: `turn-${deepDive.turns.length + 1}`,
            probe_id: probe.probe_id,
            sequence:
              deepDive.turns.filter(
                (turn) => turn.probe_id === probe.probe_id,
              ).length + 1,
            role: "interviewer",
            content: "What trade-offs would you accept to keep that path fast?",
            operation: "follow_up",
            artifact_refs: [],
            created_at: now(),
          });
        } else {
          probe.status = "completed";
          if (deepDive.probes.length >= 3) {
            deepDive.status = "completed";
          }
        }
        return jsonResponse(
          201,
          deepDiveStateOf(
            session.id,
            deepDive.status,
            deepDive.probes,
            deepDive.turns,
            session.revision,
          ),
        );
      }

      const skipMatch = /^\/deep-dive\/probes\/([^/]+)\/skip$/.exec(tail);
      if (method === "POST" && skipMatch !== null) {
        const probeId = decodeURIComponent(skipMatch[1] ?? "");
        const probe = deepDive.probes.find(
          (item) => item.probe_id === probeId,
        );
        if (probe === undefined) {
          return jsonResponse(404, {
            detail: { code: "deep_dive.probe_not_found", message: "no such probe" },
          });
        }
        probe.status = "skipped";
        if (deepDive.probes.length >= 3) {
          deepDive.status = "completed";
        }
        bumpRevision();
        return jsonResponse(
          200,
          deepDiveStateOf(
            session.id,
            deepDive.status,
            deepDive.probes,
            deepDive.turns,
            session.revision,
          ),
        );
      }

      if (method === "POST" && tail === "/deep-dive/finish") {
        deepDive.status = "finished_early";
        bumpRevision();
        return jsonResponse(
          200,
          deepDiveStateOf(
            session.id,
            deepDive.status,
            deepDive.probes,
            deepDive.turns,
            session.revision,
          ),
        );
      }
    }

    if (method === "GET" && tail === "/submission") {
      if (api.failNextSubmissionReviewWith !== null) {
        const status = api.failNextSubmissionReviewWith;
        api.failNextSubmissionReviewWith = null;
        return jsonResponse(status, {
          detail: {
            code: "request.failed",
            message: "The submission review could not be loaded.",
          },
        });
      }
      const submittedHash =
        api.submittedSemanticHash ?? session.semantic_content_hash;
      return jsonResponse(
        200,
        makeSubmissionReview(session, {
          next_revision: api.revisionCalls + 1,
          current_semantic_content_hash: submittedHash,
          ...(options.evaluator ? { evaluator: options.evaluator } : {}),
        }),
      );
    }

    if (method === "POST" && tail === "/revisions") {
      api.revisionCalls += 1;
      if (api.failNextRevisionWith !== null) {
        const status = api.failNextRevisionWith;
        api.failNextRevisionWith = null;
        return jsonResponse(status, {
          detail: {
            code: "evaluation.failed",
            message: "The evaluation could not be completed.",
          },
        });
      }
      const body = JSON.parse(String(init?.body ?? "{}")) as {
        confirmed?: boolean;
        expected_revision?: number | null;
      };
      if (body.confirmed !== true) {
        return jsonResponse(409, {
          detail: {
            code: "submission.confirmation_required",
            message: "an explicit confirmation is required",
          },
        });
      }
      if (
        body.expected_revision !== undefined &&
        body.expected_revision !== null &&
        body.expected_revision !== session.revision
      ) {
        return jsonResponse(409, {
          detail: {
            code: "session.revision_conflict",
            message: "revision conflict",
            current_revision: session.revision,
          },
        });
      }
      const submittedHash =
        api.submittedSemanticHash ?? session.semantic_content_hash;
      const card = makeScorecard(session, {
        evaluation_id: `eval-${api.revisionCalls}`,
        revision_id: `rev-${api.revisionCalls}`,
        revision_number: api.revisionCalls,
        evaluated_semantic_content_hash: submittedHash,
        current_semantic_content_hash: submittedHash,
        current_revision: session.revision,
        stale: false,
        ...(options.evaluator ? { evaluator: options.evaluator } : {}),
      });
      api.scorecards.push(card);
      api.lastScorecard = card;
      return jsonResponse(201, card);
    }

    if (method === "GET" && tail === "/scorecard") {
      if (api.lastScorecard === null) {
        return jsonResponse(404, {
          detail: {
            code: "evaluation.not_found",
            message: "this session has no evaluation yet",
          },
        });
      }
      const currentHash =
        api.submittedSemanticHash ?? session.semantic_content_hash;
      const updated: ScorecardResponse = {
        ...api.lastScorecard,
        current_revision: session.revision,
        current_semantic_content_hash: currentHash,
        stale:
          api.lastScorecard.evaluated_semantic_content_hash !== currentHash,
      };
      api.lastScorecard = updated;
      return jsonResponse(200, updated);
    }

    const revisionScorecardMatch = /^\/revisions\/([^/]+)\/scorecard$/.exec(
      tail,
    );
    if (method === "GET" && revisionScorecardMatch !== null) {
      if (api.lastScorecard === null) {
        return jsonResponse(404, {
          detail: {
            code: "evaluation.not_found",
            message: "this session has no evaluation yet",
          },
        });
      }
      const currentHash =
        api.submittedSemanticHash ?? session.semantic_content_hash;
      return jsonResponse(200, {
        ...api.lastScorecard,
        current_revision: session.revision,
        current_semantic_content_hash: currentHash,
        stale:
          api.lastScorecard.evaluated_semantic_content_hash !== currentHash,
      });
    }

    return jsonResponse(404, { detail: { code: "not_found", message: "not found" } });
  }

  api.fetch.mockImplementation(handler);
  globalThis.fetch = api.fetch as unknown as typeof fetch;
  return api;
}
