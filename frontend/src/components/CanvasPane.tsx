import type { CanvasHighlight } from "../lib/graph";
import type { Workbench } from "../lib/useWorkbench";
import { Button } from "./Button";
import type { CanvasSelectionState } from "./canvas/adapter";
import { ArchitectureEditor } from "./canvas/ArchitectureEditor";
import { GroundworkMark } from "./Wordmark";

export interface CanvasPaneProps {
  drawerOpen: boolean;
  onOpenDrawer: () => void;
  workbench: Workbench;
  selection: CanvasSelectionState;
  highlight: CanvasHighlight;
  onSelectionChange: (selection: CanvasSelectionState) => void;
}

export function CanvasPane({
  drawerOpen,
  onOpenDrawer,
  workbench,
  selection,
  highlight,
  onSelectionChange,
}: CanvasPaneProps) {
  const nodes = workbench.graph.document.nodes;
  const edges = workbench.graph.document.edges;
  const hasSession = workbench.status === "ready" && workbench.session !== null;

  const header = (
    <div className="flex shrink-0 items-center justify-between gap-3 px-4 py-3">
      <div className="flex items-center gap-2">
        {drawerOpen ? null : (
          <Button variant="ghost" size="sm" onClick={onOpenDrawer}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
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
                d="M9 4v16M12.5 9l3 3-3 3"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            Spec
          </Button>
        )}
        <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
          Architecture
        </span>
        <span className="inline-flex items-center rounded-full border border-outline-variant bg-surface-container-lowest px-3 py-1 font-mono text-mono-sm text-on-surface-variant">
          {nodes.length} {nodes.length === 1 ? "node" : "nodes"} ·{" "}
          {edges.length} {edges.length === 1 ? "edge" : "edges"}
        </span>
      </div>
    </div>
  );

  return (
    <section
      aria-label="Architecture canvas"
      className="relative flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden bg-surface-container-low"
    >
      {hasSession ? (
        <ArchitectureEditor
          workbench={workbench}
          selection={selection}
          highlight={highlight}
          onSelectionChange={onSelectionChange}
          header={header}
        />
      ) : (
        <>
          {header}
          <div className="drafting-grid flex flex-1 items-center justify-center p-8">
            <div className="max-w-sm rounded-lg border border-dashed border-outline bg-surface-container-lowest p-6 text-center">
              <GroundworkMark size={40} className="mx-auto" title="Groundwork" />
              <h2 className="mt-3 font-headline text-headline-sm text-on-surface">
                Your architecture canvas
              </h2>
              <p className="mt-1 font-body text-body-sm text-on-surface-variant">
                Start a session to work through the phases. The drafting surface
                fills as you design.
              </p>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
