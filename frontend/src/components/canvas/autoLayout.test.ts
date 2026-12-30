import { describe, expect, it } from "vitest";

import type { GraphDocument, GraphEdge, GraphNode } from "../../contracts";
import {
  AUTO_ARRANGE_COLUMN_STEP,
  AUTO_ARRANGE_ORIGIN_X,
  AUTO_ARRANGE_ORIGIN_Y,
  AUTO_ARRANGE_ROW_STEP,
  autoArrangePositions,
} from "./autoLayout";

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
    interaction_pattern: "unspecified",
    custom_interaction_name: null,
    purpose: null,
    annotations: [],
  };
}

function documentOf(
  nodes: GraphNode[],
  edges: GraphEdge[],
): GraphDocument {
  return { schema_version: 1, nodes, edges };
}

function positionsOf(
  document: GraphDocument,
  current?: Parameters<typeof autoArrangePositions>[1],
) {
  return Object.fromEntries(
    autoArrangePositions(document, current).map(({ id, position }) => [
      id,
      position,
    ]),
  );
}

describe("autoArrangePositions", () => {
  it("returns no moves for an empty graph", () => {
    expect(autoArrangePositions(documentOf([], []))).toEqual([]);
  });

  it("places a chain left to right in connection order", () => {
    const result = autoArrangePositions(
      documentOf(
        [node("a"), node("b"), node("c")],
        [edge("e1", "a", "b"), edge("e2", "b", "c")],
      ),
    );

    expect(result).toEqual([
      {
        id: "a",
        position: { x: AUTO_ARRANGE_ORIGIN_X, y: AUTO_ARRANGE_ORIGIN_Y },
      },
      {
        id: "b",
        position: {
          x: AUTO_ARRANGE_ORIGIN_X + AUTO_ARRANGE_COLUMN_STEP,
          y: AUTO_ARRANGE_ORIGIN_Y,
        },
      },
      {
        id: "c",
        position: {
          x: AUTO_ARRANGE_ORIGIN_X + 2 * AUTO_ARRANGE_COLUMN_STEP,
          y: AUTO_ARRANGE_ORIGIN_Y,
        },
      },
    ]);
  });

  it("centers a diamond and keeps equal-rank nodes apart", () => {
    const positions = positionsOf(
      documentOf(
        [node("a"), node("b"), node("c"), node("d")],
        [
          edge("e1", "a", "b"),
          edge("e2", "a", "c"),
          edge("e3", "b", "d"),
          edge("e4", "c", "d"),
        ],
      ),
    );

    expect(positions).toEqual({
      a: {
        x: AUTO_ARRANGE_ORIGIN_X,
        y: AUTO_ARRANGE_ORIGIN_Y + AUTO_ARRANGE_ROW_STEP / 2,
      },
      b: {
        x: AUTO_ARRANGE_ORIGIN_X + AUTO_ARRANGE_COLUMN_STEP,
        y: AUTO_ARRANGE_ORIGIN_Y,
      },
      c: {
        x: AUTO_ARRANGE_ORIGIN_X + AUTO_ARRANGE_COLUMN_STEP,
        y: AUTO_ARRANGE_ORIGIN_Y + AUTO_ARRANGE_ROW_STEP,
      },
      d: {
        x: AUTO_ARRANGE_ORIGIN_X + 2 * AUTO_ARRANGE_COLUMN_STEP,
        y: AUTO_ARRANGE_ORIGIN_Y + AUTO_ARRANGE_ROW_STEP / 2,
      },
    });
  });

  it("reserves a gap for a connection that skips columns", () => {
    const positions = positionsOf(
      documentOf(
        [node("a"), node("b"), node("c"), node("d")],
        [
          edge("e1", "a", "b"),
          edge("e2", "b", "c"),
          edge("e3", "c", "d"),
          edge("e4", "a", "d"),
        ],
      ),
    );

    expect(positions).toEqual({
      a: {
        x: AUTO_ARRANGE_ORIGIN_X,
        y: AUTO_ARRANGE_ORIGIN_Y + AUTO_ARRANGE_ROW_STEP / 2,
      },
      b: {
        x: AUTO_ARRANGE_ORIGIN_X + AUTO_ARRANGE_COLUMN_STEP,
        y: AUTO_ARRANGE_ORIGIN_Y,
      },
      c: {
        x: AUTO_ARRANGE_ORIGIN_X + 2 * AUTO_ARRANGE_COLUMN_STEP,
        y: AUTO_ARRANGE_ORIGIN_Y,
      },
      d: {
        x: AUTO_ARRANGE_ORIGIN_X + 3 * AUTO_ARRANGE_COLUMN_STEP,
        y: AUTO_ARRANGE_ORIGIN_Y + AUTO_ARRANGE_ROW_STEP / 2,
      },
    });
  });

  it("orders nodes within a column by their current vertical position", () => {
    const document = documentOf(
      [node("source"), node("first"), node("second")],
      [edge("e1", "source", "first"), edge("e2", "source", "second")],
    );

    const positions = positionsOf(document, {
      source: { x: 0, y: 0 },
      first: { x: 0, y: 500 },
      second: { x: 0, y: 100 },
    });

    expect(positions.second?.y).toBeLessThan(positions.first?.y ?? 0);
    expect(positions.second?.x).toBe(positions.first?.x);
    expect(positions.first?.y).toBe(
      (positions.second?.y ?? 0) + AUTO_ARRANGE_ROW_STEP,
    );
  });

  it("breaks cycles deterministically without leaving nodes unplaced", () => {
    const document = documentOf(
      [node("a"), node("b"), node("c")],
      [
        edge("e1", "a", "b"),
        edge("e2", "b", "c"),
        edge("e3", "c", "a"),
      ],
    );

    const positions = positionsOf(document);

    expect(positions).toEqual({
      a: { x: AUTO_ARRANGE_ORIGIN_X, y: AUTO_ARRANGE_ORIGIN_Y },
      b: {
        x: AUTO_ARRANGE_ORIGIN_X + AUTO_ARRANGE_COLUMN_STEP,
        y: AUTO_ARRANGE_ORIGIN_Y,
      },
      c: {
        x: AUTO_ARRANGE_ORIGIN_X + 2 * AUTO_ARRANGE_COLUMN_STEP,
        y: AUTO_ARRANGE_ORIGIN_Y,
      },
    });
    expect(positionsOf(document)).toEqual(positions);
  });

  it("ignores parallel edges and self-loops when ranking", () => {
    const positions = positionsOf(
      documentOf(
        [node("a"), node("b"), node("c")],
        [
          edge("e1", "a", "b"),
          edge("e2", "a", "b"),
          edge("e3", "a", "a"),
          edge("e4", "missing", "a"),
          edge("e5", "a", "missing"),
        ],
      ),
    );

    expect(positions.a?.x).toBe(AUTO_ARRANGE_ORIGIN_X);
    expect(positions.b?.x).toBe(
      AUTO_ARRANGE_ORIGIN_X + AUTO_ARRANGE_COLUMN_STEP,
    );
    expect(positions.c?.x).toBe(AUTO_ARRANGE_ORIGIN_X);
    expect(new Set(Object.values(positions).map((p) => `${p.x}:${p.y}`)).size)
      .toBe(3);
  });

  it("places disconnected components and isolated nodes without overlap", () => {
    const positions = positionsOf(
      documentOf(
        [node("a"), node("b"), node("solo")],
        [edge("e1", "a", "b")],
      ),
    );

    expect(positions.a).toEqual({
      x: AUTO_ARRANGE_ORIGIN_X,
      y: AUTO_ARRANGE_ORIGIN_Y,
    });
    expect(positions.solo).toEqual({
      x: AUTO_ARRANGE_ORIGIN_X,
      y: AUTO_ARRANGE_ORIGIN_Y + AUTO_ARRANGE_ROW_STEP,
    });
    expect(positions.b).toEqual({
      x: AUTO_ARRANGE_ORIGIN_X + AUTO_ARRANGE_COLUMN_STEP,
      y: AUTO_ARRANGE_ORIGIN_Y + AUTO_ARRANGE_ROW_STEP / 2,
    });
    const keys = Object.values(positions).map((p) => `${p.x}:${p.y}`);
    expect(new Set(keys).size).toBe(keys.length);
  });

  it("is deterministic regardless of edge order", () => {
    const nodes = [node("a"), node("b"), node("c"), node("d")];
    const forward = documentOf(nodes, [
      edge("e1", "a", "b"),
      edge("e2", "a", "c"),
      edge("e3", "b", "d"),
      edge("e4", "c", "d"),
    ]);
    const reversed = documentOf(nodes, [...forward.edges].reverse());

    expect(positionsOf(reversed)).toEqual(positionsOf(forward));
  });
});
