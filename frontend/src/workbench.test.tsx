import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import {
  installFakeApi,
  makeProblem,
  makeSession,
} from "./test/fakeApi";
import { emptyArtifacts, blankEntity } from "./lib/artifacts";

const SESSION_KEY = "groundwork-session-id";

beforeEach(() => {
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  document.documentElement.classList.remove("dark");
});

function changeByLabel(label: string, value: string): void {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

describe("workbench Phase 1 and Phase 2 editors", () => {
  it("keeps pre-existing rows collapsed after a reload", async () => {
    const session = makeSession({
      current_phase: 1,
      unlocked_phase: 2,
      artifacts: {
        ...emptyArtifacts(),
        functional_requirements: [
          { id: "fr_1", priority: "P0", text: "Create short links" },
        ],
        entities: [{ ...blankEntity("entity_1"), name: "Link" }],
      },
    });
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    await screen.findByRole("button", { name: "Add requirement" });
    expect(
      screen.getByRole("button", { name: "Edit functional requirement 1" }),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Functional requirement 1")).toBeNull();

    fireEvent.click(screen.getByRole("tab", { name: "Schema & API" }));
    expect(
      await screen.findByRole("button", { name: "Edit entity 1" }),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Entity 1 name")).toBeNull();
  });

  it("pins the phase pill to the furthest phase reached, not the open tab", async () => {
    const session = makeSession({ current_phase: 1, unlocked_phase: 3 });
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    await screen.findByRole("button", { name: "Add requirement" });
    expect(screen.getByText("Phase 3 · Architecture")).toBeInTheDocument();
    expect(screen.queryByText("Phase 1 · Scoping")).toBeNull();
  });

  it("shows only the NFR title when the row is collapsed", async () => {
    const session = makeSession({
      current_phase: 1,
      unlocked_phase: 1,
      artifacts: {
        ...emptyArtifacts(),
        non_functional_requirements: [
          {
            id: "nfr_1",
            text: "The API must stay responsive under peak load",
            metric: "p99 latency",
            threshold: "200",
            unit: "ms",
            scope: "reads",
          },
        ],
      },
    });
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    const row = await screen.findByRole("button", {
      name: "Edit non-functional requirement 1",
    });
    expect(
      within(row).getByText("The API must stay responsive under peak load"),
    ).toBeInTheDocument();
    expect(within(row).queryByText(/p99 latency/)).toBeNull();
  });

  it("expands a collapsed data flow step from its row", async () => {
    const session = makeSession({
      current_phase: 2,
      unlocked_phase: 2,
      artifacts: {
        ...emptyArtifacts(),
        data_flow: {
          steps: [
            {
              id: "step_1",
              description: "Validate the token and resolve the target URL",
            },
          ],
        },
      },
    });
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    fireEvent.click(
      await screen.findByRole("button", {
        name: "Edit data flow step 1",
      }),
    );
    expect(screen.getByLabelText("Data flow step 1")).toHaveValue(
      "Validate the token and resolve the target URL",
    );
  });

  it("expands a collapsed requirement by clicking its row, not only the arrow", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    changeByLabel("Functional requirement 1", "Create short links");
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));
    expect(screen.queryByLabelText("Functional requirement 1")).toBeNull();

    fireEvent.click(screen.getByText("Create short links"));
    const field = screen.getByLabelText("Functional requirement 1");
    expect(field.tagName).toBe("TEXTAREA");
  });

  it("starts a session, completes the Phase 1 gate, and unlocks Phase 2", async () => {
    const api = installFakeApi();
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));

    await screen.findByRole("button", { name: "Add requirement" });
    expect(screen.getByText(makeProblem().public_prompt)).toBeInTheDocument();
    expect(api.createCalls).toBe(1);
    expect(screen.getByText(/satisfy the Phase 1 gate/)).toBeInTheDocument();

    const schemaTab = screen.getByRole("tab", { name: "Schema & API" });
    expect(schemaTab).toHaveAttribute("aria-disabled", "true");
    expect(
      screen.getByRole("button", { name: /Continue to Phase 2/ }),
    ).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    changeByLabel("Functional requirement 1", "Create short links");
    // "Done" is the commit gesture for an open draft row (spec §5.2); typing
    // alone no longer schedules a save.
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));
    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    changeByLabel("Functional requirement 2", "Redirect short links");
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));

    fireEvent.click(screen.getByRole("button", { name: "Add NFR" }));
    changeByLabel("Non-functional requirement 1", "p99 redirect latency < 100 ms");
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));

    await waitFor(() => expect(api.saves.length).toBeGreaterThan(0), {
      timeout: 3000,
    });
    await waitFor(
      () =>
        expect(screen.getByRole("tab", { name: "Schema & API" })).not.toHaveAttribute(
          "aria-disabled",
          "true",
        ),
      { timeout: 3000 },
    );
    expect(screen.getByLabelText("Requirements gate: passed")).toBeInTheDocument();
    expect(screen.queryByText(/satisfy the Phase 1 gate/)).toBeNull();
    expect(
      screen.queryByRole("button", { name: /Continue to Phase 2/ }),
    ).toBeNull();

    const lastSave = api.saves[api.saves.length - 1];
    expect(lastSave?.functional_requirements).toHaveLength(2);
    expect(lastSave?.non_functional_requirements[0]?.text).toContain("100 ms");

    fireEvent.click(screen.getByRole("tab", { name: "Schema & API" }));
    await waitFor(() => expect(api.phaseCalls).toContain(2), { timeout: 3000 });

    fireEvent.click(await screen.findByRole("button", { name: "Add entity" }));
    changeByLabel("Entity 1 name", "Link");
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));

    fireEvent.click(screen.getByRole("button", { name: "Add operation" }));
    changeByLabel("Path for operation 1", "/v1/links");
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));

    await waitFor(
      () => expect(screen.getByLabelText("Schema & API gate: passed")).toBeInTheDocument(),
      { timeout: 3000 },
    );
    expect(
      screen.queryByRole("button", { name: /Continue to Phase 3/ }),
    ).toBeNull();
  });

  it("places the remove control left of the Done control when an entry is expanded", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    changeByLabel("Functional requirement 1", "Create short links");

    fireEvent.click(screen.getByRole("button", { name: "Done >" }));
    fireEvent.click(
      screen.getByRole("button", { name: "Edit functional requirement 1" }),
    );

    const remove = screen.getByRole("button", {
      name: "Remove functional requirement 1",
    });
    const done = screen.getByRole("button", { name: "Done >" });
    expect(
      remove.compareDocumentPosition(done) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("uses the shared combobox for the relationship target selector", async () => {
    const session = makeSession({
      current_phase: 2,
      unlocked_phase: 2,
      artifacts: {
        ...emptyArtifacts(),
        entities: [
          { ...blankEntity("entity_1"), name: "Link" },
          { ...blankEntity("entity_2"), name: "User" },
        ],
      },
    });
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Edit entity 1" }),
    );
    fireEvent.click(
      await screen.findByRole("button", { name: /Add relationship/ }),
    );
    const target = await screen.findByRole("button", {
      name: "Relationship 1 target",
    });
    expect(target).toHaveAttribute("aria-haspopup", "listbox");

    fireEvent.click(target);
    expect(
      await screen.findByRole("listbox", {
        name: "Relationship 1 target options",
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "User" })).toBeInTheDocument();
  });

  it("shows the structured target grid for the active NFR", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    fireEvent.click(screen.getByRole("button", { name: "Add NFR" }));
    expect(screen.getByLabelText("Metric")).toBeInTheDocument();
    expect(screen.getByLabelText("Threshold")).toBeInTheDocument();
    expect(api.createCalls).toBe(1);
  });

  it("adds the next row with Enter and through the command palette", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    const first = screen.getByLabelText("Functional requirement 1");
    fireEvent.change(first, { target: { value: "Create links" } });
    fireEvent.keyDown(first, { key: "Enter" });

    expect(screen.getByLabelText("Functional requirement 2")).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const palette = await screen.findByRole("dialog", { name: "Command palette" });
    fireEvent.click(
      screen.getByRole("button", { name: /Add non-functional requirement/ }),
    );
    expect(palette).not.toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", {
        name: "Edit non-functional requirement 1",
      }),
    );
    expect(screen.getByLabelText("Non-functional requirement 1")).toBeInTheDocument();
  });

  it("shows a retryable save error and saves on retry", async () => {
    const session = makeSession({
      artifacts: {
        ...emptyArtifacts(),
        functional_requirements: [{ id: "fr_1", priority: "P0", text: "Create links" }],
      },
    });
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await screen.findByRole("button", { name: "Add requirement" });
    api.failNextSaveWith = 500;

    fireEvent.click(
      screen.getByRole("button", { name: "Edit functional requirement 1" }),
    );
    changeByLabel("Functional requirement 1", "Create and redirect links");
    // "Done" commits the draft immediately, so the save (and its failure)
    // happen without waiting for the idle window.
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));

    await waitFor(
      () => expect(screen.getByLabelText("Save failed")).toBeInTheDocument(),
      { timeout: 3000 },
    );
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(
      () => expect(screen.getByLabelText("Saved")).toBeInTheDocument(),
      { timeout: 3000 },
    );
  });

  it("recovers from a stale revision conflict on save instead of blocking edits", async () => {
    const session = makeSession({
      artifacts: {
        ...emptyArtifacts(),
        functional_requirements: [
          { id: "fr_1", priority: "P0", text: "Create links" },
        ],
      },
    });
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await screen.findByRole("button", { name: "Add requirement" });

    // Another writer advances the session after this client loaded it (for
    // example a committed Deep Dive turn). The client's expected revision is
    // now stale.
    api.advanceRevision();
    api.advanceRevision();

    fireEvent.click(
      screen.getByRole("button", { name: "Edit functional requirement 1" }),
    );
    changeByLabel("Functional requirement 1", "Create and redirect links");
    // "Done" flushes the draft right away, so the conflict and its recovery
    // both happen without waiting for the idle window.
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));

    await waitFor(
      () => expect(screen.getByLabelText("Saved")).toBeInTheDocument(),
      { timeout: 3000 },
    );
    expect(api.saves.length).toBeGreaterThan(0);
    expect(
      api.saves[api.saves.length - 1]?.functional_requirements[0]?.text,
    ).toBe("Create and redirect links");
    // The first attempt conflicted, then the client retried against the server's
    // current revision instead of leaving the draft unsaved.
    expect(api.saveExpectedRevisions[0]).toBe(0);
    expect(api.saveExpectedRevisions).toContain(null);
  });

  it("keeps keystrokes client-side and persists the draft after the idle window", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    // Let the add's committed save land before switching to the controlled
    // clock so the assertions below isolate the draft-typing behavior.
    await waitFor(() => expect(api.saves.length).toBeGreaterThan(0));
    const baseline = api.saves.length;

    vi.useFakeTimers();
    try {
      changeByLabel("Functional requirement 1", "Create short links");
      // A pending draft is reported as unsaved, never as an in-flight save.
      expect(screen.getByLabelText("Unsaved changes")).toBeInTheDocument();
      expect(screen.queryByLabelText("Saving")).toBeNull();

      // Just before the 3 s idle deadline nothing has been sent.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2999);
      });
      expect(api.saves.length).toBe(baseline);
      expect(screen.getByLabelText("Unsaved changes")).toBeInTheDocument();

      // Crossing the deadline persists exactly one snapshot.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1);
      });
      expect(api.saves.length).toBe(baseline + 1);
      expect(
        api.saves[api.saves.length - 1]?.functional_requirements[0]?.text,
      ).toBe("Create short links");
      expect(screen.getByLabelText("Saved")).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  }, 10000);

  it("saves immediately when Done commits a drafted row", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    await waitFor(() => expect(api.saves.length).toBeGreaterThan(0));
    const baseline = api.saves.length;

    changeByLabel("Functional requirement 1", "Create short links");
    expect(screen.getByLabelText("Unsaved changes")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));
    expect(screen.queryByLabelText("Functional requirement 1")).toBeNull();

    await waitFor(() => expect(api.saves.length).toBeGreaterThan(baseline));
    expect(
      api.saves[api.saves.length - 1]?.functional_requirements[0]?.text,
    ).toBe("Create short links");
    await waitFor(() =>
      expect(screen.getByLabelText("Saved")).toBeInTheDocument(),
    );
  });

  it("does not postpone a committed save when draft input follows", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    vi.useFakeTimers();
    try {
      // "Add requirement" is a committed change with a 700 ms deadline.
      fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
      // Typing 100 ms later is draft input with its own 3 s idle deadline,
      // but it must not push the committed save back.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(100);
      });
      changeByLabel("Functional requirement 1", "Create short links");
      await act(async () => {
        await vi.advanceTimersByTimeAsync(600);
      });
      expect(api.saves.length).toBe(1);
      expect(api.saves[0]?.functional_requirements[0]?.text).toBe(
        "Create short links",
      );
    } finally {
      vi.useRealTimers();
    }
  }, 10000);

  it("waits for the idle window for drafts typed while a save is in flight", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    await waitFor(() => expect(api.saves.length).toBeGreaterThan(0));
    const baseline = api.saves.length;

    vi.useFakeTimers();
    let releaseSave!: () => void;
    api.saveGate = new Promise<void>((resolve) => {
      releaseSave = resolve;
    });
    try {
      changeByLabel("Functional requirement 1", "first");
      await act(async () => {
        await vi.advanceTimersByTimeAsync(3000);
      });
      // The idle save is in flight and held at the gate.
      expect(api.saves.length).toBe(baseline);

      // Type while the request is pending, then let the response through.
      changeByLabel("Functional requirement 1", "first second");
      // A request is still in flight, so the strip keeps reporting Saving
      // rather than dropping into the pending Unsaved changes state.
      expect(screen.getByLabelText("Saving")).toBeInTheDocument();
      expect(screen.queryByLabelText("Unsaved changes")).toBeNull();
      releaseSave();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
        for (let i = 0; i < 20; i += 1) {
          await Promise.resolve();
        }
      });
      // The in-flight save persisted the earlier snapshot; the newer draft
      // must wait for its own idle window instead of saving again right away.
      expect(api.saves.length).toBe(baseline + 1);
      expect(api.saves[baseline]?.functional_requirements[0]?.text).toBe("first");
      // The acknowledgement does not cover the newer draft, so the strip must
      // not claim everything is saved.
      expect(screen.getByLabelText("Unsaved changes")).toBeInTheDocument();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(2999);
      });
      expect(api.saves.length).toBe(baseline + 1);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1);
      });
      expect(api.saves.length).toBe(baseline + 2);
      expect(api.saves[baseline + 1]?.functional_requirements[0]?.text).toBe(
        "first second",
      );
      expect(screen.getByLabelText("Saved")).toBeInTheDocument();
    } finally {
      api.saveGate = null;
      vi.useRealTimers();
    }
  }, 10000);

  it("persists both artifacts and graph when both are dirty in one window", async () => {
    const api = installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    const palette = screen.getByRole("region", { name: "Component palette" });

    vi.useFakeTimers();
    try {
      // Two committed changes and a draft land in the same 700 ms window: a
      // requirement row with text and a canvas component.
      fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
      changeByLabel("Functional requirement 1", "Create short links");
      fireEvent.click(within(palette).getByRole("button", { name: "Service" }));
      expect(api.saves.length).toBe(0);
      expect(api.graphSaves.length).toBe(0);

      await act(async () => {
        await vi.advanceTimersByTimeAsync(700);
        for (let i = 0; i < 20; i += 1) {
          await Promise.resolve();
        }
      });
      // The one scheduled pass must persist both resources; a graph-only
      // pass would strand the artifact edit with no timer to save it.
      expect(api.graphSaves.length).toBe(1);
      expect(api.saves.length).toBe(1);
      expect(api.saves[0]?.functional_requirements).toHaveLength(1);
      expect(api.saves[0]?.functional_requirements[0]?.text).toBe(
        "Create short links",
      );
      expect(api.graphSaves[0]?.document.nodes).toHaveLength(1);
      expect(screen.getByLabelText("Saved")).toBeInTheDocument();

      // Nothing else is pending, so no further saves happen.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(api.graphSaves.length).toBe(1);
      expect(api.saves.length).toBe(1);
    } finally {
      vi.useRealTimers();
    }
  }, 10000);
});

