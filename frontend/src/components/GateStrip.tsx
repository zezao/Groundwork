import type { GateResult } from "../lib/api";
import type { Workbench } from "../lib/useWorkbench";
import { Button } from "./Button";

function CheckIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="m5 12.5 4.5 4.5L19 7"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function Dot({ tone }: { tone: "neutral" | "success" | "error" }) {
  const classes =
    tone === "success" ? "bg-success" : tone === "error" ? "bg-error" : "bg-outline";
  return <span aria-hidden="true" className={`inline-block h-2 w-2 rounded-full ${classes}`} />;
}

function SaveState({ workbench }: { workbench: Workbench }) {
  if (workbench.session === null) {
    return (
      <div className="flex items-center gap-2" role="status" aria-label="No session">
        <Dot tone="neutral" />
        <span>No session</span>
      </div>
    );
  }

  if (workbench.saveStatus === "error") {
    return (
      <div className="flex items-center gap-2" role="status" aria-label="Save failed">
        <Dot tone="error" />
        <span className="text-error">Save failed</span>
        <Button variant="ghost" size="sm" onClick={workbench.retrySave}>
          Retry
        </Button>
        {workbench.saveError ? (
          <span className="hidden max-w-[22rem] truncate text-on-surface-variant xl:inline">
            {workbench.saveError}
          </span>
        ) : null}
      </div>
    );
  }

  if (workbench.saveStatus === "saving") {
    return (
      <div className="flex items-center gap-2" role="status" aria-label="Saving">
        <Dot tone="neutral" />
        <span>Saving…</span>
      </div>
    );
  }

  if (workbench.saveStatus === "unsaved") {
    return (
      <div className="flex items-center gap-2" role="status" aria-label="Unsaved changes">
        <Dot tone="neutral" />
        <span>Unsaved changes</span>
      </div>
    );
  }

  if (workbench.saveStatus === "saved") {
    return (
      <div className="flex items-center gap-2" role="status" aria-label="Saved">
        <Dot tone="success" />
        <span className="text-success">Saved</span>
        <span className="hidden text-on-surface-variant lg:inline">
          rev {workbench.session.revision}
        </span>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-2" role="status" aria-label="Not saved yet">
      <Dot tone="neutral" />
      <span>Not saved yet</span>
    </div>
  );
}

function GateSegment({
  label,
  result,
  available,
}: {
  label: string;
  result: GateResult | undefined;
  available: boolean;
}) {
  if (!available || result === undefined) {
    return (
      <span role="group" className="flex items-center gap-1.5 text-on-surface-variant" aria-label={`${label} gate: no session`}>
        <Dot tone="neutral" />
        {label}
      </span>
    );
  }

  const description = result.passed
    ? `${label} gate: passed`
    : `${label} gate: incomplete`;
  const title = result.issues.map((issue) => issue.message).join(" ");

  return (
    <span
      role="group"
      className={result.passed ? "flex items-center gap-1.5 text-success" : "flex items-center gap-1.5 text-on-surface-variant"}
      aria-label={description}
      title={title.length > 0 ? title : undefined}
    >
      {result.passed ? <CheckIcon /> : <Dot tone="neutral" />}
      <span>{label}</span>
    </span>
  );
}

export interface GateStripProps {
  workbench: Workbench;
  onOpenShortcuts: () => void;
}

/**
 * 32px Deterministic Gate Strip. Save state and each phase gate are separate
 * segments so distinct states are never collapsed into one check mark (§6.6).
 */
export function GateStrip({ workbench, onOpenShortcuts }: GateStripProps) {
  const { session } = workbench;
  const readyForSubmission =
    session !== null &&
    session.gates.phase_1.passed &&
    session.gates.phase_2.passed &&
    session.gates.phase_3.passed;
  return (
    <footer className="flex h-8 shrink-0 items-center justify-between gap-3 border-t border-outline-variant bg-surface-container-lowest px-4 font-mono text-mono-sm text-on-surface-variant">
      <SaveState workbench={workbench} />

      <div className="hidden items-center gap-2 md:flex">
        <GateSegment label="Requirements" result={session?.gates.phase_1} available={session !== null} />
        <span aria-hidden="true" className="text-outline-variant">
          ·
        </span>
        <GateSegment label="Schema &amp; API" result={session?.gates.phase_2} available={session !== null} />
        <span aria-hidden="true" className="text-outline-variant">
          ·
        </span>
        <GateSegment label="Architecture" result={session?.gates.phase_3} available={session !== null} />
      </div>

      <div className="flex items-center gap-2">
        {readyForSubmission ? (
          <span className="hidden items-center gap-1.5 rounded-full border border-success bg-success-container px-2 py-0.5 font-mono text-mono-sm text-on-success-container md:inline-flex">
            <CheckIcon />
            Ready to submit
          </span>
        ) : null}
        <button
          type="button"
          onClick={onOpenShortcuts}
          className="hidden items-center rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 font-mono text-mono-sm motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary xl:inline-flex"
        >
          Press ? for shortcuts
        </button>
      </div>
    </footer>
  );
}
