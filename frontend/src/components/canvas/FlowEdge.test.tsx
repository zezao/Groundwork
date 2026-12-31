import { render, screen } from "@testing-library/react";
import { Position, type EdgeProps } from "@xyflow/react";
import { describe, expect, it, vi } from "vitest";

import type { GraphEdge } from "../../contracts";
import type { CanvasFlowEdge } from "./adapter";
import { FlowEdge } from "./FlowEdge";

vi.mock("@xyflow/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@xyflow/react")>();
  return {
    ...actual,
    EdgeLabelRenderer: ({ children }: { children?: unknown }) =>
      (children ?? null) as never,
  };
});

const edge: GraphEdge = {
  id: "edge_1",
  source_node_id: "node_1",
  target_node_id: "node_2",
  label: null,
  protocol: null,
  interaction_pattern: "synchronous",
  custom_interaction_name: null,
  purpose: null,
  annotations: [],
};

function renderEdge(overrides: Partial<GraphEdge> = {}) {
  const data: CanvasFlowEdge["data"] = {
    edge: { ...edge, ...overrides },
    highlighted: false,
    parallelOffset: 0,
    labelOffset: 0,
    laneNormal: null,
  };
  const props = {
    id: "edge_1",
    data,
    selected: false,
    sourceX: 0,
    sourceY: 0,
    targetX: 200,
    targetY: 0,
    sourcePosition: Position.Right,
    targetPosition: Position.Left,
  } as EdgeProps<CanvasFlowEdge>;
  return render(
    <svg>
      <FlowEdge {...props} />
    </svg>,
  );
}

describe("FlowEdge presence indicator", () => {
  it("renders no label chip when the edge has no label, purpose, or notes", () => {
    renderEdge();
    expect(screen.queryByLabelText(/purpose|annotation/)).toBeNull();
  });

  it("marks an unlabeled edge that has a purpose", () => {
    renderEdge({ purpose: "Replicate writes" });
    expect(screen.getByLabelText("Has purpose")).toBeInTheDocument();
    expect(screen.queryByText("Replicate writes")).toBeNull();
  });

  it("marks an edge with annotations and shows their count", () => {
    renderEdge({ annotations: ["Retried on failure", "Ordered per key"] });
    const indicator = screen.getByLabelText("2 annotations");
    expect(indicator).toHaveTextContent("2");
    expect(indicator.querySelectorAll("svg")).toHaveLength(1);
    expect(screen.queryByText("Retried on failure")).toBeNull();
  });

  it("combines purpose and annotations beside an edge label", () => {
    renderEdge({
      label: "Publish",
      purpose: "Fan-out to workers",
      annotations: ["Persisted before delivery"],
    });
    expect(screen.getByText("Publish")).toBeInTheDocument();
    const indicator = screen.getByLabelText("Has purpose, 1 annotation");
    expect(indicator.querySelectorAll("svg")).toHaveLength(2);
    expect(screen.queryByText("Fan-out to workers")).toBeNull();
  });

  it("ignores blank purpose and annotation values", () => {
    renderEdge({ label: "Publish", purpose: "  ", annotations: ["", "  "] });
    expect(screen.getByText("Publish")).toBeInTheDocument();
    expect(screen.queryByLabelText(/purpose|annotation/)).toBeNull();
  });
});
