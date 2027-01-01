import { createContext, useContext } from "react";

import type { GraphDocument } from "../../contracts";

/**
 * The node and edge IDs kept at full strength during a transient spotlight.
 * `null` means the whole diagram is at rest.
 */
export interface CanvasSpotlight {
  nodes: ReadonlySet<string>;
  edges: ReadonlySet<string>;
}

export interface CanvasSpotlightTarget {
  kind: "node" | "edge";
  id: string;
}

export const CanvasSpotlightContext =
  createContext<CanvasSpotlight | null>(null);

export function useCanvasSpotlight(): CanvasSpotlight | null {
  return useContext(CanvasSpotlightContext);
}

/**
 * Spotlighting a node keeps it, its direct neighbors, and every incident edge
 * at full strength. Spotlighting an edge keeps just that edge and its two
 * endpoint nodes. Everything else stays visible but dimmed.
 */
export function spotlightForTarget(
  document: GraphDocument,
  target: CanvasSpotlightTarget | null,
): CanvasSpotlight | null {
  if (target === null) {
    return null;
  }
  if (target.kind === "node") {
    if (!document.nodes.some((node) => node.id === target.id)) {
      return null;
    }
    const nodes = new Set<string>([target.id]);
    const edges = new Set<string>();
    for (const edge of document.edges) {
      if (
        edge.source_node_id === target.id ||
        edge.target_node_id === target.id
      ) {
        edges.add(edge.id);
        nodes.add(edge.source_node_id);
        nodes.add(edge.target_node_id);
      }
    }
    return { nodes, edges };
  }
  const edge = document.edges.find((entry) => entry.id === target.id);
  if (edge === undefined) {
    return null;
  }
  return {
    nodes: new Set([edge.source_node_id, edge.target_node_id]),
    edges: new Set([edge.id]),
  };
}

export interface SpotlightCandidates {
  hovered: CanvasSpotlightTarget | null;
  focused: CanvasSpotlightTarget | null;
  selection: CanvasSpotlightTarget | null;
}

/**
 * Resolves the first candidate that still exists in the document, so a stale
 * hovered ID left behind by a deleted element cannot mask focus or selection.
 */
export function resolveSpotlight(
  document: GraphDocument,
  candidates: SpotlightCandidates,
): CanvasSpotlight | null {
  return (
    spotlightForTarget(document, candidates.hovered) ??
    spotlightForTarget(document, candidates.focused) ??
    spotlightForTarget(document, candidates.selection)
  );
}
