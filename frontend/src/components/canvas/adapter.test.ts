import { Position } from "@xyflow/react";
import { describe, expect, it } from "vitest";

import type { GraphDocument, GraphEdge, GraphLayout, GraphNode } from "../../contracts";
import { NO_HIGHLIGHT } from "../../lib/graph";
import {
  edgeAriaLabel,
  edgeDashArray,
  edgeStrokeColor,
  preserveEdgeSelection,
  preserveNodeMeasurements,
  applySelectionTarget,
  keyboardSelectionTarget,
  toFlowEdges,
  toFlowNodes,
} from "./adapter";
import { PARALLEL_EDGE_SPACING, edgePath, labelRect } from "./edgeGeometry";

const service: GraphNode = {
  id: "node_1",
  role: "service",
  custom_role_name: null,
  label: "Redirect service",
  technology: "Node",
  subtitle: null,
  icon_key: "server",
  annotations: [],
};

const database: GraphNode = {
  id: "node_2",
  role: "database",
  custom_role_name: null,
  label: "Link store",
  technology: "Postgres",
  subtitle: null,
  icon_key: null,
  annotations: [],
};

const edge: GraphEdge = {
  id: "edge_1",
  source_node_id: "node_1",
  target_node_id: "node_2",
  label: "Read link",
  protocol: { kind: "sql", custom_name: null },
  interaction_pattern: "synchronous",
  custom_interaction_name: null,
  purpose: "Look up the target URL",
  annotations: [],
};

const document: GraphDocument = {
  schema_version: 1,
  nodes: [service, database],
  edges: [edge],
};

const layout: GraphLayout = {
  schema_version: 1,
  positions: { node_1: { x: 40, y: 60 }, node_2: { x: 280, y: 60 } },
};

