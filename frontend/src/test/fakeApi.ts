import { vi } from "vitest";

import type {
  CatalogProblem,
  ClarificationAnswer,
  ClarificationHistory,
  GateResult,
  GateSummary,
  SessionResponse,
} from "../lib/api";
import type {
  GraphDocument,
  GraphLayout,
  SnapshotArtifacts,
} from "../contracts";
import { emptyArtifacts } from "../lib/artifacts";

let counter = 0;

function now(): string {
  return "2026-12-06T12:00:00.000Z";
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

function jsonResponse(status: number, body: unknown): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

export interface FakeApi {
  fetch: ReturnType<typeof vi.fn>;
  session: SessionResponse;
  problems: CatalogProblem[];
  clarifications: ClarificationAnswer[];
  saves: SnapshotArtifacts[];
  graphSaves: Array<{ document: GraphDocument; layout: GraphLayout }>;
  failNextSaveWith: number | null;
  failNextClarificationWith: number | null;
  createCalls: number;
  phaseCalls: number[];
}

export interface FakeApiOptions {
  problems?: CatalogProblem[];
  session?: SessionResponse | null;
  clarifications?: ClarificationAnswer[];
  maxQuestions?: number;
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

  const api: FakeApi = {
    fetch: vi.fn(),
    get session() {
      if (session === null) {
        throw new Error("fake session not configured");
      }
      return session;
    },
    problems,
    clarifications,
    saves: [],
    graphSaves: [],
    failNextSaveWith: null,
    failNextClarificationWith: null,
    createCalls: 0,
    phaseCalls: [],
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
      session = {
        ...session,
        artifacts: body.artifacts,
        revision: session.revision + 1,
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
      session = {
        ...session,
        graph_document: body.document,
        graph_layout: body.layout,
        revision: session.revision + 1,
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

    return jsonResponse(404, { detail: { code: "not_found", message: "not found" } });
  }

  api.fetch.mockImplementation(handler);
  globalThis.fetch = api.fetch as unknown as typeof fetch;
  return api;
}
