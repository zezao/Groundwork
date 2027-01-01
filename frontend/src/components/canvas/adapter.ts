import {
  MarkerType,
  Position,
  type Edge,
  type Node,
} from "@xyflow/react";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";

import type {
  GraphDocument,
  GraphEdge,
  GraphLayout,
  GraphNode,
  InteractionPattern,
} from "../../contracts";
import type { CanvasHighlight } from "../../lib/graph";
import { displayRole } from "../../lib/graph";
import {
  placeEdgeLabels,
  parallelLaneOffset,
  type EdgeLabelRequest,
  type LaneNormal,
  type Point,
} from "./edgeGeometry";

export const DEFAULT_NODE_WIDTH = 208;
export const DEFAULT_NODE_HEIGHT = 112;

export interface NodeSize {
  width?: number;
  height?: number;
}

export type NodeSizeMap = Record<string, NodeSize | undefined>;

export interface NodeBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface PortHandle {
  id: string;
  type: "source" | "target";
  side: HandleSide;
  offset: number;
}

export interface EdgePortAssignment {
  sourceSide: HandleSide;
  targetSide: HandleSide;
  sourceOffset: number;
  targetOffset: number;
  sourceHandleId: string;
  targetHandleId: string;
}

export interface PortLayout {
  nodePorts: Map<string, PortHandle[]>;
  edgePorts: Map<string, EdgePortAssignment>;
  boxes: Map<string, NodeBox>;
}

export interface CanvasDerivationOptions {
  nodeSizes?: NodeSizeMap;
  portLayout?: PortLayout;
}

export interface CanvasNodeData extends Record<string, unknown> {
  node: GraphNode;
  highlighted: boolean;
  ports: PortHandle[];
}

export interface CanvasEdgeData extends Record<string, unknown> {
  edge: GraphEdge;
  highlighted: boolean;
  parallelOffset: number;
  labelOffset: number;
  laneNormal: LaneNormal | null;
  labelPlacement: Point | null;
}

export type CanvasNode = Node<CanvasNodeData, "groundwork">;
export type CanvasFlowEdge = Edge<CanvasEdgeData, "groundwork">;

export interface CanvasSelection {
  kind: "node" | "edge";
  id: string;
}

/**
 * The set of canvas elements the candidate has selected. Node and edge
 * selections are tracked independently so a box selection can include both,
 * and the inspector can offer bulk actions.
 */
export interface CanvasSelectionState {
  nodes: string[];
  edges: string[];
}

export const EMPTY_SELECTION: CanvasSelectionState = { nodes: [], edges: [] };

export function totalSelected(selection: CanvasSelectionState): number {
  return selection.nodes.length + selection.edges.length;
}

export function edgeDashArray(
  pattern: InteractionPattern,
): string | undefined {
  if (pattern === "asynchronous") {
    return "6 4";
  }
  if (pattern === "streaming") {
    return "1.5 3.5";
  }
  return undefined;
}

export type HandleSide = "left" | "right" | "top" | "bottom";

const FLOW_POSITION: Record<HandleSide, Position> = {
  left: Position.Left,
  right: Position.Right,
  top: Position.Top,
  bottom: Position.Bottom,
};

const SIDE_ORDER: Record<HandleSide, number> = {
  left: 0,
  right: 1,
  top: 2,
  bottom: 3,
};

export function positionForSide(side: HandleSide): Position {
  return FLOW_POSITION[side];
}

export function sourceHandleId(side: HandleSide, slot?: number): string {
  return slot === undefined ? `source-${side}` : `source-${side}-${slot}`;
}

export function targetHandleId(side: HandleSide, slot?: number): string {
  return slot === undefined ? `target-${side}` : `target-${side}-${slot}`;
}

export function edgeStrokeColor(
  selected: boolean,
  highlighted: boolean,
  pattern?: InteractionPattern,
): string {
  if (selected) {
    return "var(--gw-primary)";
  }
  if (highlighted) {
    return "var(--gw-info)";
  }
  if (pattern === "asynchronous") {
    return "var(--gw-primary)";
  }
  if (pattern === "streaming") {
    return "var(--gw-info)";
  }
  if (pattern === "synchronous") {
    return "var(--gw-on-surface)";
  }
  return "var(--gw-on-surface-variant)";
}

