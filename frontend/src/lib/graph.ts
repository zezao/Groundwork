import type {
  ArtifactRef,
  GraphDocument,
  GraphEdge,
  GraphLayout,
  GraphNode,
  InteractionPattern,
  NodePosition,
  NodeRole,
  ProtocolKind,
} from "../contracts";
import {
  GRAPH_LAYOUT_SCHEMA_VERSION,
  GRAPH_SCHEMA_VERSION,
} from "../contracts";

export interface GraphState {
  document: GraphDocument;
  layout: GraphLayout;
}

export interface RoleMeta {
  label: string;
}

export const ROLE_META: Record<NodeRole, RoleMeta> = {
  client: { label: "Client" },
  service: { label: "Service" },
  api_gateway: { label: "API gateway" },
  load_balancer: { label: "Load balancer" },
  database: { label: "Database" },
  cache: { label: "Cache" },
  event_broker: { label: "Event broker" },
  message_queue: { label: "Message queue" },
  object_storage: { label: "Object storage" },
  worker: { label: "Worker" },
  cdn: { label: "CDN" },
  search_index: { label: "Search index" },
  rate_limiter: { label: "Rate limiter" },
  external_system: { label: "External system" },
  custom: { label: "Custom" },
};

export type RoleCategory = "compute" | "storage" | "messaging" | "custom";

export interface RoleLibraryEntry {
  role: NodeRole;
  category: RoleCategory;
  subtitle: string;
  defaultLabel: string;
  iconKey: string | null;
}

export const ROLE_LIBRARY: RoleLibraryEntry[] = [
  { role: "client", category: "compute", subtitle: "Browser / iOS / Android", defaultLabel: "Web & Mobile Client", iconKey: "user" },
  { role: "service", category: "compute", subtitle: "Stateless · Auto-scaled", defaultLabel: "Service", iconKey: "server" },
  { role: "api_gateway", category: "compute", subtitle: "Auth · Routing · TLS", defaultLabel: "API Gateway", iconKey: "network" },
  { role: "load_balancer", category: "compute", subtitle: "L7 · Health checks", defaultLabel: "Load Balancer", iconKey: "network" },
  { role: "database", category: "storage", subtitle: "Primary + read replica", defaultLabel: "Database", iconKey: "database" },
  { role: "cache", category: "storage", subtitle: "In-memory · Sub-ms", defaultLabel: "Cache", iconKey: "cache" },
  { role: "event_broker", category: "messaging", subtitle: "Fan-out · Replication", defaultLabel: "Event Broker", iconKey: "workflow" },
  { role: "message_queue", category: "messaging", subtitle: "Work queue · DLQ", defaultLabel: "Message Queue", iconKey: "queue" },
  { role: "object_storage", category: "storage", subtitle: "Blobs · Media assets", defaultLabel: "Object Storage", iconKey: "storage" },
  { role: "worker", category: "compute", subtitle: "Background consumer", defaultLabel: "Worker", iconKey: "workflow" },
  { role: "cdn", category: "compute", subtitle: "Edge cache · Global POP", defaultLabel: "CDN", iconKey: "globe" },
  { role: "search_index", category: "storage", subtitle: "Full-text · Inverted", defaultLabel: "Search Index", iconKey: "search" },
  { role: "rate_limiter", category: "compute", subtitle: "Token bucket · Edge", defaultLabel: "Rate Limiter", iconKey: "shield" },
  { role: "external_system", category: "custom", subtitle: "Third-party API / Push", defaultLabel: "External System", iconKey: "cloud" },
  { role: "custom", category: "custom", subtitle: "Define custom role", defaultLabel: "Custom Component", iconKey: null },
];

/** The compact palette in the canvas keeps only the most common roles. */
export const QUICK_ROLES: NodeRole[] = [
  "client",
  "api_gateway",
  "service",
  "event_broker",
  "database",
  "cache",
];

