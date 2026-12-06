/**
 * Typed client for the frozen Milestone 1 catalog, session, and clarification
 * API (docs/api-contracts.md). Shapes mirror the Pydantic response models; the
 * canonical artifact and graph contracts live in `../contracts`.
 */

import type {
  ArtifactRef,
  GraphDocument,
  GraphLayout,
  SnapshotArtifacts,
} from "../contracts";

export interface CatalogProblem {
  id: string;
  title: string;
  difficulty: string;
  public_prompt: string;
  problem_version: string;
  knowledge_profile_id: string;
  knowledge_profile_version: string;
  rubric_id: string;
  rubric_version: string;
  interviewer_profile_id: string;
  interviewer_profile_version: string;
}

export interface GateIssue {
  code: string;
  message: string;
  artifact_refs: ArtifactRef[];
}

export interface GateResult {
  phase: number;
  passed: boolean;
  issues: GateIssue[];
}

export interface GateSummary {
  phase_1: GateResult;
  phase_2: GateResult;
  phase_3: GateResult;
}

export interface SessionVersions {
  problem: { id: string; version: string };
  knowledge_profile: { id: string; version: string };
  rubric: { id: string; version: string };
  interviewer_profile: { id: string; version: string };
}

export interface SessionResponse {
  id: string;
  problem_id: string;
  current_phase: number;
  unlocked_phase: number;
  revision: number;
  versions: SessionVersions;
  artifacts: SnapshotArtifacts;
  graph_document: GraphDocument;
  graph_layout: GraphLayout;
  content_hash: string;
  semantic_content_hash: string;
  gates: GateSummary;
  created_at: string;
  updated_at: string;
}

export interface SessionSummary {
  id: string;
  problem_id: string;
  title: string;
  difficulty: string;
  current_phase: number;
  unlocked_phase: number;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface ClarificationAnswer {
  id: string;
  session_id: string;
  sequence: number;
  question: string;
  answer: string;
  supporting_fact_ids: string[];
  grounded: boolean;
  provider: string;
  model: string;
  capability_tier: string;
  created_at: string;
  remaining_questions: number;
}

export interface ClarificationHistory {
  clarifications: ClarificationAnswer[];
  max_questions: number;
  remaining_questions: number;
}

interface ErrorDetail {
  code?: string;
  message?: string;
  current_revision?: number;
  limit?: number;
  [key: string]: unknown;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail: ErrorDetail;

  constructor(status: number, code: string, message: string, detail: ErrorDetail) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(
      0,
      "network.unreachable",
      "The backend is unreachable. Check that the server is running.",
      {},
    );
  }

  if (!response.ok) {
    let detail: ErrorDetail = {};
    try {
      const body = (await response.json()) as { detail?: ErrorDetail | string };
      if (typeof body.detail === "string") {
        detail = { message: body.detail };
      } else if (body.detail) {
        detail = body.detail;
      }
    } catch {
      detail = {};
    }
    throw new ApiError(
      response.status,
      detail.code ?? "request.failed",
      detail.message ?? `Request failed with status ${response.status}.`,
      detail,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function newIdempotencyKey(): string {
  const cryptoApi = globalThis.crypto;
  if (cryptoApi && typeof cryptoApi.randomUUID === "function") {
    return cryptoApi.randomUUID();
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

export function fetchCatalog(): Promise<CatalogProblem[]> {
  return request<CatalogProblem[]>("/api/catalog/problems");
}

export function createSession(problemId: string): Promise<SessionResponse> {
  return request<SessionResponse>("/api/sessions", {
    method: "POST",
    headers: { "Idempotency-Key": newIdempotencyKey() },
    body: JSON.stringify({ problem_id: problemId }),
  });
}

export function fetchSession(sessionId: string): Promise<SessionResponse> {
  return request<SessionResponse>(`/api/sessions/${encodeURIComponent(sessionId)}`);
}

export function saveArtifacts(
  sessionId: string,
  artifacts: SnapshotArtifacts,
  expectedRevision: number | null,
): Promise<SessionResponse> {
  return request<SessionResponse>(
    `/api/sessions/${encodeURIComponent(sessionId)}/artifacts`,
    {
      method: "PUT",
      headers: { "Idempotency-Key": newIdempotencyKey() },
      body: JSON.stringify({ artifacts, expected_revision: expectedRevision }),
    },
  );
}

export function saveGraph(
  sessionId: string,
  document: GraphDocument,
  layout: GraphLayout,
  expectedRevision: number | null,
): Promise<SessionResponse> {
  return request<SessionResponse>(
    `/api/sessions/${encodeURIComponent(sessionId)}/graph`,
    {
      method: "PUT",
      headers: { "Idempotency-Key": newIdempotencyKey() },
      body: JSON.stringify({
        document,
        layout,
        expected_revision: expectedRevision,
      }),
    },
  );
}

export function updatePhase(
  sessionId: string,
  phase: number,
  expectedRevision: number | null,
): Promise<SessionResponse> {
  return request<SessionResponse>(
    `/api/sessions/${encodeURIComponent(sessionId)}/phase`,
    {
      method: "PATCH",
      headers: { "Idempotency-Key": newIdempotencyKey() },
      body: JSON.stringify({ phase, expected_revision: expectedRevision }),
    },
  );
}

export function fetchClarifications(
  sessionId: string,
): Promise<ClarificationHistory> {
  return request<ClarificationHistory>(
    `/api/sessions/${encodeURIComponent(sessionId)}/clarifications`,
  );
}

export function askClarification(
  sessionId: string,
  question: string,
  idempotencyKey: string = newIdempotencyKey(),
): Promise<ClarificationAnswer> {
  return request<ClarificationAnswer>(
    `/api/sessions/${encodeURIComponent(sessionId)}/clarifications`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ question }),
    },
  );
}
