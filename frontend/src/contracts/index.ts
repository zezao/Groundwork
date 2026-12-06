/**
 * Frozen narrow V1 contracts, aligned with the Pydantic models in
 * `backend/src/groundwork/contracts/`.
 *
 * These are hand-aligned with the frozen schemas. Change them in the same
 * commit as the Pydantic model and the projection-version bump. Raw React Flow
 * node/edge objects are never represented here; the explicit adapter converts
 * between `GraphDocument`/`GraphLayout` and the canvas.
 */

export const ARTIFACT_SCHEMA_VERSION = 1 as const;
export const GRAPH_SCHEMA_VERSION = 1 as const;
export const GRAPH_LAYOUT_SCHEMA_VERSION = 1 as const;
export const GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION = 1 as const;
export const DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION = 1 as const;
export const REVISION_SNAPSHOT_SCHEMA_VERSION = 1 as const;
export const JUDGE_INPUT_SCHEMA_VERSION = 1 as const;
export const JUDGE_OUTPUT_SCHEMA_VERSION = 1 as const;
export const DEEP_DIVE_PROBE_SCHEMA_VERSION = 1 as const;
export const DEEP_DIVE_TURN_SCHEMA_VERSION = 1 as const;
export const EXCERPT_NORMALIZATION_VERSION = 1 as const;

export type Priority = "P0" | "P1" | "P2";

export interface FunctionalRequirement {
  id: string;
  priority: Priority;
  text: string;
}

export interface NonFunctionalRequirement {
  id: string;
  text: string;
  metric: string | null;
  threshold: string | null;
  unit: string | null;
  scope: string | null;
}

export interface Assumption {
  id: string;
  text: string;
}

export interface Estimate {
  id: string;
  text: string;
  calculation: string | null;
  implication: string | null;
}

export interface EntityField {
  name: string;
  type: string;
  nullable: boolean;
  constraints: string[];
}

export interface EntityRelationship {
  target_entity_id: string;
  cardinality: string;
  description: string | null;
}

export interface Entity {
  id: string;
  name: string;
  purpose: string | null;
  fields: EntityField[];
  keys: string[];
  relationships: EntityRelationship[];
  lifecycle_notes: string | null;
}

export type ApiInterfaceType =
  | "rest"
  | "graphql"
  | "grpc"
  | "websocket"
  | "sse"
  | "custom";

export interface ApiOperation {
  id: string;
  interface_type: ApiInterfaceType;
  custom_interface_type: string | null;
  method: string | null;
  path_or_name: string;
  purpose: string | null;
  supports_requirement_ids: string[] | null;
  request: string | null;
  response: string | null;
  auth: string | null;
  idempotency: string | null;
  error_semantics: string | null;
  consistency: string | null;
  pagination: string | null;
  ordering: string | null;
}

export interface DataFlowStep {
  id: string;
  description: string;
}

export interface DataFlow {
  steps: DataFlowStep[];
}

export type NodeRole =
  | "client"
  | "service"
  | "api_gateway"
  | "load_balancer"
  | "database"
  | "cache"
  | "event_broker"
  | "message_queue"
  | "object_storage"
  | "worker"
  | "cdn"
  | "search_index"
  | "rate_limiter"
  | "external_system"
  | "custom";

export type ProtocolKind =
  | "http_rest"
  | "graphql"
  | "grpc"
  | "websocket"
  | "sse"
  | "sql"
  | "redis"
  | "kafka"
  | "amqp"
  | "custom";

export type InteractionPattern =
  | "synchronous"
  | "asynchronous"
  | "streaming"
  | "custom"
  | "unspecified";

export interface EdgeProtocol {
  kind: ProtocolKind;
  custom_name: string | null;
}

export interface GraphNode {
  id: string;
  role: NodeRole;
  custom_role_name: string | null;
  label: string;
  technology: string | null;
  subtitle: string | null;
  icon_key: string | null;
  annotations: string[];
}

export interface GraphEdge {
  id: string;
  source_node_id: string;
  target_node_id: string;
  label: string | null;
  protocol: EdgeProtocol | null;
  interaction_pattern: InteractionPattern;
  custom_interaction_name: string | null;
  purpose: string | null;
  annotations: string[];
}

