import { cn } from "../../lib/cn";

function Pattern({
  label,
  dash,
  cap,
  tone,
}: {
  label: string;
  dash?: string;
  cap?: "round";
  tone: string;
}) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 font-mono text-mono-sm", tone)}>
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
        "rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-1.5 shadow-sm",
        className,
      )}
    >
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
          Edges
        </span>
        <Pattern label="Sync" tone="text-on-surface" />
        <Pattern label="Async" dash="6 4" tone="text-primary" />
        <Pattern label="Stream" dash="1.5 3.5" cap="round" tone="text-info" />
      </div>
      <p className="font-body text-body-sm text-on-surface-variant">
        Arrows point from the caller or publisher to the receiver.
      </p>
    </section>
  );
}
