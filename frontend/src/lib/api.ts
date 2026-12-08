/**
 * Typed client for the frozen Milestone 1 catalog, session, and clarification
 * API (docs/api-contracts.md). Shapes mirror the Pydantic response models; the
 * canonical artifact and graph contracts live in `../contracts`.
 */

import type {
  ArtifactRef,
  CriterionStatus,
  GraphDocument,
  GraphLayout,
  ProbeStatus,
  SnapshotArtifacts,
  StaticFinding,
  TurnOperation,
  TurnRole,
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

/** Session-level Deep Dive workflow status (spec §5.6). */
export type DeepDiveSessionStatus =
  | "not_started"
  | "active"
  | "completed"
  | "finished_early";

/**
 * Candidate-facing probe view. The backend omits the internal rationale and
 * context snapshot here; `is_hypothetical` is derived from the persisted
 * `stress_scenario_id`, never from the question wording (§10.10).
 */
export interface ProbeView {
  probe_id: string;
  order: number;
  concern_id: string;
  topic: string;
  category: string;
  title: string;
  question_text: string;
  references: ArtifactRef[];
  stress_scenario_id: string | null;
  is_hypothetical: boolean;
  status: ProbeStatus;
  follow_up_count: number;
  remaining_follow_ups: number;
  created_at: string;
  updated_at: string;
}

export interface DeepDiveTurnView {
  turn_id: string;
  probe_id: string;
  sequence: number;
  role: TurnRole;
  content: string;
  operation: TurnOperation;
  artifact_refs: ArtifactRef[];
  created_at: string;
}

export interface DeepDiveState {
  session_id: string;
  status: DeepDiveSessionStatus;
  revision: number;
  interviewer_profile_id: string;
  interviewer_profile_version: string;
  max_primary_probes: number;
  max_follow_ups_per_probe: number;
  primary_probes_used: number;
  remaining_primary_probes: number;
  active_probe_id: string | null;
  probes: ProbeView[];
  turns: DeepDiveTurnView[];
}

export interface ProbeDetail {
  session_id: string;
  probe: ProbeView;
  turns: DeepDiveTurnView[];
}

function deepDivePath(sessionId: string, suffix = ""): string {
  return `/api/sessions/${encodeURIComponent(sessionId)}/deep-dive${suffix}`;
}

export function fetchDeepDive(sessionId: string): Promise<DeepDiveState> {
  return request<DeepDiveState>(deepDivePath(sessionId));
}

export function fetchDeepDiveProbe(
  sessionId: string,
  probeId: string,
): Promise<ProbeDetail> {
  return request<ProbeDetail>(
    deepDivePath(sessionId, `/probes/${encodeURIComponent(probeId)}`),
  );
}

export function startDeepDive(
  sessionId: string,
  idempotencyKey: string = newIdempotencyKey(),
): Promise<DeepDiveState> {
  return request<DeepDiveState>(deepDivePath(sessionId, "/probes"), {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
  });
}

export function submitDeepDiveTurn(
  sessionId: string,
  probeId: string,
  content: string,
  idempotencyKey: string = newIdempotencyKey(),
): Promise<DeepDiveState> {
  return request<DeepDiveState>(deepDivePath(sessionId, "/turns"), {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify({ probe_id: probeId, content }),
  });
}

export function skipDeepDiveProbe(
  sessionId: string,
  probeId: string,
  idempotencyKey: string = newIdempotencyKey(),
): Promise<DeepDiveState> {
  return request<DeepDiveState>(
    deepDivePath(sessionId, `/probes/${encodeURIComponent(probeId)}/skip`),
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
    },
  );
}

export function finishDeepDive(
  sessionId: string,
  idempotencyKey: string = newIdempotencyKey(),
): Promise<DeepDiveState> {
  return request<DeepDiveState>(deepDivePath(sessionId, "/finish"), {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
  });
}

// -- submission review, immutable revisions, and scorecard (spec §4, §5.4, §9) --

