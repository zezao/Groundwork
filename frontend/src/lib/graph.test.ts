import { describe, expect, it } from "vitest";

import type { ArtifactRef, GraphNode } from "../contracts";
import {
  createEdge,
  createNode,
  emptyGraphState,
  gateMessage,
  highlightFromArtifactRefs,
  insertEdge,
  insertNode,
  moveNode,
  moveNodes,
  nextPosition,
  removeNodes,
  serializableGraph,
  setNode,
  type GraphState,
} from "./graph";

const service: GraphNode = {
  id: "node_1",
  role: "service",
  custom_role_name: null,
  label: "Redirect service",
  technology: "Node",
  subtitle: null,
  icon_key: null,
  annotations: [],
};

const database: GraphNode = {
  id: "node_2",
  role: "database",
  custom_role_name: null,
  label: "Link store",
  technology: null,
  subtitle: null,
  icon_key: null,
  annotations: [],
};

function stateWithNodes(): GraphState {
  return {
    document: {
      schema_version: 1,
      nodes: [service, database],
      edges: [],
    },
    layout: {
      schema_version: 1,
      positions: { node_1: { x: 100, y: 80 }, node_2: { x: 320, y: 80 } },
    },
  };
}

describe("graph domain operations", () => {
  it("creates a role-first node with a stable id and default label", () => {
    const node = createNode(emptyGraphState().document, "cache");
    expect(node.id).toBe("node_1");
    expect(node.role).toBe("cache");
    expect(node.label).toBe("Cache");
    expect(node.custom_role_name).toBeNull();
  });

  it("requires a custom role name for a custom node", () => {
    const node = createNode(emptyGraphState().document, "custom", {
      customRoleName: "Image resizer",
    });
    expect(node.role).toBe("custom");
    expect(node.custom_role_name).toBe("Image resizer");
    expect(node.label).toBe("Image resizer");
  });

  it("inserts a node and its layout position", () => {
    const state = insertNode(emptyGraphState(), service, { x: 10, y: 20 });
    expect(state.document.nodes).toHaveLength(1);
    expect(state.layout.positions.node_1).toEqual({ x: 10, y: 20 });
  });

  it("treats a move as presentation-only and a field edit as semantics", () => {
    const before = stateWithNodes();
    const moved = moveNode(before, "node_1", { x: 200, y: 140 });
    expect(moved.document).toBe(before.document);
    expect(moved.layout).not.toBe(before.layout);
    expect(moved.layout.positions.node_1).toEqual({ x: 200, y: 140 });

    const edited = setNode(moved, "node_1", { label: "Shortener" });
    expect(edited.document).not.toBe(moved.document);
    expect(edited.layout).toBe(moved.layout);
    expect(edited.document.nodes[0]?.label).toBe("Shortener");
  });

  it("moves a group of selected components in one presentation update", () => {
    const before = stateWithNodes();
    const moved = moveNodes(before, [
      { id: "node_1", position: { x: 150, y: 100 } },
      { id: "node_2", position: { x: 370, y: 100 } },
    ]);
    expect(moved.document).toBe(before.document);
    expect(moved.layout.positions.node_1).toEqual({ x: 150, y: 100 });
    expect(moved.layout.positions.node_2).toEqual({ x: 370, y: 100 });
    expect(moveNodes(before, [])).toBe(before);
  });

  it("creates an unspecified edge and rejects a self connection", () => {
    const before = stateWithNodes();
    const edge = createEdge(before.document, "node_1", "node_2");
    expect(edge.interaction_pattern).toBe("unspecified");
    expect(edge.protocol).toBeNull();

    const connected = insertEdge(before, edge);
    expect(connected.document.edges).toHaveLength(1);

    const self = createEdge(connected.document, "node_1", "node_1");
    expect(insertEdge(connected, self)).toBe(connected);
  });

  it("removes connected edges and layout entries with a node", () => {
    const connected = insertEdge(
      stateWithNodes(),
      createEdge(stateWithNodes().document, "node_1", "node_2"),
    );
    const pruned = removeNodes(connected, ["node_2"]);
    expect(pruned.document.nodes).toHaveLength(1);
    expect(pruned.document.edges).toHaveLength(0);
    expect(pruned.layout.positions.node_2).toBeUndefined();
  });

  it("normalizes custom values and drops dangling or self edges before saving", () => {
    const state = stateWithNodes();
    state.document.nodes = [
      {
        ...service,
        custom_role_name: null,
        label: "  Redirect service  ",
        technology: "   ",
        annotations: ["  note  ", "  "],
      },
      {
        ...database,
        role: "custom",
        custom_role_name: "",
        label: "",
      },
    ];
    state.document.edges = [
      {
        ...createEdge(state.document, "node_1", "node_2"),
        label: "  ",
        protocol: { kind: "custom", custom_name: " " },
        interaction_pattern: "custom",
        custom_interaction_name: "",
        annotations: ["  "],
      },
      {
        ...createEdge(state.document, "node_1", "node_1"),
        id: "edge_self",
      },
      {
        ...createEdge(state.document, "node_1", "missing"),
        id: "edge_missing",
      },
    ];

    const saved = serializableGraph(state);
    expect(saved.document.nodes[0]?.label).toBe("Redirect service");
    expect(saved.document.nodes[0]?.technology).toBeNull();
    expect(saved.document.nodes[0]?.annotations).toEqual(["note"]);
    expect(saved.document.nodes[1]?.custom_role_name).toBe("Custom");
    expect(saved.document.nodes[1]?.label).toBe("Custom");
    expect(saved.document.edges).toHaveLength(1);
    expect(saved.document.edges[0]?.protocol).toEqual({
      kind: "custom",
      custom_name: "Custom",
    });
    expect(saved.document.edges[0]?.custom_interaction_name).toBe("Custom");
  });

  it("places automatically added components on a grid rows apart enough for bounded cards", () => {
    const state = emptyGraphState();
    const positions = [0, 1, 2, 3, 4].map((index) => {
      const grown: GraphState = {
        document: {
          ...state.document,
          nodes: Array.from({ length: index }, (_, slot) => ({
            ...service,
            id: `node_${slot + 1}`,
          })),
        },
        layout: state.layout,
      };
      return nextPosition(grown);
    });

    expect(positions.slice(0, 3).map((position) => position.y)).toEqual([
      120, 120, 120,
    ]);
    // Row 2 starts a full card height below row 1, so two-line-clamped cards
    // (at most ~168px tall) never overlap an automatically placed neighbor.
    expect(positions[3]?.y).toBe(300);
    expect(positions[3]?.x).toBe(positions[0]?.x);
    expect(positions[4]?.y).toBe(300);
  });
});

describe("contextual highlight and gate helpers", () => {
  it("maps graph artifact refs to node and edge highlight ids", () => {
    const refs: ArtifactRef[] = [
      { artifact_type: "graph_node", artifact_id: "node_1", field: null },
      { artifact_type: "graph_edge", artifact_id: "edge_1", field: null },
      { artifact_type: "requirement", artifact_id: "fr_1", field: null },
    ];
    expect(highlightFromArtifactRefs(refs)).toEqual({
      nodes: ["node_1"],
      edges: ["edge_1"],
    });
  });

  it("turns deterministic gate codes into neutral wording", () => {
    expect(
      gateMessage(
        "graph.no_connected_component",
        "graph has no connected component",
      ),
    ).toContain("Connect at least two components");
    expect(gateMessage("graph.unknown", "fallback text")).toBe("fallback text");
  });
});
