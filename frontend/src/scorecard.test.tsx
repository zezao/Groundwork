import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import App from "./App";
import { ScorecardView } from "./components/submission/ScorecardView";
import type { GraphDocument } from "./contracts";
import {
  installFakeApi,
  makeModelEvaluator,
  makeScorecard,
  makeSession,
} from "./test/fakeApi";

const SESSION_KEY = "groundwork-session-id";

const graph: GraphDocument = {
  schema_version: 1,
  nodes: [
    {
      id: "node-client",
      role: "client",
      custom_role_name: null,
      label: "Browser Client",
      technology: null,
      subtitle: null,
      icon_key: null,
      annotations: [],
    },
    {
      id: "node-api",
      role: "api_gateway",
      custom_role_name: null,
      label: "API Gateway",
      technology: null,
      subtitle: null,
      icon_key: null,
      annotations: [],
    },
  ],
  edges: [
    {
      id: "edge-1",
      source_node_id: "node-client",
      target_node_id: "node-api",
      label: null,
      protocol: null,
      interaction_pattern: "synchronous",
      custom_interaction_name: null,
      purpose: null,
      annotations: [],
    },
  ],
};

function populatedSession() {
  return makeSession({
    current_phase: 1,
    unlocked_phase: 3,
    graph_document: graph,
    artifacts: {
      functional_requirements: [
        { id: "fr_1", priority: "P0", text: "Create short links" },
        { id: "fr_2", priority: "P0", text: "Redirect short links" },
      ],
      non_functional_requirements: [
        {
          id: "nfr_1",
          text: "p99 redirect latency < 100 ms",
          metric: null,
          threshold: null,
          unit: null,
          scope: null,
        },
      ],
      assumptions: [{ id: "as_1", text: "Reads greatly outnumber writes" }],
      estimates: [],
      entities: [
        {
          id: "ent_1",
          name: "Link",
          purpose: null,
          fields: [],
          keys: [],
          relationships: [],
          lifecycle_notes: null,
        },
      ],
      api_operations: [
        {
          id: "op_1",
          interface_type: "rest",
          custom_interface_type: null,
          method: "POST",
          path_or_name: "/v1/links",
          purpose: null,
          supports_requirement_ids: ["fr_1"],
          request: null,
          response: null,
          auth: null,
          idempotency: null,
          error_semantics: null,
          consistency: null,
          pagination: null,
          ordering: null,
        },
      ],
      data_flow: null,
    },
  });
}

async function openReviewAndSubmit() {
  const dialogButton = await screen.findByRole("button", {
    name: "Review & finish",
  });
  fireEvent.click(dialogButton);
  const dialog = await screen.findByRole("dialog", {
    name: "Submission review",
  });
  fireEvent.click(
    within(dialog).getByRole("button", { name: "Confirm & evaluate" }),
  );
  await screen.findByRole("heading", {
    name: "Mocked evaluator (not a real model)",
  });
  return dialog;
}

beforeEach(() => {
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  document.documentElement.classList.remove("dark");
});

