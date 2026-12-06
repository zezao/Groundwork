import {
  MarkerType,
  type Edge,
  type Node,
} from "@xyflow/react";

import type {
  GraphDocument,
  GraphEdge,
  GraphLayout,
  GraphNode,
  InteractionPattern,
} from "../../contracts";
import type { CanvasHighlight } from "../../lib/graph";
import { displayRole } from "../../lib/graph";

export interface CanvasNodeData extends Record<string, unknown> {
  node: GraphNode;
  highlighted: boolean;
}

export interface CanvasEdgeData extends Record<string, unknown> {
  edge: GraphEdge;
  highlighted: boolean;
}

export type CanvasNode = Node<CanvasNodeData, "groundwork">;
export type CanvasFlowEdge = Edge<CanvasEdgeData, "groundwork">;

export interface CanvasSelection {
  kind: "node" | "edge";
  id: string;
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

export function edgeStrokeColor(
  selected: boolean,
  highlighted: boolean,
): string {
  if (selected) {
    return "var(--gw-primary)";
  }
  if (highlighted) {
    return "var(--gw-info)";
  }
  return "var(--gw-on-surface-variant)";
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
): CanvasNode[] {
  const highlighted = new Set(highlight.nodes);
  return document.nodes.map((node) => {
    const position = layout.positions[node.id] ?? { x: 0, y: 0 };
    return {
      id: node.id,
      type: "groundwork" as const,
      position: { x: position.x, y: position.y },
      data: { node, highlighted: highlighted.has(node.id) },
      selected: selection?.kind === "node" && selection.id === node.id,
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

export function toFlowEdges(
  document: GraphDocument,
  selection: CanvasSelection | null,
  highlight: CanvasHighlight,
): CanvasFlowEdge[] {
  const highlighted = new Set(highlight.edges);
  return document.edges.map((edge) => {
    const isHighlighted = highlighted.has(edge.id);
    const isSelected = selection?.kind === "edge" && selection.id === edge.id;
    return {
      id: edge.id,
      type: "groundwork" as const,
      source: edge.source_node_id,
      target: edge.target_node_id,
      data: { edge, highlighted: isHighlighted },
      selected: isSelected,
      ariaLabel: edgeAriaLabel(edge, document),
      markerEnd: {
        type: MarkerType.ArrowClosed,
        width: 16,
        height: 16,
        color: isSelected
          ? "var(--gw-primary)"
          : isHighlighted
            ? "var(--gw-info)"
            : "var(--gw-on-surface-variant)",
      },
    };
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
