import type { Workbench } from "../lib/useWorkbench";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { ScopePanel } from "./editor/ScopePanel";
import { SchemaPanel } from "./editor/SchemaPanel";
import { Tabs, type TabItem } from "./Tabs";
import { Text } from "./Text";

function DrawerState({ workbench }: { workbench: Workbench }) {
  if (workbench.status === "loading") {
    return (
      <div className="flex flex-col gap-2 p-4" role="status">
        <Text variant="body-sm" className="text-on-surface-variant">
          Loading the workbench…
        </Text>
      </div>
    );
  }

  if (workbench.status === "error") {
    return (
      <div className="flex flex-col gap-2 p-4" role="alert">
        <Text variant="title-sm" className="text-on-surface">
          Could not load the workbench
        </Text>
        <Text variant="body-sm" className="text-on-surface-variant">
          {workbench.loadError ?? "The catalog is unavailable."}
        </Text>
        <Button variant="secondary" size="sm" className="self-start" onClick={workbench.retryLoad}>
          Retry
        </Button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3 p-4">
      <Text as="h2" variant="headline-sm" className="text-on-surface">
        Start a session
      </Text>
      {workbench.loadError ? (
        <div role="alert" className="rounded-md border border-error-container bg-error-container px-2.5 py-2 text-on-error-container">
          <Text variant="body-sm">{workbench.loadError}</Text>
        </div>
      ) : null}
      {workbench.problems.length === 0 ? (
        <Text variant="body-sm" className="text-on-surface-variant">
          No problems are available. Start the backend and reload.
        </Text>
      ) : (
        <ul className="flex flex-col gap-3">
          {workbench.problems.map((problem) => (
            <li
              key={problem.id}
              className="flex flex-col gap-2 rounded-md border border-outline-variant bg-surface-container-lowest p-3"
            >
              <div className="flex items-center justify-between gap-2">
                <Text variant="title-sm" className="text-on-surface">
                  {problem.title}
                </Text>
                <Badge tone="neutral">{problem.difficulty}</Badge>
              </div>
              <Text variant="body-sm" className="text-on-surface-variant">
                {problem.public_prompt}
              </Text>
              <Button
                size="sm"
                className="self-start"
                disabled={workbench.starting}
                onClick={() => void workbench.startSession(problem.id)}
              >
                {workbench.starting ? "Starting…" : "Start session"}
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export interface SpecDrawerProps {
  workbench: Workbench;
  onCollapse: () => void;
}

/**
 * 420px collapsible Spec Drawer with the Phase 1 and Phase 2 editors. Forward
 * navigation to the Phase 2 tab is gated by the backend's Phase 1 gate.
 */
export function SpecDrawer({ workbench, onCollapse }: SpecDrawerProps) {
  const { session } = workbench;
  const ready = workbench.status === "ready" && session !== null;
  const phase2Unlocked = ready && (session?.unlocked_phase ?? 1) >= 2;
  const activeId = ready && (session?.current_phase ?? 1) >= 2 ? "schema" : "scope";

  const gateIssue =
    session?.gates.phase_1.issues[0]?.message ??
    "Complete the Phase 1 gate to unlock Schema & API.";

  const items: TabItem[] = [
    {
      id: "scope",
      label: "Scope",
      content: ready ? <ScopePanel workbench={workbench} /> : <DrawerState workbench={workbench} />,
    },
    {
      id: "schema",
      label: "Schema & API",
      disabled: !phase2Unlocked,
      disabledReason: phase2Unlocked ? undefined : gateIssue,
      content:
        ready && session ? (
          <SchemaPanel workbench={workbench} />
        ) : (
          <div className="p-4">
            <Text variant="body-sm" className="text-on-surface-variant">
              {gateIssue}
            </Text>
          </div>
        ),
    },
  ];

  return (
    <aside
      aria-label="Spec drawer"
      className="flex min-h-0 w-[420px] shrink-0 flex-col overflow-hidden border-r border-outline-variant bg-surface-container-lowest"
    >
      {workbench.phaseError ? (
        <div
          role="alert"
          className="border-b border-error-container bg-error-container px-4 py-2 text-on-error-container"
        >
          <Text variant="body-sm">{workbench.phaseError}</Text>
        </div>
      ) : null}
      <Tabs
        label="Spec drawer sections"
        items={items}
        value={activeId}
        onValueChange={(id) => {
          if (!ready) {
            return;
          }
          if (id === "schema" && phase2Unlocked) {
            void workbench.changePhase(2);
          } else if (id === "scope") {
            void workbench.changePhase(1);
          }
        }}
        trailing={
          <Button
            variant="ghost"
            size="sm"
            iconOnly
            aria-label="Collapse spec drawer"
            title="Collapse spec drawer"
            onClick={onCollapse}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <rect
                x="3"
                y="4"
                width="18"
                height="16"
                rx="2"
                stroke="currentColor"
                strokeWidth="1.8"
              />
              <path
                d="M9 4v16M15.5 9 12.5 12l3 3"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </Button>
        }
      />
    </aside>
  );
}
