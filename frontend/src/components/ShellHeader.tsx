import type { Workbench } from "../lib/useWorkbench";
import type { Theme } from "../lib/theme";
import { Button } from "./Button";
import { ThemeToggle } from "./ThemeToggle";
import { Wordmark } from "./Wordmark";

export interface ShellHeaderProps {
  theme: Theme;
  onToggleTheme: () => void;
  workbench: Workbench;
  onOpenPalette: () => void;
  onOpenShortcuts: () => void;
  deepDiveOpen: boolean;
  deepDiveAvailable: boolean;
  onToggleDeepDive: () => void;
  onOpenSubmission: () => void;
  canSubmit: boolean;
  hasScorecard: boolean;
  scorecardLoading: boolean;
  onViewScorecard: () => void;
}

const PHASE_NAMES: Record<number, string> = {
  1: "Phase 1 · Scoping",
  2: "Phase 2 · Entities & API",
  3: "Phase 3 · Architecture",
  4: "Phase 4 · Evaluation",
};

/**
 * The 44px top command bar. The command palette opens the Phase 1–2 add
 * actions; the timer and submission action remain placeholders until later
 * milestones.
 */
export function ShellHeader({
  theme,
  onToggleTheme,
  workbench,
  onOpenPalette,
  onOpenShortcuts,
  deepDiveOpen,
  deepDiveAvailable,
  onToggleDeepDive,
  onOpenSubmission,
  canSubmit,
  hasScorecard,
  scorecardLoading,
  onViewScorecard,
}: ShellHeaderProps) {
  const problemTitle = workbench.problem?.title ?? "No problem";
  // Pin the pill to the furthest phase reached, not the drawer tab currently
  // open, so revisiting Scope or Schema does not rewind it to an earlier phase.
  const phase = workbench.session?.unlocked_phase ?? 1;
  const phaseName = PHASE_NAMES[phase] ?? PHASE_NAMES[1];

  return (
    <header className="sticky top-0 z-40 flex h-11 shrink-0 items-center justify-between gap-3 border-b border-outline-variant bg-surface-container-lowest px-4">
      <div className="flex min-w-0 items-center gap-3">
        <Wordmark problemTitle={problemTitle} />
        <span className="hidden shrink-0 items-center rounded-full border border-primary-container bg-primary-container px-2 py-0.5 font-label text-label-md text-on-primary-container xl:inline-flex">
          {phaseName}
        </span>
      </div>

      <button
        type="button"
        onClick={onOpenPalette}
        className="hidden items-center gap-3 rounded-full border border-outline-variant bg-surface-container-low px-3 py-1 text-on-surface-variant motion-state hover:border-primary hover:text-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary lg:flex"
      >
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
            d="m7 9 3 3-3 3M12.5 15H17"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        <span className="font-body text-body-sm">
          Add role, component, or connection…
        </span>
        <span className="rounded-sm border border-outline-variant bg-surface-container-lowest px-1 font-mono text-mono-sm">
          ⌘K
        </span>
      </button>

      <div className="flex shrink-0 items-center gap-2">
        <Button
          variant="ghost"
          size="sm"
          iconOnly
          aria-label="Keyboard shortcuts"
          title="Keyboard shortcuts (?)"
          onClick={onOpenShortcuts}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect
              x="2.5"
              y="6"
              width="19"
              height="12"
              rx="2"
              stroke="currentColor"
              strokeWidth="1.8"
            />
            <path
              d="M6.5 10h.01M10 10h.01M13.5 10h.01M17 10h.01M8 14h8"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
            />
          </svg>
        </Button>
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
        <Button
          variant={deepDiveOpen ? "primary" : "secondary"}
          size="sm"
          aria-pressed={deepDiveOpen}
          onClick={onToggleDeepDive}
          disabled={!deepDiveAvailable}
          title={
            deepDiveAvailable
              ? "Open or close the adaptive Deep Dive panel"
              : "Pass the architecture gate to start Deep Dives"
          }
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M12 3a6 6 0 0 0-3.6 10.8c.5.4.8 1 .8 1.7V17h5.6v-1.5c0-.7.3-1.3.8-1.7A6 6 0 0 0 12 3Z"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinejoin="round"
            />
            <path
              d="M9.5 20h5"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinecap="round"
            />
          </svg>
          <span className="font-mono text-mono-sm">Deep Dives</span>
        </Button>
        <div
          className="hidden items-center gap-1.5 rounded-full border border-outline-variant bg-surface-container-low px-3 py-1 tabular-nums sm:inline-flex"
          aria-label="Session timer placeholder"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <circle cx="12" cy="13" r="8" stroke="currentColor" strokeWidth="1.8" />
            <path
              d="M12 9v4l2.5 1.5M9 2.5h6"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
            />
          </svg>
          <span className="font-mono text-mono-sm text-on-surface">90:00</span>
        </div>
        <Button
          variant="ghost"
          size="sm"
          disabled={!hasScorecard || scorecardLoading}
          onClick={onViewScorecard}
          title={
            hasScorecard
              ? "View the latest scorecard"
              : "Submit a revision to create a scorecard"
          }
        >
          {scorecardLoading ? "Loading…" : "Scorecard"}
        </Button>
        <Button
          disabled={!canSubmit}
          onClick={onOpenSubmission}
          title={
            canSubmit
              ? "Review the submission and confirm evaluation"
              : "Available once a session is active"
          }
        >
          Review &amp; finish
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M5 12h14M14 7l5 5-5 5"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </Button>
      </div>
    </header>
  );
}
