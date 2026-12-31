import { render, screen } from "@testing-library/react";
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

describe("NodeCard presence indicator", () => {
  it("omits the annotation badge when there are no annotations", () => {
    renderCard();
    expect(screen.queryByLabelText(/annotation/)).toBeNull();
  });

  it("shows the annotation count without rendering the annotation text", () => {
    renderCard({
      annotations: ["Handles redirects", "Hot path for reads"],
    });
    const badge = screen.getByLabelText("2 annotations");
    expect(badge).toHaveTextContent("2");
    expect(badge.querySelector("svg")).not.toBeNull();
    expect(screen.queryByText("Handles redirects")).toBeNull();
    expect(screen.queryByText("Hot path for reads")).toBeNull();
  });

  it("uses a singular label for one annotation", () => {
    renderCard({ annotations: ["Handles redirects"] });
    expect(screen.getByLabelText("1 annotation")).toBeInTheDocument();
  });

  it("ignores blank annotation rows", () => {
    renderCard({ annotations: ["", "   "] });
    expect(screen.queryByLabelText(/annotation/)).toBeNull();
  });
});