describe("clarification panel", () => {
  it("asks a grounded question and updates the budget", async () => {
    const session = makeSession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await screen.findByRole("button", { name: "Add requirement" });
    fireEvent.click(screen.getByRole("button", { name: "Ask question" }));
    const input = screen.getByLabelText("Clarifying question");
    fireEvent.change(input, { target: { value: "How long are the short codes?" } });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(await screen.findAllByText("Short codes are exactly 7 characters.")).toHaveLength(1);
    expect(screen.getByText("1/5 asked")).toBeInTheDocument();
    expect(screen.queryByText("F_CODE_FORMAT")).toBeNull();
    expect(api.clarifications).toHaveLength(1);
  });

  it("surfaces a provider failure with a retry", async () => {
    const session = makeSession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    api.failNextClarificationWith = 502;
    render(<App />);

    await screen.findByRole("button", { name: "Add requirement" });
    fireEvent.click(screen.getByRole("button", { name: "Ask question" }));
    const input = screen.getByLabelText("Clarifying question");
    fireEvent.change(input, { target: { value: "Are custom aliases supported?" } });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(
      await screen.findByText("The interviewer is temporarily unavailable."),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findAllByText("Short codes are exactly 7 characters.")).toHaveLength(1);
  });
});

describe("keyboard and accessibility", () => {
  it("exposes field labels, toggles disclosures, and closes the shortcut map with Escape", async () => {
    installFakeApi();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }));
    await screen.findByRole("button", { name: "Add requirement" });

    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    expect(screen.getByLabelText("Functional requirement 1")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "P0" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Add NFR" }));
    expect(screen.getByLabelText("Threshold")).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "?" });
    expect(
      await screen.findByRole("dialog", { name: "Keyboard shortcuts" }),
    ).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});
