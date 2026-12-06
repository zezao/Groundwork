import type { GateResult } from "../../lib/api";
import { cn } from "../../lib/cn";
import { gateMessage } from "../../lib/graph";

function CheckIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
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

export function CanvasGate({
  gate,
  className,
}: {
  gate: GateResult | undefined;
  className?: string;
}) {
  if (gate === undefined) {
    return null;
  }

  if (gate.passed) {
    return (
      <div
        role="status"
        aria-label="Architecture gate: satisfied"
        className={cn(
          "flex max-w-sm items-start gap-2 rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 shadow-sm",
          className,
        )}
      >
        <span className="mt-0.5 shrink-0 text-success">
          <CheckIcon />
        </span>
        <div>
          <p className="font-label text-label-sm text-on-surface">
            Architecture gate satisfied
          </p>
          <p className="font-body text-body-sm text-on-surface-variant">
            At least two components are connected, and the graph is
            structurally valid.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div
      role="status"
      aria-label="Architecture gate: incomplete"
      className={cn(
        "max-w-sm rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 shadow-sm",
        className,
      )}
    >
      <p className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
        Architecture gate
      </p>
      <ul className="mt-1 flex list-disc flex-col gap-0.5 pl-4 font-body text-body-sm text-on-surface-variant">
        {gate.issues.map((issue, index) => (
          <li key={`${issue.code}-${index}`}>
            {gateMessage(issue.code, issue.message)}
          </li>
        ))}
      </ul>
    </div>
  );
}
