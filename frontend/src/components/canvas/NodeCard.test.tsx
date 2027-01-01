import { fireEvent, render, screen } from "@testing-library/react";
import type { NodeProps } from "@xyflow/react";
import type { CSSProperties } from "react";
import { describe, expect, it, vi } from "vitest";

import type { GraphNode } from "../../contracts";
import type { CanvasNode } from "./adapter";
import {
  CanvasSpotlightContext,
  type CanvasSpotlight,
} from "./canvasSpotlight";
import { NodeCard } from "./NodeCard";

const { updateNodeInternalsMock } = vi.hoisted(() => ({
  updateNodeInternalsMock: vi.fn(),
}));

vi.mock("@xyflow/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@xyflow/react")>();
  return {
    ...actual,
    Handle: ({
      id,
      type,
      style,
    }: {
      id?: string | null;
      type?: string;
      style?: CSSProperties;
    }) => (
      <div
        data-testid={`handle-${type ?? "source"}-${id ?? "none"}`}
        data-handleid={id ?? undefined}
        style={style}
      />
    ),
    useUpdateNodeInternals: () => updateNodeInternalsMock,
  };
});

const node: GraphNode = {
  id: "node_1",
  role: "service",
  custom_role_name: null,
  label: "Redirect service",
  technology: "Node",
  subtitle: null,
  icon_key: null,
  annotations: [],
};

function cardElement(
  overrides: Partial<GraphNode> = {},
  ports: CanvasNode["data"]["ports"] = [],
  spotlight: CanvasSpotlight | null = null,
) {
  const data: CanvasNode["data"] = {
    node: { ...node, ...overrides },
    highlighted: false,
    ports,
  };
  const props = { id: "node_1", data, selected: false } as NodeProps<CanvasNode>;
  return (
    <CanvasSpotlightContext.Provider value={spotlight}>
      <NodeCard {...props} />
    </CanvasSpotlightContext.Provider>
  );
}

function renderCard(
  overrides: Partial<GraphNode> = {},
  ports: CanvasNode["data"]["ports"] = [],
  spotlight: CanvasSpotlight | null = null,
) {
  return render(cardElement(overrides, ports, spotlight));
}

describe("NodeCard hover details", () => {
  it("keeps annotations off the resting canvas and reveals them on hover", () => {
    renderCard({ annotations: ["Handles redirects", "Hot path for reads"] });
    const card = screen.getByTestId("gw-node-node_1");
    expect(screen.queryByText("Handles redirects")).toBeNull();
    expect(screen.queryByText("Hot path for reads")).toBeNull();
    expect(screen.queryByText("Notes")).toBeNull();

    fireEvent.mouseOver(card);
    expect(screen.getByText("Notes")).toBeInTheDocument();
    expect(screen.getByText("Handles redirects")).toBeInTheDocument();
    expect(screen.getByText("Hot path for reads")).toBeInTheDocument();

    fireEvent.mouseOut(card);
    expect(screen.queryByText("Handles redirects")).toBeNull();
    expect(screen.queryByText("Notes")).toBeNull();
  });

  it("shows no popover for a node without annotations", () => {
    renderCard();
    fireEvent.mouseOver(screen.getByTestId("gw-node-node_1"));
    expect(screen.queryByText("Notes")).toBeNull();
  });

  it("ignores blank annotation rows", () => {
    renderCard({ annotations: ["", "   "] });
    fireEvent.mouseOver(screen.getByTestId("gw-node-node_1"));
    expect(screen.queryByText("Notes")).toBeNull();
  });

  it("trims annotations and clamps long entries", () => {
    renderCard({ annotations: ["  Handles redirects  "] });
    fireEvent.mouseOver(screen.getByTestId("gw-node-node_1"));
    const entry = screen.getByText("Handles redirects");
    expect(entry).toHaveClass("line-clamp-3");
  });

  it("renders port handles at their distributed offsets", () => {
    renderCard({}, [
      { id: "source-right-0", type: "source", side: "right", offset: 0.25 },
      { id: "target-left-0", type: "target", side: "left", offset: 0.5 },
      { id: "source-bottom-0", type: "source", side: "bottom", offset: 0.75 },
    ]);
    expect(screen.getByTestId("handle-source-source-right-0").style.top).toBe(
      "25%",
    );
    expect(screen.getByTestId("handle-target-target-left-0").style.top).toBe(
      "50%",
    );
    expect(screen.getByTestId("handle-source-source-bottom-0").style.left).toBe(
      "75%",
    );
  });

  it("refreshes node internals only when port handles change", () => {
    updateNodeInternalsMock.mockClear();
    const initialPorts: CanvasNode["data"]["ports"] = [
      { id: "source-right-0", type: "source", side: "right", offset: 0.25 },
    ];
    const { rerender } = renderCard({}, initialPorts);
    expect(updateNodeInternalsMock).not.toHaveBeenCalled();

    rerender(
      cardElement({}, [
        {
          id: "source-right-0",
          type: "source",
          side: "right",
          offset: 0.5,
        },
      ]),
    );
    expect(updateNodeInternalsMock).toHaveBeenCalledWith("node_1");

    updateNodeInternalsMock.mockClear();
    rerender(
      cardElement({}, [
        {
          id: "source-right-0",
          type: "source",
          side: "right",
          offset: 0.5,
        },
      ]),
    );
    expect(updateNodeInternalsMock).not.toHaveBeenCalled();
  });

  it("dims a node outside the spotlight without dropping text below contrast", () => {
    renderCard({}, [], {
      nodes: new Set(["node_other"]),
      edges: new Set(),
    });
    const card = screen.getByTestId("gw-node-node_1");
    expect(card).toHaveAttribute("data-dimmed", "true");
    expect(card).toHaveClass("opacity-90");
    expect(card).toHaveClass("bg-surface-container-low");
  });

  it("keeps a spotlighted node at full strength", () => {
    renderCard({}, [], {
      nodes: new Set(["node_1"]),
      edges: new Set(),
    });
    const card = screen.getByTestId("gw-node-node_1");
    expect(card).not.toHaveAttribute("data-dimmed");
    expect(card).not.toHaveClass("opacity-90");
    expect(card).toHaveClass("bg-surface-container-lowest");
  });
});
