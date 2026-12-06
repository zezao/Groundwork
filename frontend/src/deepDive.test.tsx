import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import App from "./App";
import type { GraphDocument } from "./contracts";
import { installFakeApi, makeSession } from "./test/fakeApi";

const SESSION_KEY = "groundwork-session-id";

const graph: GraphDocument = {
  schema_version: 1,
  nodes: [
    {
      id: "node-a",
      role: "client",
      custom_role_name: null,
      label: "Browser Client",
      technology: null,
      subtitle: null,
      icon_key: null,
      annotations: [],
    },
    {
      id: "node-b",
      role: "service",
      custom_role_name: null,
      label: "Link Service",
      technology: null,
      subtitle: null,
      icon_key: null,
      annotations: [],
    },
  ],
  edges: [
    {
      id: "edge-1",
      source_node_id: "node-a",
      target_node_id: "node-b",
      label: null,
      protocol: null,
      interaction_pattern: "unspecified",
      custom_interaction_name: null,
      purpose: null,
      annotations: [],
    },
  ],
};

function readySession() {
  return makeSession({
    current_phase: 3,
    unlocked_phase: 3,
    graph_document: graph,
  });
}

beforeEach(() => {
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  document.documentElement.classList.remove("dark");
});

async function openPanel() {
  const button = await screen.findByRole("button", { name: "Deep Dives" });
  fireEvent.click(button);
  await screen.findByText("Ready for adaptive Deep Dives");
}

async function startDive() {
  await openPanel();
  fireEvent.click(screen.getByRole("button", { name: "Start Deep Dives" }));
  await screen.findByText(/extremely hot/);
}

describe("Deep Dive panel", () => {
  it("starts a probe, shows the hypothetical label and references, and submits an answer", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();

    expect(screen.getByText("Hypothetical")).toBeInTheDocument();
    expect(
      screen.getByText(/Highlighted on canvas:/).parentElement,
    ).toHaveTextContent("Browser Client");

    const composer = screen.getByLabelText("Deep Dive response");
    fireEvent.change(composer, {
      target: { value: "I would shard the hot key across cache replicas." },
    });
    expect(screen.getByText("Draft")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Submit response" }));

    await screen.findByText("Your response");
    await screen.findByText(/trade-offs would you accept/i);

    expect(
      api.deepDive.turns.some((turn) => turn.role === "candidate"),
    ).toBe(true);
    expect(api.deepDive.probes[0]?.follow_up_count).toBe(1);
  });

  it("keeps a saved answer after a provider failure and retries with the same key", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();
    api.failNextDeepDiveTurnWith = 502;

    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: { value: "Replicate the hot key and isolate tenant shards." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit response" }));

    await screen.findByText(
      /The interviewer didn't respond. Your answer is saved./,
    );
    expect(screen.getByText("Your response")).toBeInTheDocument();
    expect(screen.queryByText(/trade-offs would you accept/i)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));

    await screen.findByText(/trade-offs would you accept/i);
    await waitFor(() =>
      expect(
        screen.queryByText(/The interviewer didn't respond/i),
      ).toBeNull(),
    );
  });

  it("skips the active probe and offers the next probe", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();
    fireEvent.click(screen.getByRole("button", { name: "Skip probe" }));

    await screen.findByText("Probe closed");
    expect(
      screen.getByRole("button", { name: "Generate next probe" }),
    ).toBeInTheDocument();
    expect(api.deepDive.probes[0]?.status).toBe("skipped");
  });

  it("finishes early and shows a saved completion summary", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();
    fireEvent.click(screen.getByRole("button", { name: "Finish" }));

    await screen.findByText("Deep Dives finished early");
    expect(screen.getByText(/Session and architecture changes saved/)).toBeInTheDocument();
    expect(api.deepDive.status).toBe("finished_early");
  });

  it("revisits a previous probe read-only", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    await startDive();
    fireEvent.click(screen.getByRole("button", { name: "Skip probe" }));
    await screen.findByText("Probe closed");

    fireEvent.click(
      screen.getByRole("button", { name: /1\. Scalability & fan-out/ }),
    );

    await screen.findByRole("button", { name: "Back to current" });
    expect(screen.getByText(/read-only history/)).toBeInTheDocument();
  });

  it("disables the panel until the architecture gate is met", async () => {
    const session = makeSession({ current_phase: 1, unlocked_phase: 1 });
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    const button = await screen.findByRole("button", { name: "Deep Dives" });
    expect(button).toBeDisabled();
  });
});