const DEFAULT_HANDLE_SIDES: { source: HandleSide; target: HandleSide } = {
  source: "right",
  target: "left",
};

function boxCenter(box: NodeBox): Point {
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

export function edgeHandleSides(
  source: NodeBox | undefined,
  target: NodeBox | undefined,
): { source: HandleSide; target: HandleSide } {
  if (source === undefined || target === undefined) {
    return DEFAULT_HANDLE_SIDES;
  }
  const sourceCenter = boxCenter(source);
  const targetCenter = boxCenter(target);
  const dx = targetCenter.x - sourceCenter.x;
  const dy = targetCenter.y - sourceCenter.y;
  if (Math.abs(dx) >= Math.abs(dy)) {
    return dx >= 0
      ? { source: "right", target: "left" }
      : { source: "left", target: "right" };
  }
  return dy >= 0
    ? { source: "bottom", target: "top" }
    : { source: "top", target: "bottom" };
}

function compareStrings(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function positiveDimension(value: number | undefined, fallback: number): number {
  return typeof value === "number" && Number.isFinite(value) && value > 0
    ? value
    : fallback;
}

function nodeBoxFor(
  nodeId: string,
  layout: GraphLayout,
  nodeSizes: NodeSizeMap | undefined,
): NodeBox {
  const position = layout.positions[nodeId] ?? { x: 0, y: 0 };
  const size = nodeSizes?.[nodeId];
  return {
    x: position.x,
    y: position.y,
    width: positiveDimension(size?.width, DEFAULT_NODE_WIDTH),
    height: positiveDimension(size?.height, DEFAULT_NODE_HEIGHT),
  };
}

interface PortGroupEntry {
  edgeId: string;
  role: "source" | "target";
  nodeId: string;
  side: HandleSide;
  lane: number;
  tie: number;
}

interface EndpointPort {
  side: HandleSide;
  offset: number;
  handleId: string;
}

function computeNodeBoxes(
  document: GraphDocument,
  layout: GraphLayout,
  nodeSizes: NodeSizeMap | undefined,
): Map<string, NodeBox> {
  const boxes = new Map<string, NodeBox>();
  for (const node of document.nodes) {
    boxes.set(node.id, nodeBoxFor(node.id, layout, nodeSizes));
  }
  return boxes;
}

/**
 * Assigns every edge endpoint a distinct port along the node side it leaves
 * from or enters. Ports are ordered by the other endpoint's center so lines
 * fanning out of one node do not cross each other at the node boundary.
 */
export function computePortLayout(
  document: GraphDocument,
  layout: GraphLayout,
  nodeSizes?: NodeSizeMap,
): PortLayout {
  const boxes = computeNodeBoxes(document, layout, nodeSizes);

  const groups = new Map<string, PortGroupEntry[]>();
  const sidesByEdge = new Map<
    string,
    { source: HandleSide; target: HandleSide }
  >();

  const addGroupEntry = (entry: PortGroupEntry): void => {
    const key = `${entry.nodeId}\u0000${entry.side}`;
    const group = groups.get(key);
    if (group === undefined) {
      groups.set(key, [entry]);
    } else {
      group.push(entry);
    }
  };

  for (const edge of document.edges) {
    const sourceBox = boxes.get(edge.source_node_id);
    const targetBox = boxes.get(edge.target_node_id);
    if (sourceBox === undefined || targetBox === undefined) {
      continue;
    }
    const sides = edgeHandleSides(sourceBox, targetBox);
    sidesByEdge.set(edge.id, sides);
    const sourceCenter = boxCenter(sourceBox);
    const targetCenter = boxCenter(targetBox);
    const horizontalSource = sides.source === "left" || sides.source === "right";
    const horizontalTarget = sides.target === "left" || sides.target === "right";
    addGroupEntry({
      edgeId: edge.id,
      role: "source",
      nodeId: edge.source_node_id,
      side: sides.source,
      lane: horizontalSource ? targetCenter.y : targetCenter.x,
      tie: horizontalSource ? targetCenter.x : targetCenter.y,
    });
    addGroupEntry({
      edgeId: edge.id,
      role: "target",
      nodeId: edge.target_node_id,
      side: sides.target,
      lane: horizontalTarget ? sourceCenter.y : sourceCenter.x,
      tie: horizontalTarget ? sourceCenter.x : sourceCenter.y,
    });
  }

  const nodePorts = new Map<string, PortHandle[]>();
  const endpoints = new Map<string, EndpointPort>();

  for (const entries of groups.values()) {
    entries.sort(
      (a, b) =>
        a.lane - b.lane ||
        a.tie - b.tie ||
        compareStrings(a.edgeId, b.edgeId),
    );
    const count = entries.length;
    const roleCounts: Record<"source" | "target", number> = {
      source: 0,
      target: 0,
    };
    entries.forEach((entry, index) => {
      const offset = (index + 1) / (count + 1);
      const roleIndex = roleCounts[entry.role];
      roleCounts[entry.role] = roleIndex + 1;
      const handleId =
        entry.role === "source"
          ? sourceHandleId(entry.side, roleIndex)
          : targetHandleId(entry.side, roleIndex);
      const ports = nodePorts.get(entry.nodeId) ?? [];
      ports.push({
        id: handleId,
        type: entry.role,
        side: entry.side,
        offset,
      });
      nodePorts.set(entry.nodeId, ports);
      endpoints.set(`${entry.edgeId}\u0000${entry.role}`, {
        side: entry.side,
        offset,
        handleId,
      });
    });
  }

  for (const ports of nodePorts.values()) {
    ports.sort(
      (a, b) =>
        SIDE_ORDER[a.side] - SIDE_ORDER[b.side] ||
        a.offset - b.offset ||
        compareStrings(a.type, b.type) ||
        compareStrings(a.id, b.id),
    );
  }

  const edgePorts = new Map<string, EdgePortAssignment>();
  for (const edge of document.edges) {
    const sides = sidesByEdge.get(edge.id);
    const source = endpoints.get(`${edge.id}\u0000source`);
    const target = endpoints.get(`${edge.id}\u0000target`);
    if (sides === undefined || source === undefined || target === undefined) {
      continue;
    }
    edgePorts.set(edge.id, {
      sourceSide: sides.source,
      targetSide: sides.target,
      sourceOffset: source.offset,
      targetOffset: target.offset,
      sourceHandleId: source.handleId,
      targetHandleId: target.handleId,
    });
  }

  return { nodePorts, edgePorts, boxes };
}

function portPoint(
  box: NodeBox,
  side: HandleSide,
  offset: number,
): Point {
  switch (side) {
    case "left":
      return { x: box.x, y: box.y + box.height * offset };
    case "right":
      return { x: box.x + box.width, y: box.y + box.height * offset };
    case "top":
      return { x: box.x + box.width * offset, y: box.y };
    case "bottom":
      return { x: box.x + box.width * offset, y: box.y + box.height };
  }
}

const INTERACTION_LABEL: Record<InteractionPattern, string> = {
  synchronous: "synchronous",
  asynchronous: "asynchronous",
  streaming: "streaming",
  custom: "custom",
  unspecified: "unspecified",
};

/**
 * Carries React Flow's measured node dimensions onto freshly derived nodes.
 * Adopting a node object without `measured` discards the internal size and
 * handle bounds, which leaves the node hidden until it happens to resize.
 */
export function preserveNodeMeasurements(
  derived: CanvasNode[],
  current: CanvasNode[],
): CanvasNode[] {
  const measuredById = new Map(
    current.map((node) => [node.id, node.measured] as const),
  );
  return derived.map((node) => {
    const measured = measuredById.get(node.id);
    return measured === undefined ? node : { ...node, measured };
  });
}

export function toFlowNodes(
  document: GraphDocument,
  layout: GraphLayout,
  selection: CanvasSelection | null,
  highlight: CanvasHighlight,
  selectedNodeIds?: string[],
  options?: CanvasDerivationOptions,
): CanvasNode[] {
  const highlighted = new Set(highlight.nodes);
  const selected = new Set(
    selectedNodeIds ??
      (selection?.kind === "node" ? [selection.id] : []),
  );
  const portLayout =
    options?.portLayout ??
    computePortLayout(document, layout, options?.nodeSizes);
  return document.nodes.map((node) => {
    const position = layout.positions[node.id] ?? { x: 0, y: 0 };
    return {
      id: node.id,
      type: "groundwork" as const,
      position: { x: position.x, y: position.y },
      data: {
        node,
        highlighted: highlighted.has(node.id),
        ports: portLayout.nodePorts.get(node.id) ?? [],
      },
      selected: selected.has(node.id),
      ariaLabel: `Component: ${node.label}. Role: ${displayRole(node)}.`,
      className: "gw-node",
      draggable: true,
      deletable: true,
    };
  });
}

export function edgeAriaLabel(
  edge: GraphEdge,
  document: GraphDocument,
): string {
  const labels = new Map(document.nodes.map((node) => [node.id, node.label]));
  const source = labels.get(edge.source_node_id) ?? edge.source_node_id;
  const target = labels.get(edge.target_node_id) ?? edge.target_node_id;
  const name = edge.label ? ` ${edge.label},` : "";
  const pattern =
    edge.interaction_pattern === "custom"
      ? edge.custom_interaction_name ?? "custom"
      : INTERACTION_LABEL[edge.interaction_pattern];
  return `Connection${name} from ${source} to ${target}, ${pattern}.`;
}

function pairKey(edge: GraphEdge): string {
  const [first, second] = [edge.source_node_id, edge.target_node_id].sort();
  return `${first}\u0000${second}`;
}

function directionSign(edge: GraphEdge): 1 | -1 {
  return edge.source_node_id <= edge.target_node_id ? 1 : -1;
}

function sharedPairNormal(
  edge: GraphEdge,
  layout: GraphLayout | undefined,
): LaneNormal | null {
  if (layout === undefined) {
    return null;
  }
  const [firstId, secondId] = [edge.source_node_id, edge.target_node_id].sort();
  const first = firstId === undefined ? undefined : layout.positions[firstId];
  const second = secondId === undefined ? undefined : layout.positions[secondId];
  if (first === undefined || second === undefined) {
    return null;
  }
  const dx = second.x - first.x;
  const dy = second.y - first.y;
  const length = Math.hypot(dx, dy);
  if (length === 0) {
    return null;
  }
  return {
    x: dy === 0 ? 0 : -dy / length,
    y: dx === 0 ? 0 : dx / length,
  };
}

export function toFlowEdges(
  document: GraphDocument,
  selection: CanvasSelection | null,
  highlight: CanvasHighlight,
  selectedEdgeIds?: string[],
  layout?: GraphLayout,
  options?: CanvasDerivationOptions,
): CanvasFlowEdge[] {
  const highlighted = new Set(highlight.edges);
  const selected = new Set(
    selectedEdgeIds ??
      (selection?.kind === "edge" ? [selection.id] : []),
  );
  const parallelGroups = new Map<string, GraphEdge[]>();
  for (const edge of document.edges) {
    /*
     * Group both directions between two nodes. The geometry normal flips with
     * edge direction, so multiply the lane position by the direction sign to
     * keep opposite-direction edges on distinct sides instead of overlapping.
     */
    const key = pairKey(edge);
    const group = parallelGroups.get(key);
    if (group === undefined) {
      parallelGroups.set(key, [edge]);
    } else {
      group.push(edge);
    }
  }
  const laneByEdgeId = new Map<string, number>();
  const labelByEdgeId = new Map<string, number>();
  const laneNormalByEdgeId = new Map<string, LaneNormal | null>();
  for (const group of parallelGroups.values()) {
    /*
     * Same-direction groups keep the original lane order. Mixed-direction
     * groups use a shared node-pair reference normal so lanes and labels stay
     * on a consistent visual side regardless of handle or node-id ordering.
     */
    const mixed = group.some(
      (edge) => directionSign(edge) !== directionSign(group[0]),
    );
    const reference = mixed ? sharedPairNormal(group[0], layout) : null;
    const labelSign = reference !== null && reference.y < 0 ? -1 : 1;
    group.forEach((edge, index) => {
      const visualOffset = parallelLaneOffset(index, group.length);
      laneByEdgeId.set(edge.id, visualOffset);
      labelByEdgeId.set(edge.id, visualOffset * labelSign);
      laneNormalByEdgeId.set(edge.id, reference);
    });
  }
  const portLayout =
    options?.portLayout ??
    computePortLayout(
      document,
      layout ?? { schema_version: 1, positions: {} },
      options?.nodeSizes,
    );
  const liveBoxes =
    layout === undefined
      ? portLayout.boxes
      : computeNodeBoxes(document, layout, options?.nodeSizes);
  const prepared = document.edges.map((edge) => {
    const assignment = portLayout.edgePorts.get(edge.id);
    const sourceSide = assignment?.sourceSide ?? "right";
    const targetSide = assignment?.targetSide ?? "left";
    let labelRequest: EdgeLabelRequest | null = null;
    if (
      layout !== undefined &&
      edge.label !== null &&
      edge.label.trim().length > 0 &&
      assignment !== undefined
    ) {
      const sourceBox = liveBoxes.get(edge.source_node_id);
      const targetBox = liveBoxes.get(edge.target_node_id);
      if (sourceBox !== undefined && targetBox !== undefined) {
        const sourcePoint = portPoint(
          sourceBox,
          sourceSide,
          assignment.sourceOffset,
        );
        const targetPoint = portPoint(
          targetBox,
          targetSide,
          assignment.targetOffset,
        );
        const laneNormal = laneNormalByEdgeId.get(edge.id) ?? null;
        labelRequest = {
          id: edge.id,
          label: edge.label,
          sourceX: sourcePoint.x,
          sourceY: sourcePoint.y,
          sourcePosition: positionForSide(sourceSide),
          targetX: targetPoint.x,
          targetY: targetPoint.y,
          targetPosition: positionForSide(targetSide),
          laneOffset: laneByEdgeId.get(edge.id) ?? 0,
          labelOffset: labelByEdgeId.get(edge.id) ?? 0,
          laneNormal: laneNormal ?? undefined,
        };
      }
    }
    return {
      edge,
      assignment,
      sourceSide,
      targetSide,
      labelRequest,
      isHighlighted: highlighted.has(edge.id),
      isSelected: selected.has(edge.id),
    };
  });
  const labelPlacements =
    layout === undefined
      ? new Map<string, Point>()
      : placeEdgeLabels(
          prepared
            .map((entry) => entry.labelRequest)
            .filter((request): request is EdgeLabelRequest => request !== null),
          [...liveBoxes.values()],
        );
  return prepared.map((entry) => {
    const {
      edge,
      assignment,
      sourceSide,
      targetSide,
      isHighlighted,
      isSelected,
    } = entry;
    return {
      id: edge.id,
      type: "groundwork" as const,
      source: edge.source_node_id,
      target: edge.target_node_id,
      sourceHandle: assignment?.sourceHandleId ?? sourceHandleId(sourceSide, 0),
      targetHandle: assignment?.targetHandleId ?? targetHandleId(targetSide, 0),
      data: {
        edge,
        highlighted: isHighlighted,
        parallelOffset: laneByEdgeId.get(edge.id) ?? 0,
        labelOffset: labelByEdgeId.get(edge.id) ?? 0,
        laneNormal: laneNormalByEdgeId.get(edge.id) ?? null,
        labelPlacement: labelPlacements.get(edge.id) ?? null,
      },
      selected: isSelected,
      ariaLabel: edgeAriaLabel(edge, document),
      markerEnd: {
        type: MarkerType.ArrowClosed,
        width: 12,
        height: 12,
        strokeWidth: 0,
        color: edgeStrokeColor(isSelected, isHighlighted, edge.interaction_pattern),
      },
    };
  });
}

/**
 * Carries the live `selected` flags of `current` onto freshly derived edges.
 *
 * React Flow reports selection changes before the pointer is released, while
 * the committed `selection.edges` prop still lags behind. A geometry-only
 * refresh (edge rerouting during a node drag, or a new box selection that
 * first clears the previous selection) must therefore keep the live flags in
 * both directions: dropping a live `selected: true` loses provisional picks,
 * and dropping a live `selected: false` restores an edge that React Flow
 * just deselected, so `onSelectionEnd` would report an edge outside the
 * selection rectangle. Commits that change `selection.edges` bypass this and
 * adopt the derived flags. Edges absent from `current` (for example a
 * just-inserted connection before its selection commit) fall back to the
 * derived flags.
 */
export function preserveEdgeSelection(
  derived: CanvasFlowEdge[],
  current: CanvasFlowEdge[],
): CanvasFlowEdge[] {
  const currentFlags = new Map(
    current.map((edge) => [edge.id, edge.selected] as const),
  );
  if (currentFlags.size === 0) {
    return derived;
  }
  return derived.map((edge) => {
    const selected = currentFlags.get(edge.id);
    return selected !== undefined && selected !== edge.selected
      ? { ...edge, selected }
      : edge;
  });
}

export function selectionFromIds(
  nodeIds: string[],
  edgeIds: string[],
): CanvasSelection | null {
  if (nodeIds.length > 0) {
    return { kind: "node", id: nodeIds[nodeIds.length - 1] as string };
  }
  if (edgeIds.length > 0) {
    return { kind: "edge", id: edgeIds[edgeIds.length - 1] as string };
  }
  return null;
}

export interface CanvasSelectionTarget {
  kind: "node" | "edge";
  id: string;
}

/**
 * Applies an element activation to a selection. Plain activation selects
 * only the target; Ctrl/Cmd (additive) activation toggles it while keeping
 * the rest of the selection. Clicks and keyboard activation share this so
 * both stay identical.
 */
export function applySelectionTarget(
  selection: CanvasSelectionState,
  target: CanvasSelectionTarget,
  additive: boolean,
): CanvasSelectionState {
  if (target.kind === "node") {
    if (!additive) {
      return { nodes: [target.id], edges: [] };
    }
    return {
      nodes: selection.nodes.includes(target.id)
        ? selection.nodes.filter((id) => id !== target.id)
        : [...selection.nodes, target.id],
      edges: selection.edges,
    };
  }
  if (!additive) {
    return { nodes: [], edges: [target.id] };
  }
  return {
    nodes: selection.nodes,
    edges: selection.edges.includes(target.id)
      ? selection.edges.filter((id) => id !== target.id)
      : [...selection.edges, target.id],
  };
}

/**
 * Maps a focused element inside the canvas to the node or edge wrapper that
 * owns it. Used by both keyboard activation and focus spotlighting so they
 * agree on what counts as focusing a canvas element.
 */
export function canvasElementTarget(
  target: EventTarget | null,
): CanvasSelectionTarget | null {
  if (!(target instanceof Element)) {
    return null;
  }
  const nodeWrapper = target.closest(".react-flow__node");
  if (nodeWrapper !== null) {
    const id = nodeWrapper.getAttribute("data-id");
    return id === null ? null : { kind: "node", id };
  }
  const edgeWrapper = target.closest(".react-flow__edge");
  if (edgeWrapper !== null) {
    const id = edgeWrapper.getAttribute("data-id");
    return id === null ? null : { kind: "edge", id };
  }
  return null;
}

/**
 * Maps Enter/Space pressed on a focused canvas element to the node or edge
 * that activation targets. React Flow makes node and edge wrappers focusable
 * and toggles its own selection flags for these keys, but the Selection
 * Inspector opens only from application-level selection, so callers forward
 * the returned target (spec §4 canvas behavior: expose accessible keyboard
 * and selection behavior for core operations). Returns null for other keys,
 * elements outside element wrappers, and wrappers without an id.
 */
export function keyboardSelectionTarget(
  event: Pick<ReactKeyboardEvent<HTMLDivElement>, "key"> & {
    target: EventTarget | null;
  },
): CanvasSelectionTarget | null {
  if (event.key !== "Enter" && event.key !== " ") {
    return null;
  }
  return canvasElementTarget(event.target);
}