describe("submission review and scorecard", () => {
  it("reviews the submission, confirms explicitly, and renders the mocked scorecard", async () => {
    const session = populatedSession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    const dialogButton = await screen.findByRole("button", {
      name: "Review & finish",
    });
    fireEvent.click(dialogButton);

    const dialog = await screen.findByRole("dialog", {
      name: "Submission review",
    });
    expect(within(dialog).getByText("Requirements")).toBeInTheDocument();
    expect(within(dialog).getByText(/2 items/)).toBeInTheDocument();
    expect(
      within(dialog).getByText("Mocked evaluator (not a real model)"),
    ).toBeInTheDocument();
    expect(within(dialog).getByText("Unverified")).toBeInTheDocument();
    expect(within(dialog).queryByText("Verified")).toBeNull();

    fireEvent.click(
      within(dialog).getByRole("button", { name: "Confirm & evaluate" }),
    );

    await screen.findByRole("heading", {
      name: "Mocked evaluator (not a real model)",
    });
    expect(api.revisionCalls).toBe(1);

    const pass = screen.getAllByText("PASS");
    expect(pass.length).toBeGreaterThan(0);
    expect(screen.getByText("PARTIAL")).toBeInTheDocument();
    expect(screen.getByText("Unverified")).toBeInTheDocument();
    expect(screen.queryByText("Verified")).toBeNull();

    expect(screen.getByText(/Create short links/)).toBeInTheDocument();
    expect(screen.getByText("Static findings")).toBeInTheDocument();
    expect(
      screen.getByText(/is not listed as supported by any API operation/),
    ).toBeInTheDocument();

    expect(screen.getByText("Reference solution")).toBeInTheDocument();
    expect(screen.getByText("UNLOCKED")).toBeInTheDocument();
    expect(screen.getByText("KEY GENERATION")).toBeInTheDocument();
    expect(
      screen.getByText(/Generate a short base62 key/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/does not reduce the result to a single aggregate score/),
    ).toBeInTheDocument();
  });

  it("renders ordered reference sections authored for a different problem", () => {
    const session = populatedSession();
    const scorecard = {
      ...makeScorecard(session),
      reference_solution: {
        requirements_restated: "Chat requirements are restated here.",
        sections: [
          {
            key: "delivery_path",
            title: "Real-time delivery path",
            content: "Fan-out workers route messages by channel partition.",
          },
          {
            key: "presence_and_history",
            title: "Presence and history",
            content: "Connection gateways track presence with heartbeats.",
          },
        ],
        alternatives: [],
        strong_deep_dive: [],
      },
    };
    render(
      <ScorecardView
        scorecard={scorecard}
        problemTitle="Real-Time Chat"
        onBack={() => undefined}
        onResubmit={() => undefined}
      />,
    );

    const delivery = screen.getByText("REAL-TIME DELIVERY PATH");
    const presence = screen.getByText("PRESENCE AND HISTORY");
    expect(delivery).toBeInTheDocument();
    expect(presence).toBeInTheDocument();
    expect(
      delivery.compareDocumentPosition(presence) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).not.toBe(0);
    expect(
      screen.getByText(/Fan-out workers route messages by channel partition/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Connection gateways track presence with heartbeats/),
    ).toBeInTheDocument();
    expect(screen.queryByText("REDIRECT PATH")).toBeNull();
    expect(screen.queryByText("ANALYTICS PATH")).toBeNull();
  });

  it("refreshes the review and retries when the submission revision conflicts", async () => {
    const session = populatedSession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Review & finish" }),
    );
    const dialog = await screen.findByRole("dialog", {
      name: "Submission review",
    });

    // Another operation advances the session after the review was opened, so
    // the review's expected revision is stale.
    api.advanceRevision();

    fireEvent.click(
      within(dialog).getByRole("button", { name: "Confirm & evaluate" }),
    );

    await screen.findByRole("heading", {
      name: "Mocked evaluator (not a real model)",
    });
    // The first submission conflicted and was retried against the refreshed
    // revision, not surfaced as a blocking error.
    expect(api.revisionCalls).toBe(2);
    expect(screen.queryByText(/revision conflict/i)).toBeNull();
  });

  it("marks a completed scorecard stale after the draft changes", async () => {
    const session = populatedSession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    render(<App />);

    await openReviewAndSubmit();

    fireEvent.click(screen.getByRole("button", { name: "Edit in workbench" }));
    await screen.findByRole("button", { name: "Add requirement" });

    const savesBefore = api.saves.length;
    fireEvent.click(screen.getByRole("button", { name: "Add requirement" }));
    fireEvent.change(screen.getByLabelText("Functional requirement 3"), {
      target: { value: "List click analytics" },
    });
    // "Done" commits the drafted requirement immediately (spec §5.2).
    fireEvent.click(screen.getByRole("button", { name: "Done >" }));
    await waitFor(() => expect(api.saves.length).toBeGreaterThan(savesBefore), {
      timeout: 3000,
    });

    fireEvent.click(screen.getByRole("button", { name: "Scorecard" }));

    await screen.findByText("Stale");
    expect(
      screen.getByText(/You edited this design after this evaluation/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Review & resubmit" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Verified")).toBeNull();
  });
});

