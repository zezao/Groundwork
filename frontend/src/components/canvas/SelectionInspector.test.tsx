import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import type { GraphEdge, GraphNode } from "../../contracts";
import { SelectionInspector } from "./SelectionInspector";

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
  protocol: null,
  interaction_pattern: "unspecified",
  custom_interaction_name: null,
  purpose: null,
  annotations: [],
};

function NodeHarness({
  onConnect = vi.fn(),
  onDeleteNodes = vi.fn(),
}: {
  onConnect?: (sourceId: string, targetId: string) => void;
  onDeleteNodes?: (nodeIds: string[]) => void;
}) {
  const [node, setNode] = useState<GraphNode>(service);
  return (
    <SelectionInspector
      document={{ schema_version: 1, nodes: [node, database], edges: [] }}
      selectedNodeIds={[node.id]}
      selectedEdgeIds={[]}
      onSetNode={(_, patch) => setNode((current) => ({ ...current, ...patch }))}
      onSetEdge={vi.fn()}
      onDeleteNodes={onDeleteNodes}
      onDeleteEdges={vi.fn()}
      onDeleteSelected={vi.fn()}
      onConnect={onConnect}
      onClose={vi.fn()}
    />
  );
}

function EdgeHarness({ onDeleteEdges = vi.fn() }: { onDeleteEdges?: (edgeIds: string[]) => void }) {
  const [current, setCurrent] = useState<GraphEdge>(edge);
  return (
    <SelectionInspector
      document={{
        schema_version: 1,
        nodes: [service, database],
        edges: [current],
      }}
      selectedNodeIds={[]}
      selectedEdgeIds={[current.id]}
      onSetNode={vi.fn()}
      onSetEdge={(_, patch) =>
        setCurrent((existing) => ({ ...existing, ...patch }))
      }
      onDeleteNodes={vi.fn()}
      onDeleteEdges={onDeleteEdges}
      onDeleteSelected={vi.fn()}
      onConnect={vi.fn()}
      onClose={vi.fn()}
    />
  );
}

describe("Selection Inspector", () => {
  it("edits a node label and role and switches to the custom role field", () => {
    render(<NodeHarness />);
    expect(screen.getByLabelText("Architectural role")).toHaveValue("service");
    const label = screen.getByLabelText("Display name");
    fireEvent.change(label, { target: { value: "Shortener" } });
    expect(screen.getByLabelText("Display name")).toHaveValue("Shortener");

    fireEvent.change(screen.getByLabelText("Architectural role"), {
      target: { value: "custom" },
    });
    expect(screen.getByLabelText("Custom role")).toBeInTheDocument();
    expect(screen.getByLabelText("Custom role")).toHaveValue("Shortener");
  });

  it("keeps optional node details behind a disclosure", () => {
    render(<NodeHarness />);
    expect(screen.queryByLabelText(/^Technology/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /More details/ }));
    expect(screen.getByLabelText(/^Technology/)).toHaveValue("Node");
    fireEvent.click(screen.getByRole("button", { name: "Add note" }));
    const annotation = screen.getByLabelText("Annotations 1");
    fireEvent.change(annotation, { target: { value: "Handles redirects" } });
    expect(screen.getByLabelText("Annotations 1")).toHaveValue(
      "Handles redirects",
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Remove annotations 1" }),
    );
    expect(screen.queryByLabelText("Annotations 1")).toBeNull();
  });

  it("connects the selected node to another node from the keyboard", () => {
    const onConnect = vi.fn();
    render(<NodeHarness onConnect={onConnect} />);
    fireEvent.click(screen.getByRole("button", { name: "Connections" }));
    expect(screen.getByLabelText("Connect to")).toHaveValue("node_2");
    fireEvent.click(screen.getByRole("button", { name: "Add connection" }));
    expect(onConnect).toHaveBeenCalledWith("node_1", "node_2");
  });

  it("deletes the selected node", () => {
    const onDelete = vi.fn();
    render(<NodeHarness onDeleteNodes={onDelete} />);
    fireEvent.click(screen.getByRole("button", { name: "Delete node" }));
    expect(onDelete).toHaveBeenCalledWith(["node_1"]);
  });

  it("offers bulk delete when several elements are selected", () => {
    const onDeleteSelected = vi.fn();
    render(
      <SelectionInspector
        document={{ schema_version: 1, nodes: [service, database], edges: [] }}
        selectedNodeIds={["node_1", "node_2"]}
        selectedEdgeIds={[]}
        onSetNode={vi.fn()}
        onSetEdge={vi.fn()}
        onDeleteNodes={vi.fn()}
        onDeleteEdges={vi.fn()}
        onDeleteSelected={onDeleteSelected}
        onConnect={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Delete 2 selected" }));
    expect(onDeleteSelected).toHaveBeenCalledOnce();
  });

  it("shows the edge direction and edits an edge's interaction pattern", () => {
    render(<EdgeHarness />);
    expect(screen.getByText("Redirect service")).toBeInTheDocument();
    expect(screen.getByText("Link store")).toBeInTheDocument();
    const label = screen.getByLabelText(/^Edge label/);
    fireEvent.change(label, { target: { value: "Lookup" } });
    expect(screen.getByLabelText(/^Edge label/)).toHaveValue("Lookup");

    fireEvent.click(screen.getByRole("button", { name: /More details/ }));
    fireEvent.change(screen.getByLabelText("Protocol / transport"), {
      target: { value: "kafka" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Asynchronous/ }));
    expect(screen.getByLabelText("Protocol / transport")).toHaveValue("kafka");
    expect(
      screen.getByRole("button", { name: /Asynchronous/ }),
    ).toHaveAttribute("aria-pressed", "true");
  });

  it("preserves a custom protocol display value", () => {
    render(<EdgeHarness />);
    fireEvent.click(screen.getByRole("button", { name: /More details/ }));
    fireEvent.change(screen.getByLabelText("Protocol / transport"), {
      target: { value: "custom" },
    });
    const custom = screen.getByLabelText("Custom protocol");
    expect(custom).toHaveValue("Read link");
    fireEvent.change(custom, { target: { value: "Binary frame" } });
    expect(screen.getByLabelText("Custom protocol")).toHaveValue("Binary frame");
  });

  it("deletes the selected edge", () => {
    const onDelete = vi.fn();
    render(<EdgeHarness onDeleteEdges={onDelete} />);
    fireEvent.click(screen.getByRole("button", { name: "Delete edge" }));
    expect(onDelete).toHaveBeenCalledWith(["edge_1"]);
  });
});