export const PALETTE_ROLES: NodeRole[] = [
  "client",
  "service",
  "api_gateway",
  "load_balancer",
  "database",
  "cache",
  "event_broker",
  "message_queue",
  "object_storage",
  "worker",
  "cdn",
  "search_index",
  "rate_limiter",
  "external_system",
];

export const ROLE_OPTIONS: Array<{ value: NodeRole; label: string }> =
  PALETTE_ROLES.concat("custom").map((role) => ({
    value: role,
    label: ROLE_META[role].label,
  }));

/**
 * Role-first palette tint. Roles use the brand primary/secondary accents;
 * semantic status hues stay reserved for status and never decorate roles.
 */
const ROLE_PALETTE_TONE: Record<NodeRole, string> = {
  client: "text-primary",
  service: "text-primary",
  api_gateway: "text-primary",
  load_balancer: "text-secondary",
  database: "text-secondary",
  cache: "text-secondary",
  event_broker: "text-secondary",
  message_queue: "text-secondary",
  object_storage: "text-secondary",
  worker: "text-secondary",
  cdn: "text-secondary",
  search_index: "text-secondary",
  rate_limiter: "text-primary",
  external_system: "text-secondary",
  custom: "text-primary",
};

export function rolePaletteTone(role: NodeRole): string {
  return ROLE_PALETTE_TONE[role];
}

export const PROTOCOL_OPTIONS: Array<{ value: ProtocolKind; label: string }> = [
  { value: "http_rest", label: "HTTP REST" },
  { value: "graphql", label: "GraphQL" },
  { value: "grpc", label: "gRPC" },
  { value: "websocket", label: "WebSocket" },
  { value: "sse", label: "SSE" },
  { value: "sql", label: "SQL" },
  { value: "redis", label: "Redis" },
  { value: "kafka", label: "Kafka" },
  { value: "amqp", label: "AMQP" },
  { value: "custom", label: "Custom" },
];

export const INTERACTION_OPTIONS: Array<{
  value: InteractionPattern;
  label: string;
}> = [
  { value: "synchronous", label: "Synchronous" },
  { value: "asynchronous", label: "Asynchronous" },
  { value: "streaming", label: "Streaming" },
  { value: "custom", label: "Custom" },
  { value: "unspecified", label: "Unspecified" },
];

export const ICON_OPTIONS: Array<{ value: string; label: string }> = [
  { value: "", label: "Role default" },
  { value: "server", label: "Server" },
  { value: "database", label: "Database" },
  { value: "cache", label: "Cache" },
  { value: "queue", label: "Queue" },
  { value: "network", label: "Network" },
  { value: "workflow", label: "Workflow" },
  { value: "storage", label: "Storage" },
  { value: "search", label: "Search" },
  { value: "shield", label: "Shield" },
  { value: "globe", label: "Globe" },
  { value: "user", label: "User" },
  { value: "cloud", label: "Cloud" },
];

export function emptyGraph(): GraphDocument {
  return { schema_version: GRAPH_SCHEMA_VERSION, nodes: [], edges: [] };
}

export function emptyLayout(): GraphLayout {
  return { schema_version: GRAPH_LAYOUT_SCHEMA_VERSION, positions: {} };
}

export function emptyGraphState(): GraphState {
  return { document: emptyGraph(), layout: emptyLayout() };
}

export function displayRole(node: GraphNode): string {
  if (node.role === "custom") {
    return (node.custom_role_name ?? "").trim() || "Custom";
  }
  return ROLE_META[node.role].label;
}

export function nextNodeId(document: GraphDocument): string {
  const taken = new Set(document.nodes.map((node) => node.id));
  let index = document.nodes.length + 1;
  while (taken.has(`node_${index}`)) {
    index += 1;
  }
  return `node_${index}`;
}

export function nextEdgeId(document: GraphDocument): string {
  const taken = new Set(document.edges.map((edge) => edge.id));
  let index = document.edges.length + 1;
  while (taken.has(`edge_${index}`)) {
    index += 1;
  }
  return `edge_${index}`;
}

