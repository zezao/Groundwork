import { useEffect, useState } from "react";

import type { ArtifactRef, NodeRole } from "./contracts";

import { CanvasPane } from "./components/CanvasPane";
import { Button } from "./components/Button";
import { EMPTY_SELECTION, type CanvasSelectionState } from "./components/canvas/adapter";
import { DeepDivePanel } from "./components/deepdive/DeepDivePanel";
import { GateStrip } from "./components/GateStrip";
import { ShellHeader } from "./components/ShellHeader";
import { SpecDrawer } from "./components/SpecDrawer";
import { CommandPalette, ShortcutsDialog, type Command } from "./components/ShortcutDialogs";
import { ScorecardView } from "./components/submission/ScorecardView";
import { SubmissionReviewDialog } from "./components/submission/SubmissionReviewDialog";
import { Text } from "./components/Text";
import { ViewportNotice } from "./components/ViewportNotice";
import {
  blankApiOperation,
  blankAssumption,
  blankEntity,
  blankEstimate,
  blankNfr,
  blankRequirement,
  newApiId,
  newAssumptionId,
  newDataFlowStepId,
  newEntityId,
  newEstimateId,
  newNfrId,
  newRequirementId,
} from "./lib/artifacts";
import {
  createNode,
  insertNode,
  nextPosition,
  PALETTE_ROLES,
  ROLE_META,
} from "./lib/graph";
import {
  applyTheme,
  getInitialTheme,
  nextTheme,
  setStoredTheme,
  type Theme,
} from "./lib/theme";
import { useCanvasHighlight } from "./lib/useCanvasHighlight";
import { useDeepDive } from "./lib/useDeepDive";
import { useEvaluation } from "./lib/useEvaluation";
import { useWorkbench } from "./lib/useWorkbench";