describe("scorecard staleness after submission", () => {
  it("uses the submitted revision number in the review, not the draft counter", async () => {
    const session = populatedSession();
    session.revision = 276;
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session });
    render(<App />);

    const dialogButton = await screen.findByRole("button", {
      name: "Review & finish",
    });
    fireEvent.click(dialogButton);

    const dialog = await screen.findByRole("dialog", {
      name: "Submission review",
    });
    expect(within(dialog).getByText("rev 1")).toBeInTheDocument();
    expect(within(dialog).queryByText("rev 277")).toBeNull();
  });

  it("does not mark a scorecard stale when only unmirrored semantic content differs from the cached session snapshot", async () => {
    const session = populatedSession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    const api = installFakeApi({ session });
    api.submittedSemanticHash = "c".repeat(64);
    render(<App />);

    await openReviewAndSubmit();

    expect(screen.queryByText("Stale")).toBeNull();
    expect(
      screen.queryByText(/You edited this design after this evaluation/),
    ).toBeNull();
  });
});

describe("real model evaluator in the scorecard", () => {
  it("shows the provider, model, and unverified label from the registry, not the mock", async () => {
    const session = populatedSession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({ session, evaluator: makeModelEvaluator() });
    render(<App />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Review & finish" }),
    );
    const dialog = await screen.findByRole("dialog", {
      name: "Submission review",
    });
    expect(within(dialog).getByText("deepseek · deepseek-chat")).toBeInTheDocument();
    expect(within(dialog).getByText("Unverified")).toBeInTheDocument();
    expect(
      within(dialog).queryByText("Mocked evaluator (not a real model)"),
    ).toBeNull();

    fireEvent.click(
      within(dialog).getByRole("button", { name: "Confirm & evaluate" }),
    );

    await screen.findByRole("heading", { name: "Evaluation completed" });
    expect(screen.getByText("deepseek · deepseek-chat")).toBeInTheDocument();
    expect(screen.getByText("Unverified")).toBeInTheDocument();
    expect(screen.queryByText("Verified")).toBeNull();
    expect(screen.getByText(/has not been checked/)).toBeInTheDocument();
    expect(
      screen.queryByText("Mocked evaluator (not a real model)"),
    ).toBeNull();
    expect(
      screen.queryByText(/produced by a deterministic mock evaluator/),
    ).toBeNull();
  });

  it("shows the verified label and notice for a registry-verified model", async () => {
    const session = populatedSession();
    window.localStorage.setItem(SESSION_KEY, session.id);
    installFakeApi({
      session,
      evaluator: makeModelEvaluator({
        calibration_status: "verified",
        verified: true,
        notice:
          "This evaluator combination met Groundwork's calibration gates on a small fixture set. That is not a claim of general accuracy.",
      }),
    });
    render(<App />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Review & finish" }),
    );
    const dialog = await screen.findByRole("dialog", {
      name: "Submission review",
    });
    expect(within(dialog).getByText("deepseek · deepseek-chat")).toBeInTheDocument();
    expect(within(dialog).getByText("Verified")).toBeInTheDocument();
    expect(within(dialog).queryByText("Unverified")).toBeNull();
    expect(
      within(dialog).queryByText("Mocked evaluator (not a real model)"),
    ).toBeNull();

    fireEvent.click(
      within(dialog).getByRole("button", { name: "Confirm & evaluate" }),
    );

    await screen.findByRole("heading", { name: "Evaluation completed" });
    expect(screen.getByText("deepseek · deepseek-chat")).toBeInTheDocument();
    expect(screen.getByText("Verified")).toBeInTheDocument();
    expect(screen.queryByText("Unverified")).toBeNull();
    expect(
      screen.getByText(/met Groundwork's calibration gates/),
    ).toBeInTheDocument();
    expect(
      screen.queryByText("Mocked evaluator (not a real model)"),
    ).toBeNull();
  });
});