export interface ComponentOptions {
  customRoleName?: string;
  label?: string;
  technology?: string | null;
  subtitle?: string | null;
  iconKey?: string | null;
  annotations?: string[];
}

export function createNode(
  document: GraphDocument,
  role: NodeRole,
  options: ComponentOptions = {},
): GraphNode {
  const customRoleName =
    role === "custom"
      ? (options.customRoleName ?? "").trim() || "Custom"
      : null;
  const fallbackLabel =
    role === "custom"
      ? customRoleName ?? "Custom component"
      : ROLE_META[role].label;
  const label = (options.label ?? fallbackLabel).trim() || "Component";
  return {
    id: nextNodeId(document),
    role,
    custom_role_name: customRoleName,
    label,
    technology: options.technology ?? null,
    subtitle: options.subtitle ?? null,
    icon_key: options.iconKey ?? null,
    annotations: (options.annotations ?? [])
      .map((annotation) => annotation.trim())
      .filter((annotation) => annotation.length > 0),
  };
}

export function createEdge(
  document: GraphDocument,
  sourceNodeId: string,
  targetNodeId: string,
): GraphEdge {
  return {
    id: nextEdgeId(document),
    source_node_id: sourceNodeId,
    target_node_id: targetNodeId,
    label: null,
    protocol: null,
    interaction_pattern: "unspecified",
    custom_interaction_name: null,
    purpose: null,
    annotations: [],
  };
}

export function insertNode(
  state: GraphState,
  node: GraphNode,
  position: NodePosition,
): GraphState {
  if (state.document.nodes.some((entry) => entry.id === node.id)) {
    return state;
  }
  return {
    document: { ...state.document, nodes: [...state.document.nodes, node] },
    layout: {
      ...state.layout,
      positions: { ...state.layout.positions, [node.id]: position },
    },
  };
}

export function insertEdge(state: GraphState, edge: GraphEdge): GraphState {
  if (state.document.edges.some((entry) => entry.id === edge.id)) {
    return state;
  }
  if (
    edge.source_node_id === edge.target_node_id ||
    !state.document.nodes.some((node) => node.id === edge.source_node_id) ||
    !state.document.nodes.some((node) => node.id === edge.target_node_id)
  ) {
    return state;
  }
  return {
    document: { ...state.document, edges: [...state.document.edges, edge] },
    layout: state.layout,
  };
}

export function moveNode(
  state: GraphState,
  nodeId: string,
  position: NodePosition,
): GraphState {
  if (!state.document.nodes.some((node) => node.id === nodeId)) {
    return state;
  }
  const current = state.layout.positions[nodeId];
  if (
    current !== undefined &&
    current.x === position.x &&
    current.y === position.y
  ) {
    return state;
  }
  return {
    document: state.document,
    layout: {
      ...state.layout,
      positions: { ...state.layout.positions, [nodeId]: position },
    },
  };
}

export function moveNodes(
  state: GraphState,
  updates: Array<{ id: string; position: NodePosition }>,
): GraphState {
  let next = state;
  for (const update of updates) {
    next = moveNode(next, update.id, update.position);
  }
  return next;
}

export function setNode(
  state: GraphState,
  nodeId: string,
  patch: Partial<GraphNode>,
): GraphState {
  let changed = false;
  const nodes = state.document.nodes.map((node) => {
    if (node.id !== nodeId) {
      return node;
    }
    const next = { ...node, ...patch, id: node.id };
    if (sameNode(node, next)) {
      return node;
    }
    changed = true;
    return next;
  });
  if (!changed) {
    return state;
  }
  return { document: { ...state.document, nodes }, layout: state.layout };
}

export function setEdge(
  state: GraphState,
  edgeId: string,
  patch: Partial<GraphEdge>,
): GraphState {
  let changed = false;
  const edges = state.document.edges.map((edge) => {
    if (edge.id !== edgeId) {
      return edge;
    }
    const next = { ...edge, ...patch, id: edge.id };
    if (sameEdge(edge, next)) {
      return edge;
    }
    changed = true;
    return next;
  });
  if (!changed) {
    return state;
  }
  return { document: { ...state.document, edges }, layout: state.layout };
}