describe("React Flow adapter", () => {
  it("maps canonical nodes to positioned React Flow nodes", () => {
    const nodes = toFlowNodes(document, layout, null, NO_HIGHLIGHT);
    expect(nodes).toHaveLength(2);
    expect(nodes[0]).toMatchObject({
      id: "node_1",
      type: "groundwork",
      position: { x: 40, y: 60 },
      selected: false,
      data: { node: service, highlighted: false },
    });
  });

  it("applies selection and contextual highlight without touching the document", () => {
    const nodes = toFlowNodes(
      document,
      layout,
      { kind: "node", id: "node_2" },
      { nodes: ["node_1"], edges: [] },
    );
    expect(nodes[0]?.data.highlighted).toBe(true);
    expect(nodes[0]?.selected).toBe(false);
    expect(nodes[1]?.selected).toBe(true);
    expect(document.nodes[1]).toBe(database);
  });

  it("marks every id in a multi-selection as selected", () => {
    const nodes = toFlowNodes(document, layout, null, NO_HIGHLIGHT, [
      "node_1",
      "node_2",
    ]);
    expect(nodes.map((node) => node.selected)).toEqual([true, true]);

    const edges = toFlowEdges(document, null, NO_HIGHLIGHT, ["edge_1"]);
    expect(edges[0]?.selected).toBe(true);
  });

  it("keeps measured node dimensions when derived nodes change", () => {
    const derived = toFlowNodes(document, layout, null, NO_HIGHLIGHT);
    const measured = { width: 208, height: 124 };
    const current = derived.map((node, index) =>
      index === 0 ? { ...node, measured } : node,
    );
    const next = preserveNodeMeasurements(derived, current);
    expect(next[0]?.measured).toEqual(measured);
    expect(next[1]?.measured).toBeUndefined();
    expect(next).not.toBe(derived);
  });

  it("maps edges with the direction convention in the accessible label", () => {
    const edges = toFlowEdges(document, null, NO_HIGHLIGHT);
    expect(edges).toHaveLength(1);
    expect(edges[0]).toMatchObject({
      id: "edge_1",
      source: "node_1",
      target: "node_2",
      type: "groundwork",
      data: { edge, highlighted: false },
    });
    expect(edges[0]?.ariaLabel).toBe(
      "Connection Read link, from Redirect service to Link store, synchronous.",
    );
    expect(edgeAriaLabel(edge, document)).toContain(
      "from Redirect service to Link store",
    );
  });

  it("assigns separate visual lanes to edges in both directions", () => {
    const parallel = {
      ...edge,
      id: "edge_2",
      label: "Write link",
    };
    const reverse = {
      ...edge,
      id: "edge_3",
      source_node_id: "node_2",
      target_node_id: "node_1",
      label: "Push rule version",
    };
    const edges = toFlowEdges(
      { ...document, edges: [edge, parallel, reverse] },
      null,
      NO_HIGHLIGHT,
      undefined,
      layout,
    );

    expect(edges.map((entry) => entry.data?.parallelOffset)).toEqual([
      -PARALLEL_EDGE_SPACING,
      0,
      PARALLEL_EDGE_SPACING,
    ]);
    expect(edges.map((entry) => entry.data?.labelOffset)).toEqual([
      -PARALLEL_EDGE_SPACING,
      0,
      PARALLEL_EDGE_SPACING,
    ]);
    expect(edges.map((entry) => entry.data?.laneNormal)).toEqual([
      { x: 0, y: 1 },
      { x: 0, y: 1 },
      { x: 0, y: 1 },
    ]);
  });

  it("keeps labels aligned with paths for descending-id same-direction edges", () => {
    const read = {
      ...edge,
      id: "edge_read",
      source_node_id: "node_2",
      target_node_id: "node_1",
      label: "Read link",
    };
    const write = {
      ...read,
      id: "edge_write",
      label: "Write link",
    };
    const edges = toFlowEdges(
      { ...document, edges: [read, write] },
      null,
      NO_HIGHLIGHT,
    );
    const geometries = edges.map((entry) =>
      edgePath({
        sourceX: 176,
        sourceY: 174,
        sourcePosition: Position.Right,
        targetX: 440,
        targetY: 174,
        targetPosition: Position.Left,
        laneOffset: entry.data?.parallelOffset ?? 0,
        labelOffset: entry.data?.labelOffset ?? 0,
        laneNormal: entry.data?.laneNormal ?? undefined,
      }),
    );
    const pathMidpoints = geometries.map((geometry) => {
      const [source, target] = (geometry.path.split(" C")[1] ?? "").split(" ");
      const [, sourceControlY] = (source ?? "").split(",").map(Number);
      const [, targetControlY] = (target ?? "").split(",").map(Number);
      return 0.125 * 174 * 2 + 0.375 * (sourceControlY ?? 0) + 0.375 * (targetControlY ?? 0);
    });

    expect(geometries.map((entry) => entry.labelY - 14)).toHaveLength(2);
    geometries.forEach((geometry, index) => {
      const labelY = geometry.labelY - 14;
      const ownPathY = pathMidpoints[index] ?? Number.NaN;
      const otherPathY = pathMidpoints[1 - index] ?? Number.NaN;
      expect(Math.abs(labelY - ownPathY)).toBeLessThan(
        Math.abs(labelY - otherPathY),
      );
    });
  });

  it("recomputes the shared normal when live node positions change", () => {
    const forward = {
      ...edge,
      id: "edge_forward",
      source_node_id: "node_2",
      target_node_id: "node_1",
    };
    const reverse = {
      ...forward,
      id: "edge_reverse",
      source_node_id: "node_1",
      target_node_id: "node_2",
    };
    const graph = { ...document, edges: [forward, reverse] };

    const horizontal = toFlowEdges(
      graph,
      null,
      NO_HIGHLIGHT,
      undefined,
      {
        schema_version: 1,
        positions: {
          node_1: { x: 0, y: 0 },
          node_2: { x: 440, y: 0 },
        },
      },
    );
    const vertical = toFlowEdges(
      graph,
      null,
      NO_HIGHLIGHT,
      undefined,
      {
        schema_version: 1,
        positions: {
          node_1: { x: 0, y: 0 },
          node_2: { x: 0, y: 400 },
        },
      },
    );

    expect(horizontal[0]?.data?.laneNormal).toEqual({ x: 0, y: 1 });
    expect(vertical[0]?.data?.laneNormal).toEqual({ x: -1, y: 0 });
    expect(vertical.map((entry) => entry.data?.labelOffset)).toEqual([
      -PARALLEL_EDGE_SPACING / 2,
      PARALLEL_EDGE_SPACING / 2,
    ]);
  });

  it("keeps labels aligned with paths for mixed-direction edges", () => {
    const forward = {
      ...edge,
      id: "edge_forward",
      source_node_id: "node_2",
      target_node_id: "node_1",
      label: "Read cached rule",
    };
    const reverse = {
      ...forward,
      id: "edge_reverse",
      source_node_id: "node_1",
      target_node_id: "node_2",
      label: "Push rule version",
    };
    const edges = toFlowEdges(
      { ...document, edges: [forward, reverse] },
      null,
      NO_HIGHLIGHT,
      undefined,
      layout,
    );
    const geometries = edges.map((entry, index) =>
      edgePath({
        sourceX: index === 0 ? 176 : 616,
        sourceY: 174,
        sourcePosition: Position.Right,
        targetX: index === 0 ? 440 : 0,
        targetY: 174,
        targetPosition: Position.Left,
        laneOffset: entry.data?.parallelOffset ?? 0,
        labelOffset: entry.data?.labelOffset ?? 0,
        laneNormal: entry.data?.laneNormal ?? undefined,
      }),
    );
    const pathMidpoints = geometries.map((geometry) => {
      const [source, target] = (geometry.path.split(" C")[1] ?? "").split(" ");
      const [, sourceControlY] = (source ?? "").split(",").map(Number);
      const [, targetControlY] = (target ?? "").split(",").map(Number);
      return 0.125 * 174 * 2 + 0.375 * (sourceControlY ?? 0) + 0.375 * (targetControlY ?? 0);
    });

    geometries.forEach((geometry, index) => {
      const labelY = geometry.labelY - 14;
      const ownPathY = pathMidpoints[index] ?? Number.NaN;
      const otherPathY = pathMidpoints[1 - index] ?? Number.NaN;
      expect(Math.abs(labelY - ownPathY)).toBeLessThan(
        Math.abs(labelY - otherPathY),
      );
    });
  });

  it("encodes the interaction pattern with line style and matching color", () => {
    expect(edgeDashArray("synchronous")).toBeUndefined();
    expect(edgeDashArray("unspecified")).toBeUndefined();
    expect(edgeDashArray("asynchronous")).toBe("6 4");
    expect(edgeDashArray("streaming")).toBe("1.5 3.5");
    expect(edgeStrokeColor(false, false)).toBe(
      "var(--gw-on-surface-variant)",
    );
    expect(edgeStrokeColor(false, false, "synchronous")).toBe(
      "var(--gw-on-surface)",
    );
    expect(edgeStrokeColor(false, false, "asynchronous")).toBe(
      "var(--gw-primary)",
    );
    expect(edgeStrokeColor(false, false, "streaming")).toBe(
      "var(--gw-info)",
    );
    expect(edgeStrokeColor(true, false, "asynchronous")).toBe(
      "var(--gw-primary)",
    );
    expect(edgeStrokeColor(false, true, "streaming")).toBe("var(--gw-info)");
  });

  it("chooses handles that face the other node", () => {
    const forward = toFlowEdges(
      document,
      null,
      NO_HIGHLIGHT,
      undefined,
      layout,
    )[0];
    expect(forward?.sourceHandle).toBe("source-right-0");
    expect(forward?.targetHandle).toBe("target-left-0");

    const backward = toFlowEdges(
      document,
      null,
      NO_HIGHLIGHT,
      undefined,
      {
        schema_version: 1,
        positions: { node_1: { x: 400, y: 60 }, node_2: { x: 40, y: 60 } },
      },
    )[0];
    expect(backward?.sourceHandle).toBe("source-left-0");
    expect(backward?.targetHandle).toBe("target-right-0");

    const downward = toFlowEdges(
      document,
      null,
      NO_HIGHLIGHT,
      undefined,
      {
        schema_version: 1,
        positions: { node_1: { x: 40, y: 0 }, node_2: { x: 40, y: 400 } },
      },
    )[0];
    expect(downward?.sourceHandle).toBe("source-bottom-0");
    expect(downward?.targetHandle).toBe("target-top-0");

    const upward = toFlowEdges(
      document,
      null,
      NO_HIGHLIGHT,
      undefined,
      {
        schema_version: 1,
        positions: { node_1: { x: 40, y: 400 }, node_2: { x: 40, y: 0 } },
      },
    )[0];
    expect(upward?.sourceHandle).toBe("source-top-0");
    expect(upward?.targetHandle).toBe("target-bottom-0");
  });

  it("uses node centers and measured sizes rather than top-left corners", () => {
    const layoutWithOffset = {
      schema_version: 1,
      positions: { node_1: { x: 0, y: 0 }, node_2: { x: 80, y: 120 } },
    };
    // Top-left comparison treats this as vertical; centers make it horizontal.
    const sizes = {
      node_1: { width: 208, height: 200 },
      node_2: { width: 208, height: 20 },
    };
    const centered = toFlowEdges(
      document,
      null,
      NO_HIGHLIGHT,
      undefined,
      layoutWithOffset,
      { nodeSizes: sizes },
    )[0];
    expect(centered?.sourceHandle).toBe("source-right-0");
    expect(centered?.targetHandle).toBe("target-left-0");

    const fallback = toFlowEdges(
      document,
      null,
      NO_HIGHLIGHT,
      undefined,
      layoutWithOffset,
    )[0];
    expect(fallback?.sourceHandle).toBe("source-bottom-0");
    expect(fallback?.targetHandle).toBe("target-top-0");
  });

  it("spreads incident edges into ordered ports along a shared side", () => {
    const hub: GraphNode = {
      ...service,
      id: "hub",
      label: "Hub",
    };
    const upper: GraphNode = {
      ...database,
      id: "upper",
      label: "Upper",
    };
    const middle: GraphNode = {
      ...database,
      id: "middle",
      label: "Middle",
    };
    const lower: GraphNode = {
      ...database,
      id: "lower",
      label: "Lower",
    };
    const makeEdge = (
      id: string,
      target: string,
      label: string,
    ): GraphEdge => ({
      ...edge,
      id,
      source_node_id: "hub",
      target_node_id: target,
      label,
    });
    const graph: GraphDocument = {
      schema_version: 1,
      nodes: [hub, upper, middle, lower],
      edges: [
        makeEdge("edge_lower", "lower", "To lower"),
        makeEdge("edge_upper", "upper", "To upper"),
        makeEdge("edge_middle", "middle", "To middle"),
      ],
    };
    const portLayout = {
      schema_version: 1,
      positions: {
        hub: { x: 0, y: 200 },
        upper: { x: 400, y: 0 },
        middle: { x: 400, y: 200 },
        lower: { x: 400, y: 400 },
      },
    };
    const edges = toFlowEdges(
      graph,
      null,
      NO_HIGHLIGHT,
      undefined,
      portLayout,
    );
    const byId = new Map(edges.map((entry) => [entry.id, entry]));
    expect(byId.get("edge_upper")?.sourceHandle).toBe("source-right-0");
    expect(byId.get("edge_middle")?.sourceHandle).toBe("source-right-1");
    expect(byId.get("edge_lower")?.sourceHandle).toBe("source-right-2");
    expect(byId.get("edge_upper")?.targetHandle).toBe("target-left-0");
    expect(byId.get("edge_middle")?.targetHandle).toBe("target-left-0");
    expect(byId.get("edge_lower")?.targetHandle).toBe("target-left-0");

    const nodes = toFlowNodes(graph, portLayout, null, NO_HIGHLIGHT);
    const hubPorts = nodes.find((node) => node.id === "hub")?.data.ports ?? [];
    expect(hubPorts).toEqual([
      { id: "source-right-0", type: "source", side: "right", offset: 0.25 },
      { id: "source-right-1", type: "source", side: "right", offset: 0.5 },
      { id: "source-right-2", type: "source", side: "right", offset: 0.75 },
    ]);
    expect(nodes.find((node) => node.id === "upper")?.data.ports).toEqual([
      { id: "target-left-0", type: "target", side: "left", offset: 0.5 },
    ]);
  });

  it("keeps incoming and outgoing ports on the same side distinct", () => {
    const hub: GraphNode = { ...service, id: "hub", label: "Hub" };
    const incoming: GraphNode = { ...database, id: "incoming", label: "In" };
    const outgoing: GraphNode = { ...database, id: "outgoing", label: "Out" };
    const graph: GraphDocument = {
      schema_version: 1,
      nodes: [hub, incoming, outgoing],
      edges: [
        {
          ...edge,
          id: "edge_in",
          source_node_id: "incoming",
          target_node_id: "hub",
        },
        {
          ...edge,
          id: "edge_out",
          source_node_id: "hub",
          target_node_id: "outgoing",
        },
      ],
    };
    const positions: GraphLayout = {
      schema_version: 1,
      positions: {
        incoming: { x: 0, y: 0 },
        hub: { x: 400, y: 200 },
        outgoing: { x: 0, y: 400 },
      },
    };
    const edges = toFlowEdges(graph, null, NO_HIGHLIGHT, undefined, positions);
    const byId = new Map(edges.map((entry) => [entry.id, entry]));
    expect(byId.get("edge_in")?.targetHandle).toBe("target-left-0");
    expect(byId.get("edge_out")?.sourceHandle).toBe("source-left-0");
    const hubPorts =
      toFlowNodes(graph, positions, null, NO_HIGHLIGHT).find(
        (node) => node.id === "hub",
      )?.data.ports ?? [];
    expect(hubPorts).toEqual([
      {
        id: "target-left-0",
        type: "target",
        side: "left",
        offset: 1 / 3,
      },
      {
        id: "source-left-0",
        type: "source",
        side: "left",
        offset: 2 / 3,
      },
    ]);
  });

  it("places edge labels clear of node boxes and other labels", () => {
    const source: GraphNode = { ...service, id: "source", label: "Source" };
    const target: GraphNode = { ...database, id: "target", label: "Target" };
    const obstacle: GraphNode = { ...database, id: "obstacle", label: "Blocker" };
    const graph: GraphDocument = {
      schema_version: 1,
      nodes: [source, target, obstacle],
      edges: [
        {
          ...edge,
          id: "edge_1",
          source_node_id: "source",
          target_node_id: "target",
          label: "Long label",
        },
      ],
    };
    const positions: GraphLayout = {
      schema_version: 1,
      positions: {
        source: { x: 0, y: 0 },
        target: { x: 500, y: 0 },
        obstacle: { x: 200, y: 0 },
      },
    };
    const [placed] = toFlowEdges(
      graph,
      null,
      NO_HIGHLIGHT,
      undefined,
      positions,
    );
    const placement = placed?.data?.labelPlacement;
    expect(placement).not.toBeNull();
    expect(placement).toBeDefined();
    const box = labelRect("Long label", placement as { x: number; y: number });
    const obstacleRect = {
      left: 200,
      right: 408,
      top: 0,
      bottom: 112,
    };
    const overlapsObstacle =
      box.left < obstacleRect.right &&
      obstacleRect.left < box.right &&
      box.top < obstacleRect.bottom &&
      obstacleRect.top < box.bottom;
    expect(overlapsObstacle).toBe(false);
  });

  it("colors the edge marker for pattern, selection, and contextual highlight", () => {
    const selected = toFlowEdges(
      document,
      { kind: "edge", id: "edge_1" },
      NO_HIGHLIGHT,
    )[0];
    const highlighted = toFlowEdges(document, null, {
      nodes: [],
      edges: ["edge_1"],
    })[0];
    const asyncEdge = toFlowEdges(
      {
        ...document,
        edges: [{ ...edge, interaction_pattern: "asynchronous" }],
      },
      null,
      NO_HIGHLIGHT,
    )[0];
    expect(selected?.markerEnd).toMatchObject({
      color: "var(--gw-primary)",
    });
    expect(highlighted?.markerEnd).toMatchObject({
      color: "var(--gw-info)",
    });
    expect(asyncEdge?.markerEnd).toMatchObject({
      color: "var(--gw-primary)",
    });
  });

  it("keeps provisional edge selection through a geometry-only refresh", () => {
    /*
     * Box-selection marks edges before the pointer is released, while the
     * committed selection still lags behind. Rerouting must not drop those
     * flags, or the selection-end report omits the edges.
     */
    const committed = toFlowEdges(document, null, NO_HIGHLIGHT);
    const provisional = committed.map((entry) =>
      entry.id === "edge_1" ? { ...entry, selected: true } : entry,
    );
    const rerouted = toFlowEdges(
      document,
      null,
      NO_HIGHLIGHT,
      undefined,
      {
        schema_version: 1,
        positions: { node_1: { x: 40, y: 200 }, node_2: { x: 280, y: 200 } },
      },
    );

    const merged = preserveEdgeSelection(rerouted, provisional);
    expect(merged.map((entry) => entry.selected)).toEqual([true]);
    expect(merged[0]?.data?.edge).toBe(edge);
  });

  it("keeps live deselection through a geometry-only refresh", () => {
    /*
     * Starting a new box selection first clears the previous selection, while
     * the committed `selection.edges` still lists the edge. The refresh must
     * keep the live cleared flag, or the selection-end report includes an
     * edge outside the selection rectangle.
     */
    const staleCommitted = toFlowEdges(
      document,
      null,
      NO_HIGHLIGHT,
      ["edge_1"],
    );
    const liveCleared = toFlowEdges(document, null, NO_HIGHLIGHT);

    const merged = preserveEdgeSelection(staleCommitted, liveCleared);
    expect(merged.map((entry) => entry.selected)).toEqual([false]);
    expect(merged[0]?.data?.edge).toBe(edge);
  });

  it("falls back to the derived flag for edges absent from the live set", () => {
    /*
     * A just-inserted edge can appear in the derived set before React Flow
     * holds a live copy of it; it keeps whatever flag the derivation computed.
     */
    const withNewEdge = toFlowEdges(
      {
        ...document,
        edges: [edge, { ...edge, id: "edge_2", label: "Write link" }],
      },
      null,
      NO_HIGHLIGHT,
      ["edge_2"],
    );
    const live = toFlowEdges(document, null, NO_HIGHLIGHT);

    const merged = preserveEdgeSelection(withNewEdge, live);
    expect(merged.map((entry) => entry.selected)).toEqual([false, true]);
  });

  it("drops stale flags for edges removed from the derived set", () => {
    const provisional = toFlowEdges(document, null, NO_HIGHLIGHT).map(
      (entry) => ({ ...entry, selected: true }),
    );
    const afterDelete = toFlowEdges(
      { ...document, edges: [] },
      null,
      NO_HIGHLIGHT,
    );

    expect(preserveEdgeSelection(afterDelete, provisional)).toEqual([]);
  });
});

