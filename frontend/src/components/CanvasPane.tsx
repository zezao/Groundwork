import { Button } from "./Button";
import { GroundworkMark } from "./Wordmark";

function EdgeLegend() {
  return (
    <div className="flex flex-wrap items-center gap-4 rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-1.5 shadow-sm">
      <span className="font-label text-label-sm text-on-surface-variant">EDGES</span>
      <span className="inline-flex items-center gap-1.5 font-mono text-mono-sm text-on-surface">
        <svg width="24" height="10" viewBox="0 0 24 10" aria-hidden="true">
          <line x1="0" y1="5" x2="18" y2="5" stroke="currentColor" strokeWidth="1.8" />
          <polygon points="18,2 24,5 18,8" fill="currentColor" />
        </svg>
        Sync
      </span>
      <span className="inline-flex items-center gap-1.5 font-mono text-mono-sm text-primary">
        <svg width="24" height="10" viewBox="0 0 24 10" aria-hidden="true">
          <line
            x1="0"
            y1="5"
            x2="18"
            y2="5"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeDasharray="4 3"
          />
          <polygon points="18,2 24,5 18,8" fill="currentColor" />
        </svg>
        Async
      </span>
      <span className="inline-flex items-center gap-1.5 font-mono text-mono-sm text-info">
        <svg width="24" height="10" viewBox="0 0 24 10" aria-hidden="true">
          <line
            x1="0"
            y1="5"
            x2="18"
            y2="5"
            stroke="currentColor"
            strokeWidth="2"
            strokeDasharray="1.5 3.5"
            strokeLinecap="round"
          />
          <polygon points="18,2 24,5 18,8" fill="currentColor" />
        </svg>
        Streaming
      </span>
    </div>
  );
}

export interface CanvasPaneProps {
  drawerOpen: boolean;
  onOpenDrawer: () => void;
  hasSession: boolean;
  nodeCount: number;
  edgeCount: number;
}

/**
 * The architecture canvas well. The interactive React Flow editor is the next
 * frontend milestone; this shell shows the drafting surface, live counts, and
 * the empty state without claiming an editor that is not there yet.
 */
export function CanvasPane({
  drawerOpen,
  onOpenDrawer,
  hasSession,
  nodeCount,
  edgeCount,
}: CanvasPaneProps) {
  return (
    <section
      aria-label="Architecture canvas"
      className="drafting-grid relative flex min-w-0 flex-1 flex-col bg-surface-container-low"
    >
      <div className="flex items-center justify-between gap-3 px-4 py-3">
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
        </div>
        <span className="rounded-full border border-outline-variant bg-surface-container-lowest px-3 py-1 font-mono text-mono-sm text-on-surface-variant">
          {nodeCount} {nodeCount === 1 ? "node" : "nodes"} · {edgeCount}{" "}
          {edgeCount === 1 ? "edge" : "edges"}
        </span>
      </div>

      <div className="flex flex-1 items-center justify-center p-8">
        <div className="max-w-sm rounded-lg border border-dashed border-outline bg-surface-container-lowest p-6 text-center">
          <GroundworkMark size={40} className="mx-auto" title="Groundwork" />
          <h2 className="mt-3 font-headline text-headline-sm text-on-surface">
            Your architecture canvas
          </h2>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            {hasSession
              ? "The interactive architecture editor arrives with the canvas milestone. Your saved graph will render here."
              : "Start a session to work through the phases. The drafting surface fills as you design."}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 px-4 pb-3">
        <EdgeLegend />
        <span className="font-body text-body-sm text-on-surface-variant">
          Arrows point from the caller or publisher to the receiver.
        </span>
      </div>
    </section>
  );
}
