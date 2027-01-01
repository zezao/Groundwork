import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import type { GraphEdge, GraphNode, NodeRole } from "./contracts";
import { installFakeApi, makeSession } from "./test/fakeApi";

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
  options: { trailingClick?: boolean; focus?: boolean } = {},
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
  if (options.focus === true) {
    const wrapper = node.closest(".react-flow__node");
    act(() => {
      if (wrapper instanceof HTMLElement) {
        wrapper.focus();
      }
    });
  }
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

function clickWithMouseFocus(
  card: HTMLElement,
  wrapper: HTMLElement,
  options: { ctrlKey?: boolean } = {},
): void {
  const view = document.defaultView;
  expect(view).not.toBeNull();
  act(() => {
    dispatchMouse(card, "mousedown", {
      button: 0,
      clientX: 100,
      clientY: 100,
    });
  });
  act(() => {
    wrapper.focus();
  });
  act(() => {
    dispatchMouse(view as Window, "mouseup", {
      button: 0,
      clientX: 100,
      clientY: 100,
    });
  });
  fireEvent.click(card, { ctrlKey: options.ctrlKey === true });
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

/*
 * jsdom has no layout, so React Flow never measures nodes and skips rendering
 * edges. Give measured nodes and handles fixed dimensions for a canvas test
 * that asserts edge dimming through the rendered edge DOM.
 */
function installCanvasGeometryMock(): () => void {
  const originalWidth = Object.getOwnPropertyDescriptor(
    HTMLElement.prototype,
    "offsetWidth",
  );
  const originalHeight = Object.getOwnPropertyDescriptor(
    HTMLElement.prototype,
    "offsetHeight",
  );
  const originalRect = HTMLElement.prototype.getBoundingClientRect;
  const originalResizeObserver = Object.getOwnPropertyDescriptor(
    window,
    "ResizeObserver",
  );
  const originalElementFromPoint = Object.getOwnPropertyDescriptor(
    Document.prototype,
    "elementFromPoint",
  );
  Object.defineProperty(Document.prototype, "elementFromPoint", {
    configurable: true,
    value: () => null,
  });
  const rectAt = (
    left: number,
    top: number,
    width: number,
    height: number,
  ): DOMRect =>
    ({
      x: left,
      y: top,
      left,
      top,
      right: left + width,
      bottom: top + height,
      width,
      height,
      toJSON: () => ({}),
    }) as DOMRect;

  const parseTranslate = (transform: string): { x: number; y: number } => {
    const match = /translate\(([-\d.]+)px,\s*([-\d.]+)px\)/.exec(transform);
    return match
      ? { x: Number(match[1]), y: Number(match[2]) }
      : { x: 0, y: 0 };
  };

  const viewportTransform = (): { x: number; y: number; scale: number } => {
    const viewport = document.querySelector<HTMLElement>(
      ".react-flow__viewport",
    );
    const transform = viewport?.style.transform ?? "";
    const translate = parseTranslate(transform);
    const scaleMatch = /scale\(([-\d.]+)\)/.exec(transform);
    return {
      ...translate,
      scale: scaleMatch === null ? 1 : Number(scaleMatch[1]),
    };
  };

  const nodeScreenRect = (node: HTMLElement): DOMRect => {
    const translate = parseTranslate(node.style.transform);
    const viewport = viewportTransform();
    return rectAt(
      viewport.x + translate.x * viewport.scale,
      viewport.y + translate.y * viewport.scale,
      208 * viewport.scale,
      112 * viewport.scale,
    );
  };

  const handleScreenRect = (handle: HTMLElement): DOMRect => {
    const node = handle.closest<HTMLElement>(".react-flow__node");
    if (node === null) {
      return rectAt(0, 0, 8, 8);
    }
    const nodeBox = nodeScreenRect(node);
    let xFraction = 0.5;
    let yFraction = 0.5;
    if (handle.classList.contains("react-flow__handle-left")) {
      xFraction = 0;
    } else if (handle.classList.contains("react-flow__handle-right")) {
      xFraction = 1;
    } else if (handle.classList.contains("react-flow__handle-top")) {
      yFraction = 0;
    } else if (handle.classList.contains("react-flow__handle-bottom")) {
      yFraction = 1;
    }
    if (handle.style.top.endsWith("%")) {
      yFraction = Number.parseFloat(handle.style.top) / 100;
    }
    if (handle.style.left.endsWith("%")) {
      xFraction = Number.parseFloat(handle.style.left) / 100;
    }
    const centerX = nodeBox.left + nodeBox.width * xFraction;
    const centerY = nodeBox.top + nodeBox.height * yFraction;
    const size = 8 * (nodeBox.width / 208);
    return rectAt(centerX - size / 2, centerY - size / 2, size, size);
  };

  Object.defineProperty(HTMLElement.prototype, "offsetWidth", {
    configurable: true,
    get(this: HTMLElement) {
      if (this.classList.contains("react-flow__node")) {
        return 208;
      }
      if (this.classList.contains("react-flow__handle")) {
        return 8;
      }
      if (this.classList.contains("react-flow")) {
        return 1200;
      }
      return 0;
    },
  });
  Object.defineProperty(HTMLElement.prototype, "offsetHeight", {
    configurable: true,
    get(this: HTMLElement) {
      if (this.classList.contains("react-flow__node")) {
        return 112;
      }
      if (this.classList.contains("react-flow__handle")) {
        return 8;
      }
      if (this.classList.contains("react-flow")) {
        return 800;
      }
      return 0;
    },
  });
  HTMLElement.prototype.getBoundingClientRect = function (
    this: HTMLElement,
  ): DOMRect {
    if (this.classList.contains("react-flow__node")) {
      return nodeScreenRect(this);
    }
    if (this.classList.contains("react-flow__handle")) {
      return handleScreenRect(this);
    }
    if (this.classList.contains("react-flow")) {
      return rectAt(0, 0, 1200, 800);
    }
    return originalRect.call(this);
  };
  class GeometryResizeObserver {
    private readonly callback: ResizeObserverCallback;

    constructor(callback: ResizeObserverCallback) {
      this.callback = callback;
    }

    observe(target: Element): void {
      queueMicrotask(() => {
        this.callback(
          [{ target } as ResizeObserverEntry],
          this as unknown as ResizeObserver,
        );
      });
    }

    unobserve(): void {}
    disconnect(): void {}
  }
  Object.defineProperty(window, "ResizeObserver", {
    configurable: true,
    value: GeometryResizeObserver,
  });

  return () => {
    if (originalWidth === undefined) {
      delete (HTMLElement.prototype as { offsetWidth?: unknown }).offsetWidth;
    } else {
      Object.defineProperty(HTMLElement.prototype, "offsetWidth", originalWidth);
    }
    if (originalHeight === undefined) {
      delete (HTMLElement.prototype as { offsetHeight?: unknown }).offsetHeight;
    } else {
      Object.defineProperty(
        HTMLElement.prototype,
        "offsetHeight",
        originalHeight,
      );
    }
    HTMLElement.prototype.getBoundingClientRect = originalRect;
    if (originalResizeObserver === undefined) {
      delete (window as { ResizeObserver?: unknown }).ResizeObserver;
    } else {
      Object.defineProperty(window, "ResizeObserver", originalResizeObserver);
    }
    if (originalElementFromPoint === undefined) {
      delete (Document.prototype as { elementFromPoint?: unknown })
        .elementFromPoint;
    } else {
      Object.defineProperty(
        Document.prototype,
        "elementFromPoint",
        originalElementFromPoint,
      );
    }
  };
}

function graphNode(id: string, role: NodeRole, label: string): GraphNode {
  return {
    id,
    role,
    custom_role_name: null,
    label,
    technology: null,
    subtitle: null,
    icon_key: null,
    annotations: [],
  };
}

function graphEdge(
  id: string,
  sourceNodeId: string,
  targetNodeId: string,
): GraphEdge {
  return {
    id,
    source_node_id: sourceNodeId,
    target_node_id: targetNodeId,
    label: null,
    protocol: null,
    interaction_pattern: "synchronous",
    custom_interaction_name: null,
    purpose: null,
    annotations: [],
  };
}

function centerOf(element: Element): { x: number; y: number } {
  const rect = element.getBoundingClientRect();
  return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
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
      await screen.findByLabelText("Architecture gate: passed"),
    ).toBeInTheDocument();
  });

  it("keeps the architecture gate instruction accessible after the first component", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    const palette = await screen.findByRole("region", {
      name: "Component palette",
    });
    fireEvent.click(within(palette).getByRole("button", { name: "Service" }));

    // The centered empty-canvas hint is gone once a component exists, so the
    // unmet gate must stay readable as real text, not a tooltip.
    const issue = await screen.findByText(
      "Connect at least two nodes with one edge.",
      {},
      { timeout: 4000 },
    );
    expect(issue.closest('[role="status"]')).not.toBeNull();
    expect(
      screen.queryByText("Add a component from the palette"),
    ).toBeNull();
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

    // Node moves are layout-only drafts: the save lands after the idle
    // window rather than right after the drag.
    await waitFor(
      () => {
        const last = api.graphSaves[api.graphSaves.length - 1];
        expect(last?.layout.positions.node_1).not.toEqual(initialPosition);
      },
      { timeout: 6000 },
    );
    expect(screen.queryByLabelText("Selection inspector")).toBeNull();

    clickWithJitter(service);
    expect(await screen.findByLabelText("Selection inspector")).toBeInTheDocument();
    expect(screen.getByLabelText("Label")).toHaveValue("Service");
  }, 12000);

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
      { timeout: 6000 },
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
      { timeout: 6000 },
    );
    expect(screen.getByLabelText("Selection inspector")).toBeInTheDocument();
    expect(screen.getByLabelText("Label")).toHaveValue("Service");
    const afterSelectedDrag = api.graphSaves[api.graphSaves.length - 1];
    expect(afterSelectedDrag?.layout.positions.node_2).toEqual(databaseStart);
    expect(database).toBeInTheDocument();
  }, 15000);

  it("keeps node moves client-side and persists the layout after the idle window", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    const palette = await screen.findByRole("region", {
      name: "Component palette",
    });
    fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
    // Let the add's committed save land before switching to the controlled
    // clock so the assertions below isolate the drag behavior.
    await waitFor(() => expect(api.graphSaves.length).toBeGreaterThan(0));
    const baseline = api.graphSaves.length;
    const initial =
      api.graphSaves[baseline - 1]?.layout.positions.node_1;
    expect(initial).toBeDefined();

    vi.useFakeTimers();
    try {
      const service = screen.getByTestId("gw-node-node_1");
      dragNode(service);

      // Just before the 3 s idle deadline nothing has been sent.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2999);
      });
      expect(api.graphSaves.length).toBe(baseline);

      // Crossing the deadline persists exactly one snapshot.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1);
      });
      expect(api.graphSaves.length).toBe(baseline + 1);
      expect(
        api.graphSaves[api.graphSaves.length - 1]?.layout.positions.node_1,
      ).not.toEqual(initial);
    } finally {
      vi.useRealTimers();
    }
  }, 10000);

  it("keeps node annotations off the resting canvas and reveals them on hover", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    const palette = await screen.findByRole("region", {
      name: "Component palette",
    });
    fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
    const service = await screen.findByTestId("gw-node-node_1");

    fireEvent.click(screen.getByRole("button", { name: "Add note" }));
    fireEvent.change(screen.getByLabelText("Annotations 1"), {
      target: { value: "Handles redirects" },
    });
    expect(within(service).queryByText("Handles redirects")).toBeNull();

    fireEvent.mouseOver(service);
    expect(within(service).getByText("Notes")).toBeInTheDocument();
    expect(within(service).getByText("Handles redirects")).toBeInTheDocument();

    fireEvent.mouseOut(service);
    expect(within(service).queryByText("Handles redirects")).toBeNull();
    expect(within(service).queryByText("Notes")).toBeNull();
  });

  it("opens the inspector with the keyboard on a focused component", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    const palette = await screen.findByRole("region", {
      name: "Component palette",
    });
    fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
    const service = await screen.findByTestId("gw-node-node_1");
    const wrapper = service.closest(".react-flow__node");
    expect(wrapper).not.toBeNull();

    fireEvent.click(
      screen.getByRole("button", { name: "Close selection inspector" }),
    );
    expect(screen.queryByLabelText("Selection inspector")).toBeNull();

    fireEvent.keyDown(wrapper as Element, { key: "Enter" });
    expect(
      await screen.findByLabelText("Selection inspector"),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Label")).toHaveValue("Service");
  });

  it("toggles a focused component in the selection with Ctrl/Cmd+Enter", async () => {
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
    const databaseWrapper = database.closest(".react-flow__node");
    expect(databaseWrapper).not.toBeNull();

    fireEvent.click(service);
    expect(screen.getByLabelText("Label")).toHaveValue("Service");

    // Ctrl/Cmd+Enter adds the focused Database to Service's selection.
    fireEvent.keyDown(databaseWrapper as Element, {
      key: "Enter",
      ctrlKey: true,
    });
    expect(
      await screen.findByRole("button", { name: "Delete 2 selected" }),
    ).toBeInTheDocument();

    // Holding the key repeats the keydown; repeats must not toggle it back.
    fireEvent.keyDown(databaseWrapper as Element, {
      key: "Enter",
      ctrlKey: true,
      repeat: true,
    });
    expect(
      screen.getByRole("button", { name: "Delete 2 selected" }),
    ).toBeInTheDocument();

    // A separate Ctrl/Cmd+Enter press removes it again, keeping Service selected.
    fireEvent.keyDown(databaseWrapper as Element, {
      key: "Enter",
      ctrlKey: true,
    });
    expect(
      screen.queryByRole("button", { name: "Delete 2 selected" }),
    ).toBeNull();
    expect(screen.getByLabelText("Label")).toHaveValue("Service");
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
    expect(service.className).toContain("w-52");
    expect(service.className).not.toContain("w-44");
    expect(screen.getByRole("button", { name: "Delete component" })).toBeInTheDocument();

    fireEvent.click(database, { ctrlKey: true });
    expect(
      await screen.findByRole("button", { name: "Delete 2 selected" }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Delete 2 selected" }));
    expect(screen.queryByLabelText("Selection inspector")).toBeNull();
  });

  it("spotlights a selected or hovered element and dims unrelated nodes and edges", async () => {
    const restoreGeometry = installCanvasGeometryMock();
    try {
      installFakeApi();
      render(<App />);
      fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

      const palette = await screen.findByRole("region", {
        name: "Component palette",
      });
      fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
      fireEvent.click(within(palette).getByRole("button", { name: "Database" }));
      fireEvent.click(screen.getByRole("button", { name: "Add connection" }));
      fireEvent.click(within(palette).getByRole("button", { name: "Cache" }));
      fireEvent.click(screen.getByRole("button", { name: "Add connection" }));

      const service = await screen.findByTestId("gw-node-node_1");
      const database = await screen.findByTestId("gw-node-node_2");
      const cache = await screen.findByTestId("gw-node-node_3");
      const databaseToService = await screen.findByTestId(
        "gw-edge-hit-edge_1",
      );
      const cacheToService = await screen.findByTestId("gw-edge-hit-edge_2");

      fireEvent.click(cache);
      await waitFor(() => {
        expect(cache).not.toHaveAttribute("data-dimmed");
        expect(service).not.toHaveAttribute("data-dimmed");
        expect(database).toHaveAttribute("data-dimmed", "true");
        expect(cacheToService).not.toHaveAttribute("data-dimmed");
        expect(databaseToService).toHaveAttribute("data-dimmed", "true");
      });

      fireEvent.mouseOver(database);
      await waitFor(() => {
        expect(database).not.toHaveAttribute("data-dimmed");
        expect(service).not.toHaveAttribute("data-dimmed");
        expect(cache).toHaveAttribute("data-dimmed", "true");
        expect(databaseToService).not.toHaveAttribute("data-dimmed");
        expect(cacheToService).toHaveAttribute("data-dimmed", "true");
      });

      fireEvent.mouseOut(database);
      fireEvent.click(database);
      await waitFor(() => {
        expect(database).not.toHaveAttribute("data-dimmed");
        expect(service).not.toHaveAttribute("data-dimmed");
        expect(cache).toHaveAttribute("data-dimmed", "true");
        expect(databaseToService).not.toHaveAttribute("data-dimmed");
        expect(cacheToService).toHaveAttribute("data-dimmed", "true");
      });

      fireEvent.click(cacheToService);
      await waitFor(() => {
        expect(service).not.toHaveAttribute("data-dimmed");
        expect(cache).not.toHaveAttribute("data-dimmed");
        expect(database).toHaveAttribute("data-dimmed", "true");
        expect(cacheToService).not.toHaveAttribute("data-dimmed");
        expect(databaseToService).toHaveAttribute("data-dimmed", "true");
      });

      fireEvent.keyDown(cache, { key: "Escape" });
      await waitFor(() => {
        expect(service).not.toHaveAttribute("data-dimmed");
        expect(database).not.toHaveAttribute("data-dimmed");
        expect(cache).not.toHaveAttribute("data-dimmed");
        expect(databaseToService).not.toHaveAttribute("data-dimmed");
        expect(cacheToService).not.toHaveAttribute("data-dimmed");
      });
    } finally {
      cleanup();
      restoreGeometry();
    }
  });

  it("connects a drag dropped near an input covered by a routing port", async () => {
    const restoreGeometry = installCanvasGeometryMock();
    try {
      const session = makeSession({
        current_phase: 3,
        unlocked_phase: 3,
        graph_document: {
          schema_version: 1,
          nodes: [
            graphNode("client", "client", "Client"),
            graphNode("database", "database", "Database"),
            graphNode("cache", "cache", "Cache"),
            graphNode("service", "service", "Service"),
          ],
          edges: [
            graphEdge("edge_1", "database", "service"),
            graphEdge("edge_2", "cache", "service"),
          ],
        },
        graph_layout: {
          schema_version: 1,
          positions: {
            client: { x: 0, y: 600 },
            database: { x: 0, y: 120 },
            cache: { x: 0, y: 360 },
            service: { x: 400, y: 240 },
          },
        },
      });
      window.localStorage.setItem("groundwork-session-id", session.id);
      const api = installFakeApi({ session });
      render(<App />);

      const client = await screen.findByTestId("gw-node-client");
      const service = await screen.findByTestId("gw-node-service");
      await screen.findByTestId("gw-edge-hit-edge_2");
      const sourceHandle = client.querySelector<HTMLElement>(
        ".react-flow__handle.source:not(.gw-handle-hidden)",
      );
      const visibleTarget = service.querySelector<HTMLElement>(
        ".react-flow__handle.target:not(.gw-handle-hidden)",
      );
      const hiddenTarget = service.querySelector<HTMLElement>(
        ".react-flow__handle.target.gw-handle-hidden",
      );
      expect(sourceHandle).not.toBeNull();
      expect(visibleTarget).not.toBeNull();
      expect(hiddenTarget).not.toBeNull();
      if (
        sourceHandle === null ||
        visibleTarget === null ||
        hiddenTarget === null
      ) {
        return;
      }

      const from = centerOf(sourceHandle);
      const hiddenCenter = centerOf(hiddenTarget);
      const visibleCenter = centerOf(visibleTarget);
      // Closer to the hidden routing port than the visible input dot, but
      // within React Flow's connection radius of both.
      const drop = {
        x: hiddenCenter.x * 0.6 + visibleCenter.x * 0.4,
        y: hiddenCenter.y * 0.6 + visibleCenter.y * 0.4,
      };

      act(() => {
        dispatchMouse(sourceHandle, "mousedown", {
          button: 0,
          clientX: from.x,
          clientY: from.y,
        });
      });
      act(() => {
        dispatchMouse(document, "mousemove", {
          clientX: drop.x,
          clientY: drop.y,
        });
      });
      act(() => {
        dispatchMouse(document, "mouseup", {
          button: 0,
          clientX: drop.x,
          clientY: drop.y,
        });
      });

      await screen.findByText("4 nodes · 3 edges");
      await waitFor(
        () => {
          const last = api.graphSaves[api.graphSaves.length - 1];
          expect(last?.document.edges).toHaveLength(3);
          expect(
            last?.document.edges.some(
              (edge) =>
                edge.source_node_id === "client" &&
                edge.target_node_id === "service",
            ),
          ).toBe(true);
        },
        { timeout: 4000 },
      );

      // Drag backwards from the visible target handle; dropping near the
      // client's output must still connect client -> service.
      const serviceTarget = service.querySelector<HTMLElement>(
        ".react-flow__handle.target:not(.gw-handle-hidden)",
      );
      const visibleClientSource = client.querySelector<HTMLElement>(
        ".react-flow__handle.source:not(.gw-handle-hidden)",
      );
      await waitFor(() => {
        expect(
          client.querySelector(".react-flow__handle.source.gw-handle-hidden"),
        ).not.toBeNull();
      });
      expect(serviceTarget).not.toBeNull();
      expect(visibleClientSource).not.toBeNull();
      if (serviceTarget === null || visibleClientSource === null) {
        return;
      }
      const backFrom = centerOf(serviceTarget);
      const clientSourceCenter = centerOf(visibleClientSource);
      const backDrop = {
        x: clientSourceCenter.x + 2,
        y: clientSourceCenter.y,
      };
      act(() => {
        dispatchMouse(serviceTarget, "mousedown", {
          button: 0,
          clientX: backFrom.x,
          clientY: backFrom.y,
        });
      });
      act(() => {
        dispatchMouse(document, "mousemove", {
          clientX: backDrop.x,
          clientY: backDrop.y,
        });
      });
      act(() => {
        dispatchMouse(document, "mouseup", {
          button: 0,
          clientX: backDrop.x,
          clientY: backDrop.y,
        });
      });

      await screen.findByText("4 nodes · 4 edges");
      await waitFor(
        () => {
          const last = api.graphSaves[api.graphSaves.length - 1];
          expect(last?.document.edges).toHaveLength(4);
          const added = last?.document.edges.filter(
            (edge) =>
              edge.source_node_id === "client" &&
              edge.target_node_id === "service",
          );
          expect(added).toHaveLength(2);
        },
        { timeout: 4000 },
      );
    } finally {
      cleanup();
      restoreGeometry();
    }
  });

  it("does not let mouse focus keep a stale spotlight after selection changes", async () => {
    const session = makeSession({
      current_phase: 3,
      unlocked_phase: 3,
      graph_document: {
        schema_version: 1,
        nodes: [
          graphNode("service", "service", "Service"),
          graphNode("database", "database", "Database"),
          graphNode("cache", "cache", "Cache"),
        ],
        edges: [
          graphEdge("edge_1", "database", "service"),
          graphEdge("edge_2", "cache", "service"),
        ],
      },
      graph_layout: {
        schema_version: 1,
        positions: {
          service: { x: 160, y: 120 },
          database: { x: 390, y: 120 },
          cache: { x: 160, y: 300 },
        },
      },
    });
    window.localStorage.setItem("groundwork-session-id", session.id);
    installFakeApi({ session });
    render(<App />);

    const service = await screen.findByTestId("gw-node-service");
    const database = await screen.findByTestId("gw-node-database");
    const cache = await screen.findByTestId("gw-node-cache");
    const databaseWrapper = database.closest<HTMLElement>(
      ".react-flow__node",
    );
    const cacheWrapper = cache.closest<HTMLElement>(".react-flow__node");
    expect(databaseWrapper).not.toBeNull();
    expect(cacheWrapper).not.toBeNull();
    if (databaseWrapper === null || cacheWrapper === null) {
      return;
    }

    clickWithMouseFocus(database, databaseWrapper);
    expect(document.activeElement).toBe(databaseWrapper);
    await waitFor(() => {
      expect(database).not.toHaveAttribute("data-dimmed");
      expect(service).not.toHaveAttribute("data-dimmed");
      expect(cache).toHaveAttribute("data-dimmed", "true");
    });

    fireEvent.mouseOver(cache);
    clickWithMouseFocus(cache, cacheWrapper, { ctrlKey: true });
    expect(document.activeElement).toBe(cacheWrapper);
    fireEvent.mouseOut(cache);
    await waitFor(() => {
      expect(database).not.toHaveAttribute("data-dimmed");
      expect(service).not.toHaveAttribute("data-dimmed");
      expect(cache).not.toHaveAttribute("data-dimmed");
    });

    clickWithMouseFocus(cache, cacheWrapper, { ctrlKey: true });
    await waitFor(() => {
      expect(database).not.toHaveAttribute("data-dimmed");
      expect(service).not.toHaveAttribute("data-dimmed");
      expect(cache).toHaveAttribute("data-dimmed", "true");
    });

    fireEvent.keyDown(cache, { key: "Escape" });
    await waitFor(() => {
      expect(service).not.toHaveAttribute("data-dimmed");
      expect(database).not.toHaveAttribute("data-dimmed");
      expect(cache).not.toHaveAttribute("data-dimmed");
    });

    dragNode(database, { focus: true });
    expect(document.activeElement).toBe(databaseWrapper);
    await waitFor(() => {
      expect(service).not.toHaveAttribute("data-dimmed");
      expect(database).not.toHaveAttribute("data-dimmed");
      expect(cache).not.toHaveAttribute("data-dimmed");
    });
  });

  it("rejects same-type connection drops", async () => {
    const restoreGeometry = installCanvasGeometryMock();
    try {
      const session = makeSession({
        current_phase: 3,
        unlocked_phase: 3,
        graph_document: {
          schema_version: 1,
          nodes: [
            graphNode("client", "client", "Client"),
            graphNode("service", "service", "Service"),
          ],
          edges: [],
        },
        graph_layout: {
          schema_version: 1,
          positions: {
            client: { x: 0, y: 120 },
            service: { x: 400, y: 120 },
          },
        },
      });
      window.localStorage.setItem("groundwork-session-id", session.id);
      const api = installFakeApi({ session });
      render(<App />);

      const client = await screen.findByTestId("gw-node-client");
      const service = await screen.findByTestId("gw-node-service");
      await waitFor(() => {
        expect(
          client.closest<HTMLElement>(".react-flow__node")?.style.visibility,
        ).toBe("visible");
        expect(
          service.closest<HTMLElement>(".react-flow__node")?.style.visibility,
        ).toBe("visible");
      });

      const drag = (start: Element, end: Element) => {
        const from = centerOf(start);
        const to = centerOf(end);
        act(() => {
          dispatchMouse(start, "mousedown", {
            button: 0,
            clientX: from.x,
            clientY: from.y,
          });
        });
        act(() => {
          dispatchMouse(document, "mousemove", {
            clientX: to.x + 2,
            clientY: to.y,
          });
        });
        act(() => {
          dispatchMouse(document, "mouseup", {
            button: 0,
            clientX: to.x + 2,
            clientY: to.y,
          });
        });
      };

      const clientSource = client.querySelector<HTMLElement>(
        ".react-flow__handle.source:not(.gw-handle-hidden)",
      );
      const clientTarget = client.querySelector<HTMLElement>(
        ".react-flow__handle.target:not(.gw-handle-hidden)",
      );
      const serviceSource = service.querySelector<HTMLElement>(
        ".react-flow__handle.source:not(.gw-handle-hidden)",
      );
      const serviceTarget = service.querySelector<HTMLElement>(
        ".react-flow__handle.target:not(.gw-handle-hidden)",
      );
      expect(clientSource).not.toBeNull();
      expect(clientTarget).not.toBeNull();
      expect(serviceSource).not.toBeNull();
      expect(serviceTarget).not.toBeNull();
      if (
        clientSource === null ||
        clientTarget === null ||
        serviceSource === null ||
        serviceTarget === null
      ) {
        return;
      }

      drag(clientSource, serviceSource);
      drag(serviceTarget, clientTarget);

      await waitFor(() => {
        expect(screen.getByText("2 nodes · 0 edges")).toBeInTheDocument();
      });
      expect(api.graphSaves).toHaveLength(0);
    } finally {
      cleanup();
      restoreGeometry();
    }
  });

  it("connects when a drop near a visible handle is closer to a hidden same-type port", async () => {
    const restoreGeometry = installCanvasGeometryMock();
    try {
      const session = makeSession({
        current_phase: 3,
        unlocked_phase: 3,
        graph_document: {
          schema_version: 1,
          nodes: [
            graphNode("database", "database", "Database"),
            graphNode("service", "service", "Service"),
            graphNode("cache", "cache", "Cache"),
            graphNode("client", "client", "Client"),
            graphNode("client2", "client", "Client 2"),
            graphNode("right_in", "database", "Right In"),
            graphNode("right_out", "cache", "Right Out"),
          ],
          edges: [
            graphEdge("edge_1", "database", "service"),
            graphEdge("edge_2", "service", "cache"),
            graphEdge("edge_3", "right_in", "client2"),
            graphEdge("edge_4", "client2", "right_out"),
          ],
        },
        graph_layout: {
          schema_version: 1,
          positions: {
            database: { x: 0, y: 120 },
            service: { x: 400, y: 240 },
            cache: { x: 0, y: 360 },
            client: { x: 800, y: 600 },
            client2: { x: 800, y: 240 },
            right_in: { x: 1200, y: 120 },
            right_out: { x: 1200, y: 360 },
          },
        },
      });
      window.localStorage.setItem("groundwork-session-id", session.id);
      const api = installFakeApi({ session });
      render(<App />);

      const service = await screen.findByTestId("gw-node-service");
      const client = await screen.findByTestId("gw-node-client");
      const client2 = await screen.findByTestId("gw-node-client2");
      await waitFor(() => {
        expect(
          service.closest<HTMLElement>(".react-flow__node")?.style.visibility,
        ).toBe("visible");
        expect(
          client2.closest<HTMLElement>(".react-flow__node")?.style.visibility,
        ).toBe("visible");
      });

      const clientSource = client.querySelector<HTMLElement>(
        ".react-flow__handle.source:not(.gw-handle-hidden)",
      );
      const serviceVisibleTarget = service.querySelector<HTMLElement>(
        ".react-flow__handle.target:not(.gw-handle-hidden)",
      );
      const serviceHiddenSource = service.querySelector<HTMLElement>(
        ".react-flow__handle.source.gw-handle-hidden",
      );
      const client2VisibleSource = client2.querySelector<HTMLElement>(
        ".react-flow__handle.source:not(.gw-handle-hidden)",
      );
      const client2HiddenTarget = client2.querySelector<HTMLElement>(
        ".react-flow__handle.target.gw-handle-hidden",
      );
      expect(clientSource).not.toBeNull();
      expect(serviceVisibleTarget).not.toBeNull();
      expect(serviceHiddenSource).not.toBeNull();
      expect(client2VisibleSource).not.toBeNull();
      expect(client2HiddenTarget).not.toBeNull();
      if (
        clientSource === null ||
        serviceVisibleTarget === null ||
        serviceHiddenSource === null ||
        client2VisibleSource === null ||
        client2HiddenTarget === null
      ) {
        return;
      }

      const dragTo = (start: Element, drop: { x: number; y: number }) => {
        const from = centerOf(start);
        act(() => {
          dispatchMouse(start, "mousedown", {
            button: 0,
            clientX: from.x,
            clientY: from.y,
          });
        });
        act(() => {
          dispatchMouse(document, "mousemove", {
            clientX: drop.x,
            clientY: drop.y,
          });
        });
        act(() => {
          dispatchMouse(document, "mouseup", {
            button: 0,
            clientX: drop.x,
            clientY: drop.y,
          });
        });
      };
      const towardHidden = (hidden: Element, visible: Element) => {
        const hiddenCenter = centerOf(hidden);
        const visibleCenter = centerOf(visible);
        return {
          x: hiddenCenter.x * 0.6 + visibleCenter.x * 0.4,
          y: hiddenCenter.y * 0.6 + visibleCenter.y * 0.4,
        };
      };

      dragTo(
        clientSource,
        towardHidden(serviceHiddenSource, serviceVisibleTarget),
      );
      await screen.findByText("7 nodes · 5 edges");
      await waitFor(
        () => {
          const last = api.graphSaves[api.graphSaves.length - 1];
          expect(last?.document.edges).toHaveLength(5);
          expect(
            last?.document.edges.some(
              (edge) =>
                edge.source_node_id === "client" &&
                edge.target_node_id === "service",
            ),
          ).toBe(true);
        },
        { timeout: 4000 },
      );

      dragTo(
        serviceVisibleTarget,
        towardHidden(client2HiddenTarget, client2VisibleSource),
      );
      await screen.findByText("7 nodes · 6 edges");
      await waitFor(
        () => {
          const last = api.graphSaves[api.graphSaves.length - 1];
          expect(last?.document.edges).toHaveLength(6);
          expect(
            last?.document.edges.some(
              (edge) =>
                edge.source_node_id === "client2" &&
                edge.target_node_id === "service",
            ),
          ).toBe(true);
        },
        { timeout: 4000 },
      );
    } finally {
      cleanup();
      restoreGeometry();
    }
  });
});