export interface GraphDocument {
  schema_version: number;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface NodePosition {
  x: number;
  y: number;
}

export interface GraphLayout {
  schema_version: number;
  positions: Record<string, NodePosition>;
}

export interface GraphContextNode {
  id: string;
  role: NodeRole;
  custom_role_name: string | null;
  label: string;
  technology: string | null;
  subtitle: string | null;
  annotations: string[];
}

export interface GraphContextEdge {
  id: string;
  source_node_id: string;
  target_node_id: string;
  label: string | null;
  protocol: EdgeProtocol | null;
  interaction_pattern: InteractionPattern;
  custom_interaction_name: string | null;
  purpose: string | null;
  annotations: string[];
}

export interface GraphContextProjection {
  schema_version: number;
  nodes: GraphContextNode[];
  edges: GraphContextEdge[];
}

export type TurnRole = "candidate" | "interviewer";

export type ArtifactType =
  | "requirement"
  | "nfr"
  | "assumption"
  | "estimate"
  | "entity"
  | "api_operation"
  | "data_flow_step"
  | "graph_node"
  | "graph_edge"
  | "clarification"
  | "deep_dive_probe"
  | "deep_dive_turn";

export interface ArtifactRef {
  artifact_type: ArtifactType;
  artifact_id: string;
  field: string | null;
}

export interface DesignContextTurn {
  turn_id: string;
  probe_id: string;
  sequence: number;
  role: TurnRole;
  content: string;
  artifact_refs: ArtifactRef[];
}

export interface ClarificationExchange {
  id: string;
  question: string;
  question_author: "candidate";
  answer: string;
  answer_author: "interviewer";
  supporting_fact_ids: string[];
}

export interface DesignContextProjection {
  schema_version: number;
  graph: GraphContextProjection;
  functional_requirements: FunctionalRequirement[];
  non_functional_requirements: NonFunctionalRequirement[];
  assumptions: Assumption[];
  estimates: Estimate[];
  entities: Entity[];
  api_operations: ApiOperation[];
  data_flow: DataFlow | null;
  clarifications: ClarificationExchange[];
  deep_dive_turns: DesignContextTurn[];
}

export interface ProblemRef {
  id: string;
  version: string;
}

export interface KnowledgeProfileRef {
  id: string;
  version: string;
}

export interface RubricRef {
  id: string;
  version: string;
}

export interface InterviewerProfileRef {
  id: string;
  version: string;
}

export interface RevisionVersionRefs {
  problem: ProblemRef;
  knowledge_profile: KnowledgeProfileRef;
  rubric: RubricRef;
  interviewer_profile: InterviewerProfileRef;
  graph_schema_version: number;
}

export interface SnapshotArtifacts {
  functional_requirements: FunctionalRequirement[];
  non_functional_requirements: NonFunctionalRequirement[];
  assumptions: Assumption[];
  estimates: Estimate[];
  entities: Entity[];
  api_operations: ApiOperation[];
  data_flow: DataFlow | null;
}

export type ProbeStatus = "active" | "completed" | "skipped";

export type TurnOperation =
  | "primary_probe"
  | "follow_up"
  | "candidate_response"
  | "skip"
  | "finish";

export interface ProbeVersionMetadata {
  problem_id: string;
  problem_version: string;
  knowledge_profile_id: string;
  knowledge_profile_version: string;
  interviewer_profile_id: string;
  interviewer_profile_version: string;
  prompt_template_version: string;
  provider: string;
  model: string;
  gateway_capability_tier: string;
  graph_schema_version: number;
  graph_context_projection_schema_version: number;
  design_context_projection_schema_version: number;
  excerpt_normalization_version: number;
}

export interface ProbeContextSnapshot {
  schema_version: number;
  design_context_schema_version: number;
  design_context: DesignContextProjection;
  fingerprint: string;
}

export interface DeepDiveProbe {
  schema_version: number;
  probe_id: string;
  session_id: string;
  order: number;
  concern_id: string;
  topic: string;
  category: string;
  title: string;
  question_text: string;
  rationale: string | null;
  references: ArtifactRef[];
  stress_scenario_id: string | null;
  context_snapshot: ProbeContextSnapshot;
  versions: ProbeVersionMetadata;
  status: ProbeStatus;
  follow_up_count: number;
  created_at: string;
  updated_at: string;
}

export interface DeepDiveTurn {
  schema_version: number;
  turn_id: string;
  probe_id: string;
  session_id: string;
  sequence: number;
  role: TurnRole;
  content: string;
  created_at: string;
  operation: TurnOperation;
  artifact_refs: ArtifactRef[];
  provider: string | null;
  model: string | null;
  prompt_template_version: string | null;
}

export interface RevisionSnapshot {
  schema_version: number;
  versions: RevisionVersionRefs;
  artifacts: SnapshotArtifacts;
  graph_document: GraphDocument;
  graph_layout: GraphLayout;
  clarifications: ClarificationExchange[];
  deep_dive_probes: DeepDiveProbe[];
  deep_dive_turns: DeepDiveTurn[];
}

export interface RevisionRecord {
  revision_id: string;
  session_id: string;
  revision_number: number;
  content_hash: string;
  semantic_content_hash: string;
  versions: RevisionVersionRefs;
  graph_context_projection_schema_version: number;
  design_context_projection_schema_version: number;
  excerpt_normalization_version: number;
  design_context_fingerprint: string;
  created_at: string;
}

export interface ProbeGenerationResult {
  concern_id: string;
  title: string;
  question_text: string;
  references: ArtifactRef[];
  stress_scenario_id: string | null;
  asserted_absent_roles: NodeRole[];
}

export interface FollowUpResult {
  question_text: string;
  close_probe: boolean;
  references: ArtifactRef[];
  asserted_absent_roles: NodeRole[];
}

export interface StaticFinding {
  finding_id: string;
  kind: string;
  artifact_refs: ArtifactRef[];
  fact_text: string;
}

export type CriterionStatus = "pass" | "partial" | "fail";

export interface Evidence {
  reference: ArtifactRef;
  excerpt: string | null;
}

export interface CriterionResult {
  criterion_id: string;
  status: CriterionStatus;
  rationale: string;
  evidence: Evidence[];
  strengths: string[];
  gaps: string[];
  improvements: string[];
}

export interface JudgeOutput {
  schema_version: number;
  criteria: CriterionResult[];
}

export interface RubricCriterion {
  criterion_id: string;
  dimension: string;
  title: string;
  guidance: string;
}

export interface Rubric {
  rubric_id: string;
  version: string;
  criteria: RubricCriterion[];
}

export interface JudgeProblemContext {
  problem_id: string;
  problem_version: string;
  public_prompt: string;
  difficulty: string;
}

export interface DeterministicValidationFinding {
  code: string;
  message: string;
  artifact_id: string | null;
}

export interface JudgeInput {
  schema_version: number;
  problem: JudgeProblemContext;
  design_context: DesignContextProjection;
  rubric: Rubric;
  static_findings: StaticFinding[];
  check_kind_set_version: string;
  graph_validation: DeterministicValidationFinding[];
}
