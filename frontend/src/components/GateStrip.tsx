/**
 * 32px Deterministic Gate Strip. The shell shows neutral, not-started states so
 * distinct statuses are never collapsed into one check mark.
 */
export function GateStrip() {
  return (
    <footer className="flex h-8 shrink-0 items-center justify-between gap-3 border-t border-outline-variant bg-surface-container-lowest px-4 font-mono text-mono-sm text-on-surface-variant">
      <div className="flex items-center gap-2">
        <span
          role="status"
          aria-label="No session started"
          className="inline-block h-2 w-2 rounded-full bg-outline"
        />
        <span>No session</span>
      </div>

      <div className="hidden items-center gap-2 md:flex">
        <span>Requirements</span>
        <span aria-hidden="true" className="text-outline-variant">
          ·
        </span>
        <span>Schema &amp; API</span>
        <span aria-hidden="true" className="text-outline-variant">
          ·
        </span>
        <span>Architecture</span>
      </div>

      <span className="hidden rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 font-label text-label-sm lg:inline">
        Click any node or edge to inspect
      </span>
    </footer>
  );
}
