import { fireEvent, render, screen } from "@testing-library/react";
import type { NodeProps } from "@xyflow/react";
import { describe, expect, it, vi } from "vitest";

import type { GraphNode } from "../../contracts";
import type { CanvasNode } from "./adapter";
import { NodeCard } from "./NodeCard";

vi.mock("@xyflow/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@xyflow/react")>();
  return { ...actual, Handle: () => null };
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

function renderCard(overrides: Partial<GraphNode> = {}) {
  const data: CanvasNode["data"] = {
    node: { ...node, ...overrides },
    highlighted: false,
  };
  const props = { id: "node_1", data, selected: false } as NodeProps<CanvasNode>;
  return render(<NodeCard {...props} />);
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
});
