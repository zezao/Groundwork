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
      await screen.findByRole("button", { name: "Delete connection" }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /More details/ }));
    fireEvent.change(screen.getByLabelText("Interaction pattern"), {
      target: { value: "asynchronous" },
    });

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
});
