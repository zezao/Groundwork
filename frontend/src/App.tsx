import { useEffect, useState } from "react";

import type { NodeRole } from "./contracts";

import { CanvasPane } from "./components/CanvasPane";
import type { CanvasSelection } from "./components/canvas/adapter";
import { GateStrip } from "./components/GateStrip";
import { ShellHeader } from "./components/ShellHeader";
import { SpecDrawer } from "./components/SpecDrawer";
import { CommandPalette, ShortcutsDialog, type Command } from "./components/ShortcutDialogs";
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
import { useWorkbench } from "./lib/useWorkbench";

export default function App() {
  const [theme, setTheme] = useState<Theme>(getInitialTheme);
  const [drawerOpen, setDrawerOpen] = useState(true);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [canvasSelection, setCanvasSelection] =
    useState<CanvasSelection | null>(null);
  const { highlight: canvasHighlight } = useCanvasHighlight();
  const workbench = useWorkbench();

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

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
    setCanvasSelection({ kind: "node", id: node.id });
  }

  const { artifacts, updateArtifacts, session } = workbench;
  const ready = workbench.status === "ready" && session !== null;
  const phase2Unlocked = ready && (session?.unlocked_phase ?? 1) >= 2;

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
  commands.push({
    id: "shortcuts",
    label: "Show keyboard shortcuts",
    hint: "?",
    run: () => setShortcutsOpen(true),
  });

  return (
    <div className="flex min-h-screen flex-col bg-surface text-on-surface">
      <ViewportNotice />
      <ShellHeader
        theme={theme}
        onToggleTheme={toggleTheme}
        workbench={workbench}
        onOpenPalette={() => setPaletteOpen(true)}
        onOpenShortcuts={() => setShortcutsOpen(true)}
      />
      <main className="flex min-h-0 flex-1">
        {drawerOpen ? (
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
    </div>
  );
}
