import { cn } from "../../lib/cn";

function Pattern({
  label,
  dash,
  cap,
}: {
  label: string;
  dash?: string;
  cap?: "round";
}) {
  return (
    <span className="inline-flex items-center gap-1.5 font-mono text-mono-sm text-on-surface-variant">
      <svg width="24" height="10" viewBox="0 0 24 10" aria-hidden="true">
        <line
          x1="0"
          y1="5"
          x2="18"
          y2="5"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeDasharray={dash}
          strokeLinecap={cap}
        />
        <polygon points="18,2 24,5 18,8" fill="currentColor" />
      </svg>
      {label}
    </span>
  );
}

export function EdgeLegend({ className }: { className?: string }) {
  return (
    <section
      aria-label="Edge legend"
      className={cn(
        "max-w-md rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 shadow-sm",
        className,
      )}
    >
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
          Edges
        </span>
        <Pattern label="Sync" />
        <Pattern label="Async" dash="6 4" />
        <Pattern label="Stream" dash="1.5 3.5" cap="round" />
      </div>
      <p className="mt-1 font-body text-body-sm text-on-surface-variant">
        Arrows point from the caller or publisher to the receiver.
      </p>
    </section>
  );
}
