import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import App from "./App";
import type { GraphEdge, GraphNode } from "./contracts";
import { installFakeApi, makeSession } from "./test/fakeApi";

const SESSION_KEY = "groundwork-session-id";

function dispatchMouse(
  target: EventTarget,
  type: string,
  init: MouseEventInit,
): void {
  const event = new MouseEvent(type, {
    bubbles: true,
    cancelable: true,
    ...init,
  });
  Object.defineProperty(event, "view", {
    configurable: true,
    value: document.defaultView,
  });
  target.dispatchEvent(event);
}

function dragNode(
  node: HTMLElement,
  options: { trailingClick?: boolean } = {},
): void {
  const view = document.defaultView;
  expect(view).not.toBeNull();

  act(() => {
    dispatchMouse(node, "mousedown", {
      button: 0,
      clientX: 100,
      clientY: 100,
    });
  });
  act(() => {
    dispatchMouse(view as Window, "mousemove", {
      clientX: 140,
      clientY: 120,
    });
  });
  act(() => {
    dispatchMouse(view as Window, "mousemove", {
      clientX: 180,
      clientY: 140,
    });
  });
  act(() => {
    dispatchMouse(view as Window, "mouseup", {
      clientX: 180,
      clientY: 140,
    });
    if (options.trailingClick) {
      dispatchMouse(node, "click", {
        button: 0,
        clientX: 180,
        clientY: 140,
      });
    }
  });
}

function clickWithJitter(node: HTMLElement): void {
  const view = document.defaultView;
  expect(view).not.toBeNull();

  act(() => {
    dispatchMouse(node, "mousedown", {
      button: 0,
      clientX: 100,
      clientY: 100,
    });
  });
  act(() => {
    dispatchMouse(view as Window, "mousemove", {
      clientX: 102,
      clientY: 101,
    });
  });
  act(() => {
    dispatchMouse(view as Window, "mouseup", {
      clientX: 102,
      clientY: 101,
    });
    dispatchMouse(node, "click", {
      button: 0,
      clientX: 102,
      clientY: 101,
    });
  });
}

beforeEach(() => {
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  document.documentElement.classList.remove("dark");
});

