import type { CSSProperties } from "react";

import { cn } from "../../lib/cn";

export interface HoverDetailSection {
  label: string;
  entries: string[];
}

/**
 * Read-only hover details for canvas elements. Shows the full text that the
 * Selection Inspector edits — node annotations and edge purpose/annotations —
 * on demand, without adding anything to the resting canvas (spec §6.7 keeps
 * canvas labels selective). Pointer-events stay off so the overlay never
 * steals hover from the element underneath; keyboard and screen-reader users
 * reach the same content by selecting the element and using the inspector.
 */
export function HoverDetailsPopover({
  sections,
  className,
  style,
}: {
  sections: HoverDetailSection[];
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div
      aria-hidden="true"
      style={style}
      className={cn(
        "pointer-events-none absolute z-[1001] flex flex-col gap-2 rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 shadow-md",
        className,
      )}
    >
      {sections.map((section) => (
        <div key={section.label} className="flex flex-col gap-1">
          <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
            {section.label}
          </span>
          {section.entries.map((entry, index) => (
            <p
              key={index}
              className="line-clamp-3 whitespace-pre-wrap break-words font-body text-body-sm text-on-surface"
            >
              {entry}
            </p>
          ))}
        </div>
      ))}
    </div>
  );
}