export function removeNodes(
  state: GraphState,
  nodeIds: Iterable<string>,
): GraphState {
  const ids = new Set(nodeIds);
  if (ids.size === 0) {
    return state;
  }
  const nodes = state.document.nodes.filter((node) => !ids.has(node.id));
  const edges = state.document.edges.filter(
    (edge) =>
      !ids.has(edge.source_node_id) && !ids.has(edge.target_node_id),
  );
  if (
    nodes.length === state.document.nodes.length &&
    edges.length === state.document.edges.length
  ) {
    return state;
  }
  const positions = { ...state.layout.positions };
  for (const id of ids) {
    delete positions[id];
  }
  return {
    document: { ...state.document, nodes, edges },
    layout: { ...state.layout, positions },
  };
}

export function removeEdges(
  state: GraphState,
  edgeIds: Iterable<string>,
): GraphState {
  const ids = new Set(edgeIds);
  if (ids.size === 0) {
    return state;
  }
  const edges = state.document.edges.filter((edge) => !ids.has(edge.id));
  if (edges.length === state.document.edges.length) {
    return state;
  }
  return { document: { ...state.document, edges }, layout: state.layout };
}

/*
 * Automatic placement grid. Row spacing must clear the tallest bounded card:
 * NodeCard clamps every text area to two lines, which caps a card at ~168px,
 * so 180px rows keep automatically placed cards from overlapping. The full
 * text stays available in the Selection Inspector fields.
 */
export function nextPosition(state: GraphState): NodePosition {
  const index = state.document.nodes.length;
  return {
    x: 160 + (index % 3) * 230,
    y: 120 + Math.floor(index / 3) * 180,
  };
}

function trimOrNull(value: string | null | undefined): string | null {
  if (value === null || value === undefined) {
    return null;
  }
  const trimmed = value.trim();
  return trimmed.length === 0 ? null : trimmed;
}

function finitePosition(position: NodePosition | undefined): NodePosition {
  if (
    position === undefined ||
    !Number.isFinite(position.x) ||
    !Number.isFinite(position.y)
  ) {
    return { x: 0, y: 0 };
  }
  return { x: position.x, y: position.y };
}

function normalizeNode(node: GraphNode): GraphNode {
  const role = node.role;
  const customRoleName =
    role === "custom"
      ? trimOrNull(node.custom_role_name) ??
        trimOrNull(node.label) ??
        "Custom"
      : null;
  const label =
    trimOrNull(node.label) ?? customRoleName ?? ROLE_META[role].label;
  return {
    id: node.id,
    role,
    custom_role_name: customRoleName,
    label,
    technology: trimOrNull(node.technology),
    subtitle: trimOrNull(node.subtitle),
    icon_key: trimOrNull(node.icon_key),
    annotations: node.annotations
      .map((annotation) => annotation.trim())
      .filter((annotation) => annotation.length > 0),
  };
}

function normalizeEdge(edge: GraphEdge): GraphEdge {
  const protocol = edge.protocol
    ? {
        kind: edge.protocol.kind,
        custom_name:
          edge.protocol.kind === "custom"
            ? trimOrNull(edge.protocol.custom_name) ??
              trimOrNull(edge.label) ??
              "Custom"
            : null,
      }
    : null;
  return {
    id: edge.id,
    source_node_id: edge.source_node_id,
    target_node_id: edge.target_node_id,
    label: trimOrNull(edge.label),
    protocol,
    interaction_pattern: edge.interaction_pattern,
    custom_interaction_name:
      edge.interaction_pattern === "custom"
        ? trimOrNull(edge.custom_interaction_name) ??
          trimOrNull(edge.label) ??
          "Custom"
        : null,
    purpose: trimOrNull(edge.purpose),
    annotations: edge.annotations
      .map((annotation) => annotation.trim())
      .filter((annotation) => annotation.length > 0),
  };
}

