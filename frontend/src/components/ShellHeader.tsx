import type { Theme } from "../lib/theme";
import { Button } from "./Button";
import { ThemeToggle } from "./ThemeToggle";
import { Wordmark } from "./Wordmark";

export interface ShellHeaderProps {
  theme: Theme;
  onToggleTheme: () => void;
}

/**
 * The 44px top command bar. The command palette, timer, and submission action
 * are visual placeholders until their features land in later milestones.
 */
export function ShellHeader({ theme, onToggleTheme }: ShellHeaderProps) {
  return (
    <header className="sticky top-0 z-40 flex h-11 shrink-0 items-center justify-between gap-3 border-b border-outline-variant bg-surface-container-lowest px-4">
      <div className="flex min-w-0 items-center gap-3">
        <Wordmark problemTitle="Untitled problem" />
        <span className="hidden shrink-0 rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 font-mono text-mono-sm text-on-surface-variant xl:inline">
          Phase 1 · Scoping
        </span>
      </div>

      <div
        aria-hidden="true"
        className="hidden items-center gap-3 rounded-full border border-outline-variant bg-surface-container-low px-3 py-1 text-on-surface-variant lg:flex"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none">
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
        <span className="font-body text-body-sm">Add role, component, or connection…</span>
        <span className="rounded-sm border border-outline-variant bg-surface-container-lowest px-1 font-mono text-mono-sm">
          ⌘K
        </span>
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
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
          <span className="font-mono text-mono-md text-on-surface">90:00</span>
        </div>
        <Button disabled title="Available once a session is active">
          Review &amp; finish
        </Button>
      </div>
    </header>
  );
}
