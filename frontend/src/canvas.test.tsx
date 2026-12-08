import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import App from "./App";
import { installFakeApi } from "./test/fakeApi";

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
});
