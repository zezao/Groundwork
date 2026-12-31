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
      onSelectEdge={vi.fn()}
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
      onSelectEdge={vi.fn()}
      onClose={vi.fn()}
    />
  );
}

const incomingEdge: GraphEdge = {
  id: "edge_2",
  source_node_id: "node_2",
  target_node_id: "node_1",
  label: null,
  protocol: null,
  interaction_pattern: "unspecified",
  custom_interaction_name: null,
  purpose: null,
  annotations: [],
};

function ConnectionsHarness({
  onSelectEdge = vi.fn(),
  onDeleteEdges = vi.fn(),
}: {
  onSelectEdge?: (edgeId: string) => void;
  onDeleteEdges?: (edgeIds: string[]) => void;
}) {
  return (
    <SelectionInspector
      document={{
        schema_version: 1,
        nodes: [service, database],
        edges: [edge, incomingEdge],
      }}
      selectedNodeIds={[service.id]}
      selectedEdgeIds={[]}
      onSetNode={vi.fn()}
      onSetEdge={vi.fn()}
      onDeleteNodes={vi.fn()}
      onDeleteEdges={onDeleteEdges}
      onDeleteSelected={vi.fn()}
      onConnect={vi.fn()}
      onSelectEdge={onSelectEdge}
      onClose={vi.fn()}
    />
  );
}

describe("Selection Inspector", () => {
  it("marks text-field edits as drafts and discrete actions as commits", () => {
    const calls: Array<{
      patch: Partial<GraphNode>;
      options?: { commit?: boolean };
    }> = [];
    function ScheduleHarness() {
      const [node, setNode] = useState<GraphNode>(service);
      return (
        <SelectionInspector
          document={{ schema_version: 1, nodes: [node, database], edges: [] }}
          selectedNodeIds={[node.id]}
          selectedEdgeIds={[]}
          onSetNode={(_id, patch, options) => {
            calls.push({ patch, options });
            setNode((current) => ({ ...current, ...patch }));
          }}
          onSetEdge={vi.fn()}
          onDeleteNodes={vi.fn()}
          onDeleteEdges={vi.fn()}
          onDeleteSelected={vi.fn()}
          onConnect={vi.fn()}
          onSelectEdge={vi.fn()}
          onClose={vi.fn()}
        />
      );
    }
    render(<ScheduleHarness />);

    // Typing in a text field is draft input: it stays client-side until the
    // idle window or an explicit flush (spec §5.2).
    fireEvent.change(screen.getByLabelText("Label"), {
      target: { value: "Shortener" },
    });
    expect(calls[0]?.options).toEqual({ commit: false });

    // Adding an annotation is a discrete committed action.
    fireEvent.click(screen.getByRole("button", { name: "Add note" }));
    expect(calls[1]?.options).toBeUndefined();
  });

  it("edits a node label and role and switches to the custom role field", () => {
    render(<NodeHarness />);
    const roleTrigger = screen.getByLabelText("Role");
    expect(roleTrigger).toHaveTextContent("Service");
    const label = screen.getByLabelText("Label");
    fireEvent.change(label, { target: { value: "Shortener" } });
    expect(screen.getByLabelText("Label")).toHaveValue("Shortener");

    fireEvent.click(roleTrigger);
    fireEvent.click(screen.getByRole("option", { name: "Custom" }));
    expect(screen.getByLabelText("Custom role")).toBeInTheDocument();
    expect(screen.getByLabelText("Custom role")).toHaveValue("Shortener");
  });

  it("shows optional node details in an expandable section", () => {
    render(<NodeHarness />);
    expect(screen.getByLabelText(/^Technology/)).toHaveValue("Node");
    fireEvent.click(screen.getByRole("button", { name: /More details/ }));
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
    expect(screen.getByLabelText("Connect to")).toHaveTextContent("Link store");
    fireEvent.click(screen.getByRole("button", { name: "Add connection" }));
    expect(onConnect).toHaveBeenCalledWith("node_1", "node_2");
  });

  it("deletes the selected node", () => {
    const onDelete = vi.fn();
    render(<NodeHarness onDeleteNodes={onDelete} />);
    fireEvent.click(screen.getByRole("button", { name: "Delete component" }));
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
        onSelectEdge={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Delete 2 selected" }));
    expect(onDeleteSelected).toHaveBeenCalledOnce();
  });

  it("shows the edge direction and edits an edge's interaction pattern", () => {
    render(<EdgeHarness />);
    expect(
      screen.getByText(/Redirect service → Link store/),
    ).toBeInTheDocument();
    const label = screen.getByLabelText(/^Edge label/);
    fireEvent.change(label, { target: { value: "Lookup" } });
    expect(screen.getByLabelText(/^Edge label/)).toHaveValue("Lookup");

    fireEvent.click(screen.getByLabelText("Protocol / transport"));
    fireEvent.click(screen.getByRole("option", { name: "Kafka" }));
    fireEvent.click(screen.getByRole("button", { name: /Async/ }));
    expect(screen.getByLabelText("Protocol / transport")).toHaveTextContent(
      "Kafka",
    );
    expect(
      screen.getByRole("button", { name: /Async/ }),
    ).toHaveAttribute("aria-pressed", "true");
  });

  it("preserves a custom protocol display value", () => {
    render(<EdgeHarness />);
    fireEvent.click(screen.getByLabelText("Protocol / transport"));
    fireEvent.click(screen.getByRole("option", { name: "Custom" }));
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

  it("lists outgoing and incoming connections with the other endpoint and label", () => {
    render(<ConnectionsHarness />);
    expect(screen.getByText("Outgoing")).toBeInTheDocument();
    expect(screen.getByText("Incoming")).toBeInTheDocument();
    expect(
      screen.getByRole("button", {
        name: "Open outgoing connection to Link store, Read link",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", {
        name: "Open incoming connection from Link store",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("Unlabeled")).toBeInTheDocument();
  });

  it("drills down to an edge when a connection is selected", () => {
    const onSelectEdge = vi.fn();
    render(<ConnectionsHarness onSelectEdge={onSelectEdge} />);
    fireEvent.click(
      screen.getByRole("button", {
        name: "Open outgoing connection to Link store, Read link",
      }),
    );
    expect(onSelectEdge).toHaveBeenCalledWith("edge_1");
  });

  it("deletes a listed connection without drilling down", () => {
    const onDeleteEdges = vi.fn();
    const onSelectEdge = vi.fn();
    render(
      <ConnectionsHarness
        onDeleteEdges={onDeleteEdges}
        onSelectEdge={onSelectEdge}
      />,
    );
    fireEvent.click(
      screen.getByRole("button", {
        name: "Delete incoming connection from Link store",
      }),
    );
    expect(onDeleteEdges).toHaveBeenCalledWith(["edge_2"]);
    expect(onSelectEdge).not.toHaveBeenCalled();
  });

  it("shows an empty hint when the node has no connections", () => {
    render(<NodeHarness />);
    expect(screen.getByText("No connections yet.")).toBeInTheDocument();
  });
});
