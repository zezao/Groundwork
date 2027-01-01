import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import App from "./App";
import type { ArtifactRef, GraphDocument, SnapshotArtifacts } from "./contracts";
import { emptyArtifacts } from "./lib/artifacts";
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

  it("renders human-readable highlight labels and never leaks internal reference tokens", async () => {
    const artifacts: SnapshotArtifacts = {
      ...emptyArtifacts(),
      functional_requirements: [
        { id: "fr_1", priority: "P0", text: "Users create short links" },
      ],
      non_functional_requirements: [
        {
          id: "nfr_1",
          text: "Redirect latency stays under 100 ms",
          metric: "latency",
          threshold: "100",
          unit: "ms",
          scope: null,
        },
      ],
      data_flow: {
        steps: [
          {
            id: "step_2",
            description: "Resolve the short code from the cache",
          },
        ],
      },
    };
    const session = makeSession({
      current_phase: 3,
      unlocked_phase: 3,
      graph_document: graph,
      artifacts,
    });
    const probeReferences: ArtifactRef[] = [
      { artifact_type: "graph_node", artifact_id: "node-a", field: null },
      { artifact_type: "graph_edge", artifact_id: "edge-1", field: null },
      { artifact_type: "requirement", artifact_id: "fr_1", field: "text" },
      { artifact_type: "nfr", artifact_id: "nfr_1", field: "text" },
      {
        artifact_type: "data_flow_step",
        artifact_id: "step_2",
        field: "description",
      },
      { artifact_type: "nfr", artifact_id: "nfr_99", field: null },
    ];
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session, probeReferences });
    render(<App />);

    await startDive();

    const summary = screen.getByText(/Highlighted on canvas:/).parentElement;
    expect(summary).toHaveTextContent("Browser Client");
    expect(summary).toHaveTextContent("Browser Client → Link Service");
    expect(summary).toHaveTextContent("Users create short links");
    expect(summary).toHaveTextContent("Redirect latency stays under 100 ms");
    expect(summary).toHaveTextContent("Resolve the short code from the cache");
    for (const token of [
      "node-a",
      "edge-1",
      "fr_1",
      "nfr_1",
      "nfr_99",
      "step_2",
    ]) {
      expect(summary?.textContent ?? "").not.toContain(token);
    }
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

  it("renders a deterministic validation failure as a recoverable state with a saved answer", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();
    api.failNextDeepDiveTurnValidation = true;

    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: { value: "Replicate the hot key across cache shards." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit response" }));

    // Human-readable message, never the raw error JSON or internal rule ids.
    await screen.findByText(/didn't pass validation/i);
    expect(screen.getByText("Your response")).toBeInTheDocument();
    expect(screen.queryByText(/tier2\.quantity_source/)).toBeNull();
    expect(screen.queryByText(/\{"violations"/)).toBeNull();

    // Explicit recovery actions are all available.
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Skip this probe" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Finish Deep Dives" }),
    ).toBeInTheDocument();

    // Retry succeeds and the interviewer resumes without losing the answer.
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await screen.findByText(/trade-offs would you accept/i);
    await waitFor(() =>
      expect(screen.queryByText(/didn't pass validation/i)).toBeNull(),
    );
    expect(screen.getByText("Your response")).toBeInTheDocument();
  });

  it("refreshes the client revision after a failed turn so edits are not blocked", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();
    const revisionAfterStart = api.session.revision;
    api.failNextDeepDiveTurnValidation = true;

    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: { value: "Replicate the hot key across cache shards." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit response" }));
    await screen.findByText(/didn't pass validation/i);

    // The backend committed the candidate turn and advanced the revision
    // before the interviewer call failed.
    const revisionAfterFailure = api.session.revision;
    expect(revisionAfterFailure).toBe(revisionAfterStart + 1);

    // Closing the panel exposes the artifact editor, and the next save must use
    // the refreshed revision instead of the stale pre-failure token.
    fireEvent.click(
      screen.getByRole("button", { name: "Collapse Deep Dive panel" }),
    );
    fireEvent.click(
      await screen.findByRole("button", { name: "Add entity" }),
    );
    fireEvent.change(screen.getByLabelText("Entity 1 name"), {
      target: { value: "Link" },
    });
    // "Done" commits the drafted name immediately (spec §5.2).
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));

    await waitFor(
      () => expect(api.saveExpectedRevisions.length).toBeGreaterThan(0),
      { timeout: 3000 },
    );
    expect(api.saveExpectedRevisions[0]).toBe(revisionAfterFailure);
    await waitFor(
      () => expect(screen.getByLabelText("Saved")).toBeInTheDocument(),
      { timeout: 3000 },
    );
  });

  it("flushes pending architecture edits before requesting the next interviewer turn", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();

    // Rename a component in the inspector. The edit is a draft that has not
    // saved when the candidate answers the probe.
    fireEvent.click(screen.getByTestId("gw-node-node-a"));
    expect(screen.getByLabelText("Label")).toHaveValue("Browser Client");
    fireEvent.change(screen.getByLabelText("Label"), {
      target: { value: "Web client" },
    });

    const turnsBefore = api.deepDive.turns.length;
    api.failNextSaveWith = 500;
    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: { value: "Replicate the hot key across cache shards." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit response" }));

    // The interviewer must not be asked to react to artifacts the server has
    // not seen, so a failed flush blocks the turn (spec §5.2).
    await waitFor(() =>
      expect(
        screen.getByText("Save your pending changes before continuing."),
      ).toBeInTheDocument(),
    );
    expect(api.deepDive.turns.length).toBe(turnsBefore);

    // The candidate edits the answer before retrying; the retry must submit
    // the current draft, not the text captured at the failed attempt.
    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: {
        value: "Replicate the hot key across cache shards and replicas.",
      },
    });

    // Once the save succeeds, the retry submits the answer and the flushed
    // rename rides along to the server. Hold the save response so we can
    // observe the ordering: no interviewer turn may be requested while the
    // save is still unacknowledged (§5.2).
    let releaseSave!: () => void;
    api.saveGate = new Promise<void>((resolve) => {
      releaseSave = resolve;
    });
    const alert = screen.getByRole("alert");
    fireEvent.click(within(alert).getByRole("button", { name: "Retry" }));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10));
    });
    expect(api.deepDive.turns.length).toBe(turnsBefore);

    releaseSave();
    api.saveGate = null;
    await waitFor(() =>
      expect(api.deepDive.turns.length).toBeGreaterThan(turnsBefore),
    );
    const candidateTurns = api.deepDive.turns.filter(
      (turn) => turn.role === "candidate",
    );
    expect(candidateTurns).toHaveLength(1);
    expect(candidateTurns[0]?.content).toBe(
      "Replicate the hot key across cache shards and replicas.",
    );
    expect(
      api.graphSaves[api.graphSaves.length - 1]?.document.nodes.find(
        (node) => node.id === "node-a",
      )?.label,
    ).toBe("Web client");
  });

  it("replays a dispatched turn with its original key after a flush failure", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();

    // Answer A is committed by the backend, then the provider fails. The turn
    // is now dispatched: revisiting it must replay the same key and content
    // instead of creating a second candidate message (docs/api-contracts.md).
    api.failNextDeepDiveTurnWith = 502;
    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: { value: "Replicate the hot key across cache shards." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit response" }));
    await screen.findByText(/The interviewer didn't respond/);

    // Edit both the architecture and the answer. The first Retry fails its
    // flush, replacing the error with session.save_required while the turn
    // stays dispatched.
    fireEvent.click(screen.getByTestId("gw-node-node-a"));
    fireEvent.change(screen.getByLabelText("Label"), {
      target: { value: "Web client" },
    });
    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: { value: "An edited follow-up thought." },
    });
    api.failNextSaveWith = 500;
    fireEvent.click(
      within(screen.getByRole("alert")).getByRole("button", { name: "Retry" }),
    );
    await screen.findByText("Save your pending changes before continuing.");
    expect(
      api.deepDive.turns.filter((turn) => turn.role === "candidate"),
    ).toHaveLength(1);

    fireEvent.click(
      within(screen.getByRole("alert")).getByRole("button", { name: "Retry" }),
    );
    await screen.findByText(/trade-offs would you accept/i);

    const turnPosts = api.fetch.mock.calls
      .filter(([input, init]) => {
        const url = typeof input === "string" ? input : input.toString();
        return url.endsWith("/deep-dive/turns") && init?.method === "POST";
      })
      .map(([, init]) => {
        const headers = (init?.headers ?? {}) as Record<string, string>;
        const body = JSON.parse(String(init?.body ?? "{}")) as {
          content: string;
        };
        return { key: headers["Idempotency-Key"], content: body.content };
      });
    expect(turnPosts).toHaveLength(2);
    expect(turnPosts[0]?.key).toBeTruthy();
    expect(turnPosts[1]?.key).toBe(turnPosts[0]?.key);
    expect(turnPosts[1]?.content).toBe(
      "Replicate the hot key across cache shards.",
    );

    // The original answer remains the only candidate turn, and the edited
    // draft is preserved in the composer for a follow-up.
    const candidates = api.deepDive.turns.filter(
      (turn) => turn.role === "candidate",
    );
    expect(candidates).toHaveLength(1);
    expect(candidates[0]?.content).toBe(
      "Replicate the hot key across cache shards.",
    );
    expect(screen.getByLabelText("Deep Dive response")).toHaveValue(
      "An edited follow-up thought.",
    );
    expect(
      api.graphSaves[api.graphSaves.length - 1]?.document.nodes.find(
        (node) => node.id === "node-a",
      )?.label,
    ).toBe("Web client");
  });

  it("does not send a cleared draft when retrying an unsent turn", async () => {
    const session = readySession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await startDive();

    // A pending architecture edit makes the flush fail before the answer is
    // ever sent, so the pending turn never dispatches.
    fireEvent.click(screen.getByTestId("gw-node-node-a"));
    fireEvent.change(screen.getByLabelText("Label"), {
      target: { value: "Web client" },
    });
    api.failNextSaveWith = 500;
    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: { value: "Replicate the hot key across cache shards." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit response" }));
    await screen.findByText("Save your pending changes before continuing.");
    expect(
      api.deepDive.turns.filter((turn) => turn.role === "candidate"),
    ).toHaveLength(0);

    // Clearing the answer drops the pending turn: Retry neither sends the
    // old text the composer no longer shows nor leaves a stale error.
    fireEvent.change(screen.getByLabelText("Deep Dive response"), {
      target: { value: "" },
    });
    fireEvent.click(
      within(screen.getByRole("alert")).getByRole("button", { name: "Retry" }),
    );
    await waitFor(() =>
      expect(
        screen.queryByText("Save your pending changes before continuing."),
      ).toBeNull(),
    );

    const turnPosts = api.fetch.mock.calls.filter(([input, init]) => {
      const url = typeof input === "string" ? input : input.toString();
      return url.endsWith("/deep-dive/turns") && init?.method === "POST";
    });
    expect(turnPosts).toHaveLength(0);
    expect(screen.getByLabelText("Deep Dive response")).toHaveValue("");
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