export default function App() {
  const [theme, setTheme] = useState<Theme>(getInitialTheme);
  const [drawerOpen, setDrawerOpen] = useState(true);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [canvasSelection, setCanvasSelection] =
    useState<CanvasSelectionState>(EMPTY_SELECTION);
  const [deepDiveOpen, setDeepDiveOpen] = useState(false);
  const {
    highlight: canvasHighlight,
    highlightRefs,
    clear: clearHighlight,
  } = useCanvasHighlight();
  const workbench = useWorkbench();
  const deepDive = useDeepDive(workbench.session, deepDiveOpen);
  const evaluation = useEvaluation(workbench.flushSave);

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  useEffect(() => {
    if (!deepDiveOpen) {
      clearHighlight();
      return;
    }
    const probe = deepDive.viewedProbe;
    if (probe !== null) {
      highlightRefs(probe.references);
    } else {
      clearHighlight();
    }
  }, [deepDiveOpen, deepDive.viewedProbe, highlightRefs, clearHighlight]);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent): void {
      const target = event.target;
      const typing =
        target instanceof HTMLElement &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
        return;
      }
      if (event.key === "?" && !typing) {
        event.preventDefault();
        setShortcutsOpen(true);
        return;
      }
      if (event.key === "Escape") {
        setPaletteOpen(false);
        setShortcutsOpen(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  function toggleTheme(): void {
    setTheme((current) => {
      const next = nextTheme(current);
      setStoredTheme(next);
      return next;
    });
  }

  function addComponent(
    role: NodeRole,
    custom?: { customRoleName?: string; label?: string },
  ): void {
    const node = createNode(workbench.graph.document, role, {
      customRoleName: custom?.customRoleName,
      label: custom?.label,
    });
    workbench.updateGraph((state) =>
      insertNode(state, node, nextPosition(state)),
    );
    setCanvasSelection({ nodes: [node.id], edges: [] });
  }

  const { artifacts, updateArtifacts, session } = workbench;
  const ready = workbench.status === "ready" && session !== null;
  const phase2Unlocked = ready && (session?.unlocked_phase ?? 1) >= 2;
  const deepDiveAvailable = ready && (session?.unlocked_phase ?? 1) >= 3;

  function openSubmission(): void {
    if (session === null) {
      return;
    }
    void evaluation.openReview(session.id);
  }

  function confirmSubmission(): void {
    if (session === null) {
      return;
    }
    void evaluation.confirmSubmission(session.id);
  }

  function retryConfirm(): void {
    if (session === null) {
      return;
    }
    void evaluation.retryConfirm(session.id);
  }

  function viewScorecard(): void {
    if (session === null) {
      return;
    }
    void evaluation.showScorecard(session.id);
  }

  if (evaluation.view === "scorecard" && evaluation.scorecard !== null) {
    return (
      <ScorecardView
        scorecard={evaluation.scorecard}
        problemTitle={workbench.problem?.title ?? "Groundwork"}
        currentSemanticHash={session?.semantic_content_hash ?? null}
        onBack={evaluation.backToWorkbench}
        onResubmit={openSubmission}
        resubmitDisabled={!ready}
      />
    );
  }

  function toggleDeepDive(): void {
    if (!deepDiveAvailable) {
      return;
    }
    const next = !deepDiveOpen;
    setDeepDiveOpen(next);
    if (next) {
      void workbench.changePhase(3);
    }
  }

  function referenceLabel(ref: ArtifactRef): string {
    const nodes = workbench.graph.document.nodes;
    if (ref.artifact_type === "graph_node") {
      return (
        nodes.find((node) => node.id === ref.artifact_id)?.label ??
        ref.artifact_id
      );
    }
    if (ref.artifact_type === "graph_edge") {
      const edge = workbench.graph.document.edges.find(
        (candidate) => candidate.id === ref.artifact_id,
      );
      if (edge === undefined) {
        return ref.artifact_id;
      }
      const source =
        nodes.find((node) => node.id === edge.source_node_id)?.label ??
        edge.source_node_id;
      const target =
        nodes.find((node) => node.id === edge.target_node_id)?.label ??
        edge.target_node_id;
      return `${source} → ${target}`;
    }
    return ref.artifact_id;
  }

  const commands: Command[] = [];
  if (ready) {
    commands.push(
      {
        id: "add-requirement",
        label: "Add functional requirement",
        hint: "Phase 1",
        run: () => {
          const id = newRequirementId(artifacts);
          updateArtifacts((current) => ({
            ...current,
            functional_requirements: [
              ...current.functional_requirements,
              blankRequirement(id),
            ],
          }));
        },
      },
      {
        id: "add-nfr",
        label: "Add non-functional requirement",
        hint: "Phase 1",
        run: () => {
          const id = newNfrId(artifacts);
          updateArtifacts((current) => ({
            ...current,
            non_functional_requirements: [
              ...current.non_functional_requirements,
              blankNfr(id),
            ],
          }));
        },
      },
      {
        id: "add-assumption",
        label: "Add assumption",
        hint: "Phase 1",
        run: () => {
          const id = newAssumptionId(artifacts);
          updateArtifacts((current) => ({
            ...current,
            assumptions: [...current.assumptions, blankAssumption(id)],
          }));
        },
      },
      {
        id: "add-estimate",
        label: "Add capacity estimate",
        hint: "Phase 1",
        run: () => {
          const id = newEstimateId(artifacts);
          updateArtifacts((current) => ({
            ...current,
            estimates: [...current.estimates, blankEstimate(id)],
          }));
        },
      },
    );

    if (phase2Unlocked) {
      commands.push(
        {
          id: "add-entity",
          label: "Add entity",
          hint: "Phase 2",
          run: () => {
            const id = newEntityId(artifacts);
            updateArtifacts((current) => ({
              ...current,
              entities: [...current.entities, blankEntity(id)],
            }));
            void workbench.changePhase(2);
          },
        },
        {
          id: "add-operation",
          label: "Add API operation",
          hint: "Phase 2",
          run: () => {
            const id = newApiId(artifacts);
            updateArtifacts((current) => ({
              ...current,
              api_operations: [...current.api_operations, blankApiOperation(id)],
            }));
            void workbench.changePhase(2);
          },
        },
        {
          id: "add-data-flow",
          label: "Add data flow step",
          hint: "Phase 2",
          run: () => {
            const id = newDataFlowStepId(artifacts);
            updateArtifacts((current) => ({
              ...current,
              data_flow: {
                steps: [...(current.data_flow?.steps ?? []), { id, description: "" }],
              },
            }));
            void workbench.changePhase(2);
          },
        },
      );
    }

    for (const role of PALETTE_ROLES) {
      commands.push({
        id: `add-component-${role}`,
        label: `Add ${ROLE_META[role].label.toLowerCase()} component`,
        hint: "Canvas",
        run: () => addComponent(role),
      });
    }
    commands.push({
      id: "add-component-custom",
      label: "Add custom component",
      hint: "Canvas",
      run: () =>
        addComponent("custom", {
          customRoleName: "Custom",
          label: "Custom component",
        }),
    });

    commands.push({
      id: "toggle-deep-dive",
      label: deepDiveOpen ? "Close Deep Dives" : "Open Deep Dives",
      hint: deepDiveAvailable ? "Phase 3" : "Locked",
      run: toggleDeepDive,
    });

    commands.push(
      {
        id: "go-scope",
        label: "Go to Scope",
        hint: "Phase 1",
        run: () => void workbench.changePhase(1),
      },
      {
        id: "go-schema",
        label: "Go to Schema & API",
        hint: phase2Unlocked ? "Phase 2" : "Locked",
        run: () => {
          if (phase2Unlocked) {
            void workbench.changePhase(2);
          }
        },
      },
    );
  } else {
    commands.push({
      id: "retry-load",
      label: "Reload the workbench",
      run: workbench.retryLoad,
    });
  }
  if (ready) {
    commands.push(
      {
        id: "review-submission",
        label: "Review submission",
        hint: "Phase 4",
        run: openSubmission,
      },
      {
        id: "view-scorecard",
        label: "View latest scorecard",
        hint: "Phase 4",
        run: viewScorecard,
      },
    );
  }
  commands.push({
    id: "shortcuts",
    label: "Show keyboard shortcuts",
    hint: "?",
    run: () => setShortcutsOpen(true),
  });

  return (
    <div className="flex h-dvh flex-col overflow-hidden bg-surface text-on-surface">
      <ViewportNotice />
      <ShellHeader
        theme={theme}
        onToggleTheme={toggleTheme}
        workbench={workbench}
        onOpenPalette={() => setPaletteOpen(true)}
        onOpenShortcuts={() => setShortcutsOpen(true)}
        deepDiveOpen={deepDiveOpen}
        deepDiveAvailable={deepDiveAvailable}
        onToggleDeepDive={toggleDeepDive}
        onOpenSubmission={openSubmission}
        canSubmit={ready}
        hasScorecard={evaluation.scorecard !== null}
        scorecardLoading={evaluation.scorecardLoading}
        onViewScorecard={viewScorecard}
      />
      <main className="flex min-h-0 flex-1 overflow-hidden">
        {deepDiveOpen && ready ? (
          <DeepDivePanel
            deepDive={deepDive}
            canStart={deepDiveAvailable}
            gateMessage="Complete the architecture gate — at least two connected components — to start Deep Dives."
            referenceLabel={referenceLabel}
            onCollapse={() => setDeepDiveOpen(false)}
          />
        ) : drawerOpen ? (
          <SpecDrawer workbench={workbench} onCollapse={() => setDrawerOpen(false)} />
        ) : null}
        <CanvasPane
          drawerOpen={drawerOpen}
          onOpenDrawer={() => setDrawerOpen(true)}
          workbench={workbench}
          selection={canvasSelection}
          highlight={canvasHighlight}
          onSelectionChange={setCanvasSelection}
        />
      </main>
      <GateStrip
        workbench={workbench}
        onOpenShortcuts={() => setShortcutsOpen(true)}
      />
      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        commands={commands}
      />
      <ShortcutsDialog open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} />
      {evaluation.view !== "review" && evaluation.reviewError !== null ? (
        <div
          role="alert"
          className="fixed bottom-4 right-4 z-50 flex max-w-sm items-center gap-3 rounded-lg border border-error bg-error-container px-3 py-2 text-on-error-container shadow-lg"
        >
          <Text variant="body-sm" className="text-on-error-container">
            {evaluation.reviewError}
          </Text>
          <Button variant="secondary" size="sm" onClick={openSubmission}>
            Retry
          </Button>
        </div>
      ) : null}
      {evaluation.view === "review" && evaluation.review !== null ? (
        <SubmissionReviewDialog
          review={evaluation.review}
          submitting={evaluation.submitting}
          error={evaluation.submitError}
          onBack={evaluation.closeReview}
          onConfirm={confirmSubmission}
          onRetry={retryConfirm}
        />
      ) : null}
    </div>
  );
}
