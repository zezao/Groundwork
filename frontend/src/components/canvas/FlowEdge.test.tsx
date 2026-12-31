import { fireEvent, render, screen } from "@testing-library/react";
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

function renderEdge(
  overrides: Partial<GraphEdge> = {},
  dataOverrides: Partial<CanvasFlowEdge["data"]> = {},
) {
  const data: CanvasFlowEdge["data"] = {
    edge: { ...edge, ...overrides },
    highlighted: false,
    parallelOffset: 0,
    labelOffset: 0,
    laneNormal: null,
    ...dataOverrides,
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

describe("FlowEdge hover details", () => {
  it("keeps purpose and annotations off the resting canvas and reveals them on hover", () => {
    renderEdge({
      label: "Publish",
      purpose: "Fan-out to workers",
      annotations: ["Persisted before delivery", "Retried on failure"],
    });
    expect(screen.getByText("Publish")).toBeInTheDocument();
    expect(screen.queryByText("Fan-out to workers")).toBeNull();
    expect(screen.queryByText("Persisted before delivery")).toBeNull();
    expect(screen.queryByText("Purpose")).toBeNull();

    const hit = screen.getByTestId("gw-edge-hit-edge_1");
    fireEvent.mouseOver(hit);
    expect(screen.getByText("Purpose")).toBeInTheDocument();
    expect(screen.getByText("Fan-out to workers")).toBeInTheDocument();
    expect(screen.getByText("Notes")).toBeInTheDocument();
    expect(screen.getByText("Persisted before delivery")).toBeInTheDocument();
    expect(screen.getByText("Retried on failure")).toBeInTheDocument();

    fireEvent.mouseOut(hit);
    expect(screen.queryByText("Fan-out to workers")).toBeNull();
    expect(screen.queryByText("Notes")).toBeNull();
  });

  it("reveals details for an unlabeled edge", () => {
    renderEdge({ purpose: "Replicate writes" });
    fireEvent.mouseOver(screen.getByTestId("gw-edge-hit-edge_1"));
    expect(screen.getByText("Purpose")).toBeInTheDocument();
    expect(screen.getByText("Replicate writes")).toBeInTheDocument();
    expect(screen.queryByText("Notes")).toBeNull();
  });

  it("ignores blank purpose and annotation values", () => {
    renderEdge({ label: "Publish", purpose: "  ", annotations: ["", "   "] });
    fireEvent.mouseOver(screen.getByTestId("gw-edge-hit-edge_1"));
    expect(screen.queryByText("Purpose")).toBeNull();
    expect(screen.queryByText("Notes")).toBeNull();
  });

  it("keeps the hover hit area even when the edge has no details", () => {
    renderEdge();
    expect(screen.getByTestId("gw-edge-hit-edge_1")).toBeInTheDocument();
    fireEvent.mouseOver(screen.getByTestId("gw-edge-hit-edge_1"));
    expect(screen.queryByText("Purpose")).toBeNull();
  });

  it("anchors unlabeled hover details at the drawn midpoint, not the label lane", () => {
    renderEdge(
      { purpose: "Replicate writes" },
      { parallelOffset: -22, labelOffset: -44 },
    );
    fireEvent.mouseOver(screen.getByTestId("gw-edge-hit-edge_1"));
    const popover = screen
      .getByText("Purpose")
      .closest('div[aria-hidden="true"]');
    expect(popover).not.toBeNull();
    expect((popover as HTMLElement).style.transform).toBe(
      "translate(-50%, 0) translate(100px, -12.5px)",
    );
  });

  it("keeps labeled hover details below the label chip's lane anchor", () => {
    renderEdge(
      { label: "Publish", purpose: "Fan-out" },
      { parallelOffset: -22, labelOffset: -44 },
    );
    fireEvent.mouseOver(screen.getByTestId("gw-edge-hit-edge_1"));
    const popover = screen
      .getByText("Purpose")
      .closest('div[aria-hidden="true"]');
    expect(popover).not.toBeNull();
    expect((popover as HTMLElement).style.transform).toBe(
      "translate(-50%, 0) translate(100px, -28px)",
    );
  });
});