describe("architecture canvas", () => {
  it("lets a candidate add components, connect them, and satisfy the gate", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    const palette = await screen.findByRole("region", {
      name: "Component palette",
    });
    fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
    expect(screen.getByLabelText("Selection inspector")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Label"), {
      target: { value: "Redirect service" },
    });

    fireEvent.click(within(palette).getByRole("button", { name: "Database" }));
    fireEvent.change(screen.getByLabelText("Label"), {
      target: { value: "Link store" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Add connection" }));
    expect(
      await screen.findByRole("button", { name: "Delete edge" }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Async/ }));

    await waitFor(
      () => {
        const last = api.graphSaves[api.graphSaves.length - 1];
        expect(last?.document.nodes).toHaveLength(2);
        expect(last?.document.edges).toHaveLength(1);
        expect(last?.document.edges[0]?.interaction_pattern).toBe(
          "asynchronous",
        );
        expect(last?.document.nodes[0]).not.toHaveProperty("position");
        expect(
          last?.layout.positions[last.document.nodes[0]?.id ?? ""],
        ).toBeDefined();
      },
      { timeout: 4000 },
    );

    expect(
      await screen.findByLabelText("Architecture gate: satisfied"),
    ).toBeInTheDocument();
  });

  it("opens the role-first component picker and adds the selected role", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    await screen.findByRole("region", { name: "Component palette" });
    fireEvent.click(
      screen.getByRole("button", { name: "All roles / custom" }),
    );
    const picker = await screen.findByRole("dialog", {
      name: "Role-first component picker",
    });
    fireEvent.click(
      within(picker).getByRole("button", { name: /Search index/ }),
    );
    fireEvent.change(within(picker).getByLabelText("Display name"), {
      target: { value: "Message index" },
    });
    fireEvent.click(within(picker).getByRole("button", { name: "Add to canvas" }));

    expect(await screen.findByTestId("gw-node-node_1")).toBeInTheDocument();
    expect(screen.getByLabelText("Label")).toHaveValue("Message index");
  });

  it("moves a component on drag without selecting it, but selects on click", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    const palette = await screen.findByRole("region", {
      name: "Component palette",
    });
    fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
    const service = await screen.findByTestId("gw-node-node_1");

    fireEvent.click(
      screen.getByRole("button", { name: "Close selection inspector" }),
    );
    expect(screen.queryByLabelText("Selection inspector")).toBeNull();
    await waitFor(() => {
      expect(api.graphSaves.length).toBeGreaterThan(0);
    });
    const initialPosition =
      api.graphSaves[api.graphSaves.length - 1]?.layout.positions.node_1;
    expect(initialPosition).toBeDefined();

    dragNode(service, { trailingClick: true });

    await waitFor(
      () => {
        const last = api.graphSaves[api.graphSaves.length - 1];
        expect(last?.layout.positions.node_1).not.toEqual(initialPosition);
      },
      { timeout: 4000 },
    );
    expect(screen.queryByLabelText("Selection inspector")).toBeNull();

    clickWithJitter(service);
    expect(await screen.findByLabelText("Selection inspector")).toBeInTheDocument();
    expect(screen.getByLabelText("Label")).toHaveValue("Service");
  });

  it("synchronizes selection when dragging an unselected or selected component", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    const palette = await screen.findByRole("region", {
      name: "Component palette",
    });
    fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
    fireEvent.click(within(palette).getByRole("button", { name: "Database" }));
    const service = await screen.findByTestId("gw-node-node_1");
    const database = await screen.findByTestId("gw-node-node_2");

    await waitFor(
      () => {
        const last = api.graphSaves[api.graphSaves.length - 1];
        expect(last?.document.nodes).toHaveLength(2);
      },
      { timeout: 4000 },
    );
    const before = api.graphSaves[api.graphSaves.length - 1];
    const serviceStart = before?.layout.positions.node_1;
    const databaseStart = before?.layout.positions.node_2;
    expect(serviceStart).toBeDefined();
    expect(databaseStart).toBeDefined();

    // Database is selected; dragging Service should clear the stale selection.
    dragNode(service);
    await waitFor(
      () => {
        const last = api.graphSaves[api.graphSaves.length - 1];
        expect(last?.layout.positions.node_1).not.toEqual(serviceStart);
      },
      { timeout: 4000 },
    );
    expect(screen.queryByLabelText("Selection inspector")).toBeNull();
    const afterUnselectedDrag = api.graphSaves[api.graphSaves.length - 1];
    expect(afterUnselectedDrag?.layout.positions.node_2).toEqual(databaseStart);

    // Click selects Service; dragging the already-selected component keeps it selected.
    clickWithJitter(service);
    expect(await screen.findByLabelText("Selection inspector")).toBeInTheDocument();
    const selectedStart =
      api.graphSaves[api.graphSaves.length - 1]?.layout.positions.node_1;
    dragNode(service);
    await waitFor(
      () => {
        const last = api.graphSaves[api.graphSaves.length - 1];
        expect(last?.layout.positions.node_1).not.toEqual(selectedStart);
      },
      { timeout: 4000 },
    );
    expect(screen.getByLabelText("Selection inspector")).toBeInTheDocument();
    expect(screen.getByLabelText("Label")).toHaveValue("Service");
    const afterSelectedDrag = api.graphSaves[api.graphSaves.length - 1];
    expect(afterSelectedDrag?.layout.positions.node_2).toEqual(databaseStart);
    expect(database).toBeInTheDocument();
  });

  it("selects with the left click and adds to the selection with Ctrl+click", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    const palette = await screen.findByRole("region", {
      name: "Component palette",
    });
    fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
    fireEvent.click(within(palette).getByRole("button", { name: "Database" }));

    const service = await screen.findByTestId("gw-node-node_1");
    const database = await screen.findByTestId("gw-node-node_2");

    fireEvent.click(service);
    expect(service.className).toContain("w-44");
    expect(service.className).not.toContain("w-48");
    expect(screen.getByRole("button", { name: "Delete component" })).toBeInTheDocument();

    fireEvent.click(database, { ctrlKey: true });
    expect(
      await screen.findByRole("button", { name: "Delete 2 selected" }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Delete 2 selected" }));
    expect(screen.queryByLabelText("Selection inspector")).toBeNull();
  });

  it("auto-arranges components into layered columns without changing the graph", async () => {
    const service: GraphNode = {
      id: "node_1",
      role: "service",
      custom_role_name: null,
      label: "Redirect service",
      technology: null,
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
    const connection: GraphEdge = {
      id: "edge_1",
      source_node_id: "node_1",
      target_node_id: "node_2",
      label: null,
      protocol: null,
      interaction_pattern: "unspecified",
      custom_interaction_name: null,
      purpose: null,
      annotations: [],
    };
    const session = makeSession({
      current_phase: 3,
      unlocked_phase: 3,
      graph_document: {
        schema_version: 1,
        nodes: [service, database],
        edges: [connection],
      },
      graph_layout: {
        schema_version: 1,
        positions: {
          node_1: { x: 900, y: 700 },
          node_2: { x: -400, y: 20 },
        },
      },
    });
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    const autoArrange = await screen.findByRole("button", {
      name: "Auto-arrange",
    });
    fireEvent.click(autoArrange);

    await waitFor(
      () => {
        const last = api.graphSaves[api.graphSaves.length - 1];
        expect(last?.layout.positions).toEqual({
          node_1: { x: 160, y: 120 },
          node_2: { x: 480, y: 120 },
        });
      },
      { timeout: 4000 },
    );
    const last = api.graphSaves[api.graphSaves.length - 1];
    expect(last?.document).toEqual(session.graph_document);
  });

  it("disables auto-arrange when the canvas has no components", async () => {
    const session = makeSession({ current_phase: 3, unlocked_phase: 3 });
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    const autoArrange = await screen.findByRole("button", {
      name: "Auto-arrange",
    });
    expect(autoArrange).toBeDisabled();
  });
});
