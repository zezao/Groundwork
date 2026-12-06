/**
 * Non-blocking notice shown below the supported 1280px width. Groundwork is
 * desktop-only; it recommends a wider window and offers no narrow layout.
 */
export function ViewportNotice() {
  return (
    <div
      role="note"
      className="viewport-notice items-center justify-center gap-2 border-b border-warning-container bg-warning-container px-4 py-1.5 text-on-warning-container"
    >
      <svg
        width="14"
        height="14"
        viewBox="0 0 24 24"
        fill="none"
        aria-hidden="true"
        className="shrink-0"
      >
        <path
          d="M12 3 2.5 20h19L12 3Z"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
        <path
          d="M12 9.5v4.5"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <circle cx="12" cy="17" r="1" fill="currentColor" />
      </svg>
      <p className="font-body text-body-sm">
        Groundwork is designed for 1280 × 720 or wider. Expand your window to use
        the full workbench.
      </p>
    </div>
  );
}
