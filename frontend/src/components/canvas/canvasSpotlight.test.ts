import { describe, expect, it } from "vitest";

import type { GraphDocument, GraphEdge, GraphNode } from "../../contracts";
import { spotlightForTarget } from "./canvasSpotlight";

function node(id: string): GraphNode {
  return {
    id,
    role: "service",
    custom_role_name: null,
    label: id,
    technology: null,
    subtitle: null,
    icon_key: null,
    annotations: [],
  };
}

function edge(id: string, source: string, target: string): GraphEdge {
  return {
    id,
    source_node_id: source,
    target_node_id: target,
    label: null,
    protocol: null,
    interaction_pattern: "synchronous",
    custom_interaction_name: null,
    purpose: null,
    annotations: [],
  };
}

const document: GraphDocument = {
  schema_version: 1,
  nodes: [node("a"), node("b"), node("c")],
  edges: [edge("edge_ab", "a", "b"), edge("edge_bc", "b", "c")],
};

describe("spotlightForTarget", () => {
  it("keeps a focused node, its direct neighbors, and incident edges", () => {
    const spotlight = spotlightForTarget(document, { kind: "node", id: "b" });
    expect(spotlight).not.toBeNull();
    expect([...(spotlight?.nodes ?? [])].sort()).toEqual(["a", "b", "c"]);
    expect([...(spotlight?.edges ?? [])].sort()).toEqual([
      "edge_ab",
      "edge_bc",
    ]);
  });

  it("keeps only the focused edge and its endpoint nodes", () => {
    const spotlight = spotlightForTarget(document, {
      kind: "edge",
      id: "edge_ab",
    });
    expect([...(spotlight?.nodes ?? [])].sort()).toEqual(["a", "b"]);
    expect([...(spotlight?.edges ?? [])].sort()).toEqual(["edge_ab"]);
  });

  it("returns null for no target or a missing element", () => {
    expect(spotlightForTarget(document, null)).toBeNull();
    expect(
      spotlightForTarget(document, { kind: "node", id: "missing" }),
    ).toBeNull();
    expect(
      spotlightForTarget(document, { kind: "edge", id: "missing" }),
    ).toBeNull();
  });
});