describe("keyboardSelectionTarget", () => {
  type KeyboardEventLike = Parameters<typeof keyboardSelectionTarget>[0];
  /* This file shadows `document` with a GraphDocument fixture. */
  const dom = globalThis.document;

  function keyboardEvent(target: Element, key: string): KeyboardEventLike {
    return { key, target };
  }

  it("maps Enter and Space on a node wrapper to a node target", () => {
    const wrapper = dom.createElement("div");
    wrapper.className = "react-flow__node";
    wrapper.setAttribute("data-id", "node_1");
    const child = dom.createElement("span");
    wrapper.appendChild(child);

    expect(keyboardSelectionTarget(keyboardEvent(wrapper, "Enter"))).toEqual({
      kind: "node",
      id: "node_1",
    });
    expect(keyboardSelectionTarget(keyboardEvent(child, " "))).toEqual({
      kind: "node",
      id: "node_1",
    });
  });

  it("maps Enter on an edge wrapper to an edge target", () => {
    const wrapper = dom.createElement("g");
    wrapper.className = "react-flow__edge";
    wrapper.setAttribute("data-id", "edge_1");

    expect(keyboardSelectionTarget(keyboardEvent(wrapper, "Enter"))).toEqual({
      kind: "edge",
      id: "edge_1",
    });
  });

  it("ignores other keys, elements outside element wrappers, and wrappers without an id", () => {
    const wrapper = dom.createElement("div");
    wrapper.className = "react-flow__node";
    wrapper.setAttribute("data-id", "node_1");
    expect(keyboardSelectionTarget(keyboardEvent(wrapper, "Escape"))).toBeNull();
    expect(keyboardSelectionTarget(keyboardEvent(wrapper, "a"))).toBeNull();

    const controlsButton = dom.createElement("button");
    expect(
      keyboardSelectionTarget(keyboardEvent(controlsButton, "Enter")),
    ).toBeNull();

    const anonymous = dom.createElement("div");
    anonymous.className = "react-flow__node";
    expect(
      keyboardSelectionTarget(keyboardEvent(anonymous, "Enter")),
    ).toBeNull();
  });
});