export function serializableGraph(state: GraphState): GraphState {
  const nodeIds = new Set<string>();
  const nodes: GraphNode[] = [];
  for (const node of state.document.nodes) {
    if (nodeIds.has(node.id)) {
      continue;
    }
    nodeIds.add(node.id);
    nodes.push(normalizeNode(node));
  }

  const edgeIds = new Set<string>();
  const edges: GraphEdge[] = [];
  for (const edge of state.document.edges) {
    if (edgeIds.has(edge.id)) {
      continue;
    }
    if (
      edge.source_node_id === edge.target_node_id ||
      !nodeIds.has(edge.source_node_id) ||
      !nodeIds.has(edge.target_node_id)
    ) {
      continue;
    }
    edgeIds.add(edge.id);
    edges.push(normalizeEdge(edge));
  }

  const positions: Record<string, NodePosition> = {};
  for (const node of nodes) {
    positions[node.id] = finitePosition(state.layout.positions[node.id]);
  }

  return {
    document: { schema_version: GRAPH_SCHEMA_VERSION, nodes, edges },
    layout: { schema_version: GRAPH_LAYOUT_SCHEMA_VERSION, positions },
  };
}

export interface CanvasHighlight {
  nodes: string[];
  edges: string[];
}

export const NO_HIGHLIGHT: CanvasHighlight = { nodes: [], edges: [] };

export function highlightFromArtifactRefs(
  refs: ArtifactRef[],
): CanvasHighlight {
  const nodes = new Set<string>();
  const edges = new Set<string>();
  for (const ref of refs) {
    if (ref.artifact_type === "graph_node") {
      nodes.add(ref.artifact_id);
    } else if (ref.artifact_type === "graph_edge") {
      edges.add(ref.artifact_id);
    }
  }
  return { nodes: [...nodes], edges: [...edges] };
}

const GATE_MESSAGES: Record<string, string> = {
  "graph.no_connected_component":
    "Connect at least two components to satisfy the architecture gate.",
  "graph.empty_node_label": "Give every component a display label.",
  "graph.missing_source_node":
    "A connection points from a component that is no longer in the graph.",
  "graph.missing_target_node":
    "A connection points to a component that is no longer in the graph.",
  "graph.self_connection": "A component cannot connect to itself.",
  "graph.duplicate_node_id": "Component identifiers must be unique.",
  "graph.duplicate_edge_id": "Connection identifiers must be unique.",
  "graph.unsupported_schema_version":
    "The graph schema version is not supported.",
  "graph.layout_unsupported_schema_version":
    "The graph layout schema version is not supported.",
  "graph.layout_unknown_node":
    "A saved layout entry refers to a component that is no longer present.",
};

export function gateMessage(code: string, fallback: string): string {
  return GATE_MESSAGES[code] ?? fallback;
}

function sameNode(a: GraphNode, b: GraphNode): boolean {
  return (
    a.id === b.id &&
    a.role === b.role &&
    a.custom_role_name === b.custom_role_name &&
    a.label === b.label &&
    a.technology === b.technology &&
    a.subtitle === b.subtitle &&
    a.icon_key === b.icon_key &&
    sameList(a.annotations, b.annotations)
  );
}

function sameEdge(a: GraphEdge, b: GraphEdge): boolean {
  return (
    a.id === b.id &&
    a.source_node_id === b.source_node_id &&
    a.target_node_id === b.target_node_id &&
    a.label === b.label &&
    a.interaction_pattern === b.interaction_pattern &&
    a.custom_interaction_name === b.custom_interaction_name &&
    a.purpose === b.purpose &&
    sameProtocol(a.protocol, b.protocol) &&
    sameList(a.annotations, b.annotations)
  );
}

function sameProtocol(
  a: GraphEdge["protocol"],
  b: GraphEdge["protocol"],
): boolean {
  if (a === null || b === null) {
    return a === b;
  }
  return a.kind === b.kind && a.custom_name === b.custom_name;
}

function sameList(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((value, index) => value === b[index]);
}