/**
 * Who produced an evaluation and whether it can be trusted. A mocked evaluator
 * is never `verified`; the explicit `label` is part of the frozen response so
 * the UI cannot present a mock as a real model (§16, §10.11).
 */
export interface EvaluatorInfo {
  kind: "mock" | "model";
  label: string;
  provider: string;
  model: string;
  capability_tier: string;
  calibration_status: "verified" | "unverified";
  verified: boolean;
  is_mock: boolean;
  notice: string;
}

export interface SubmissionArtifactSection {
  key: string;
  title: string;
  status: "included" | "skipped" | "incomplete";
  count: number;
  detail: string;
}

export interface SubmissionDisclosure {
  external_request: boolean;
  provider_host: string | null;
}

export interface SubmissionReviewResponse {
  session_id: string;
  problem_id: string;
  title: string;
  current_revision: number;
  next_revision: number;
  current_semantic_content_hash: string;
  artifact_sections: SubmissionArtifactSection[];
  deep_dive_status: string;
  deep_dive_detail: string;
  missing_or_partial: string[];
  can_submit: boolean;
  confirmation_required: boolean;
  evaluator: EvaluatorInfo;
  disclosure: SubmissionDisclosure;
}

export interface ScorecardEvidence {
  reference: ArtifactRef;
  excerpt: string | null;
  /** Display text resolved from the immutable revision, never the model's excerpt. */
  display_text: string;
}

export interface ScorecardCriterion {
  criterion_id: string;
  dimension: string;
  status: CriterionStatus;
  rationale: string;
  evidence: ScorecardEvidence[];
  strengths: string[];
  gaps: string[];
  improvements: string[];
}

export interface DimensionSummary {
  dimension: string;
  criteria_count: number;
  pass_count: number;
  partial_count: number;
  fail_count: number;
}

export interface ReferenceAlternative {
  decision: string;
  option_a: string;
  option_b: string;
  trade_off: string;
}

export interface ReferenceSolution {
  requirements_restated: string;
  key_generation: string;
  storage: string;
  write_path: string;
  redirect_path: string;
  analytics_path: string;
  availability_and_failure_handling: string;
  capacity: string;
  alternatives: ReferenceAlternative[];
  strong_deep_dive: string[];
}

/** The scorecard carries criteria, counts, findings, and identity — never an aggregate score. */
export interface ScorecardResponse {
  evaluation_id: string;
  revision_id: string;
  revision_number: number;
  evaluation_status: string;
  stale: boolean;
  current_revision: number;
  evaluated_semantic_content_hash: string;
  current_semantic_content_hash: string;
  evaluator: EvaluatorInfo;
  check_kind_set_version: string;
  criteria: ScorecardCriterion[];
  dimensions: DimensionSummary[];
  static_findings: StaticFinding[];
  reference_solution_unlocked: boolean;
  reference_solution: ReferenceSolution | null;
  created_at: string;
  completed_at: string | null;
}

function evaluationPath(sessionId: string, suffix = ""): string {
  return `/api/sessions/${encodeURIComponent(sessionId)}${suffix}`;
}

export function fetchSubmissionReview(
  sessionId: string,
): Promise<SubmissionReviewResponse> {
  return request<SubmissionReviewResponse>(
    evaluationPath(sessionId, "/submission"),
  );
}

export function createRevision(
  sessionId: string,
  confirmed: boolean,
  expectedRevision: number | null,
  idempotencyKey: string = newIdempotencyKey(),
): Promise<ScorecardResponse> {
  return request<ScorecardResponse>(evaluationPath(sessionId, "/revisions"), {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify({ confirmed, expected_revision: expectedRevision }),
  });
}

export function fetchLatestScorecard(
  sessionId: string,
): Promise<ScorecardResponse> {
  return request<ScorecardResponse>(evaluationPath(sessionId, "/scorecard"));
}

export function fetchRevisionScorecard(
  sessionId: string,
  revisionId: string,
): Promise<ScorecardResponse> {
  return request<ScorecardResponse>(
    evaluationPath(
      sessionId,
      `/revisions/${encodeURIComponent(revisionId)}/scorecard`,
    ),
  );
}