describe("applySelectionTarget", () => {
  it("replaces the selection with the activated node or edge", () => {
    const mixed = { nodes: ["node_1"], edges: ["edge_1"] };
    expect(
      applySelectionTarget(mixed, { kind: "node", id: "node_2" }, false),
    ).toEqual({ nodes: ["node_2"], edges: [] });
    expect(
      applySelectionTarget(mixed, { kind: "edge", id: "edge_2" }, false),
    ).toEqual({ nodes: [], edges: ["edge_2"] });
  });

  it("adds a focused node or edge to a selection with the additive modifier", () => {
    const mixed = { nodes: ["node_1"], edges: ["edge_1"] };
    expect(
      applySelectionTarget(mixed, { kind: "node", id: "node_2" }, true),
    ).toEqual({ nodes: ["node_1", "node_2"], edges: ["edge_1"] });
    expect(
      applySelectionTarget(mixed, { kind: "edge", id: "edge_2" }, true),
    ).toEqual({ nodes: ["node_1"], edges: ["edge_1", "edge_2"] });
  });

  it("removes an already selected node or edge with the additive modifier", () => {
    const mixed = {
      nodes: ["node_1", "node_2"],
      edges: ["edge_1", "edge_2"],
    };
    expect(
      applySelectionTarget(mixed, { kind: "node", id: "node_2" }, true),
    ).toEqual({ nodes: ["node_1"], edges: ["edge_1", "edge_2"] });
    expect(
      applySelectionTarget(mixed, { kind: "edge", id: "edge_1" }, true),
    ).toEqual({ nodes: ["node_1", "node_2"], edges: ["edge_2"] });
  });
});
