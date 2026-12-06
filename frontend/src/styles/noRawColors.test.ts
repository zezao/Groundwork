import { describe, expect, it } from "vitest";

/*
 * Guards the hard rule that components consume semantic tokens only: no hex
 * values and no Tailwind palette classes outside the token file. Stitch HTML is
 * reference only and is not part of the frontend source.
 */
const sourceFiles = import.meta.glob(
  [
    "/src/**/*.{ts,tsx,css}",
    "!/src/**/*.test.{ts,tsx}",
    "!/src/styles/tokens.css",
    "!/src/test/**",
  ],
  { query: "?raw", import: "default", eager: true },
) as Record<string, string>;

const HEX = /#[0-9a-fA-F]{3,8}\b/g;
const PALETTE_CLASS =
  /\b(?:bg|text|border|ring|outline|decoration|divide|fill|stroke|from|via|to|shadow|placeholder|accent|caret)-(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|black|white)(?:-\d{2,3})?(?:\/\d+)?\b/g;

describe("raw colour guard", () => {
  it("scans the frontend source", () => {
    expect(Object.keys(sourceFiles).length).toBeGreaterThan(5);
  });

  it("has no hex values outside the token file", () => {
    const offenders = Object.entries(sourceFiles).flatMap(([file, source]) => {
      const matches = source.match(HEX);
      return matches === null ? [] : [`${file}: ${matches.join(", ")}`];
    });
    expect(offenders).toEqual([]);
  });

  it("has no raw Tailwind palette classes", () => {
    const offenders = Object.entries(sourceFiles).flatMap(([file, source]) => {
      const matches = source.match(PALETTE_CLASS);
      return matches === null ? [] : [`${file}: ${matches.join(", ")}`];
    });
    expect(offenders).toEqual([]);
  });
});
