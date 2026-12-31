import {
  MarkerType,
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
  NodePosition,
} from "../../contracts";
import type { CanvasHighlight } from "../../lib/graph";
import { displayRole } from "../../lib/graph";
import { parallelLaneOffset, type LaneNormal } from "./edgeGeometry";

export interface CanvasNodeData extends Record<string, unknown> {
  node: GraphNode;
  highlighted: boolean;
}

export interface CanvasEdgeData extends Record<string, unknown> {
  edge: GraphEdge;
  highlighted: boolean;
  parallelOffset: number;
  labelOffset: number;
  laneNormal: LaneNormal | null;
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

export function sourceHandleId(side: HandleSide): string {
  return `source-${side}`;
}

export function targetHandleId(side: HandleSide): string {
  return `target-${side}`;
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

export function edgeHandleSides(
  source: NodePosition | undefined,
  target: NodePosition | undefined,
): { source: HandleSide; target: HandleSide } {
  if (source === undefined || target === undefined) {
    return { source: "right", target: "left" };
  }
  const dx = target.x - source.x;
  const dy = target.y - source.y;
  if (Math.abs(dx) >= Math.abs(dy)) {
    return dx >= 0
      ? { source: "right", target: "left" }
      : { source: "left", target: "right" };
  }
  return dy >= 0
    ? { source: "bottom", target: "top" }
    : { source: "top", target: "bottom" };
}

const INTERACTION_LABEL: Record<InteractionPattern, string> = {
  synchronous: "synchronous",
  asynchronous: "asynchronous",
  streaming: "streaming",
  custom: "custom",
  unspecified: "unspecified",
};

export function toFlowNodes(
  document: GraphDocument,
  layout: GraphLayout,
  selection: CanvasSelection | null,
  highlight: CanvasHighlight,
  selectedNodeIds?: string[],
): CanvasNode[] {
  const highlighted = new Set(highlight.nodes);
  const selected = new Set(
    selectedNodeIds ??
      (selection?.kind === "node" ? [selection.id] : []),
  );
  return document.nodes.map((node) => {
    const position = layout.positions[node.id] ?? { x: 0, y: 0 };
    return {
      id: node.id,
      type: "groundwork" as const,
      position: { x: position.x, y: position.y },
      data: { node, highlighted: highlighted.has(node.id) },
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
  return document.edges.map((edge) => {
    const isHighlighted = highlighted.has(edge.id);
    const isSelected = selected.has(edge.id);
    const sides = edgeHandleSides(
      layout?.positions[edge.source_node_id],
      layout?.positions[edge.target_node_id],
    );
    return {
      id: edge.id,
      type: "groundwork" as const,
      source: edge.source_node_id,
      target: edge.target_node_id,
      sourceHandle: sourceHandleId(sides.source),
      targetHandle: targetHandleId(sides.target),
      data: {
        edge,
        highlighted: isHighlighted,
        parallelOffset: laneByEdgeId.get(edge.id) ?? 0,
        labelOffset: labelByEdgeId.get(edge.id) ?? 0,
        laneNormal: laneNormalByEdgeId.get(edge.id) ?? null,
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
  const target = event.target;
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
