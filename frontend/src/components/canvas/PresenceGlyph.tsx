const GLYPH_PATHS = {
  note: "M5 4h14v16H5z M8.5 9h7 M8.5 13h7 M8.5 17h4",
  purpose: "M6 21V4m0 0h11l-2.5 4L17 12H6",
} as const;

/**
 * Small canvas glyphs that mark the presence of optional semantic content
 * (annotations, edge purpose) without rendering its text on the canvas.
 */
export function PresenceGlyph({
  kind,
  size = 11,
}: {
  kind: keyof typeof GLYPH_PATHS;
  size?: number;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <path
        d={GLYPH_PATHS[kind]}
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
