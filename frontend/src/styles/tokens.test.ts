import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

const tokensCss = readFileSync(
  join(process.cwd(), "src/styles/tokens.css"),
  "utf8",
);

type Palette = Record<string, string>;

function parseBlock(css: string, selector: string): Palette {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = css.match(new RegExp(`${escaped}\\s*\\{([^}]*)\\}`));
  if (match?.[1] === undefined) {
    throw new Error(`Token block ${selector} not found`);
  }
  const palette: Palette = {};
  const declaration = /--gw-([a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{3,8})/g;
  let entry = declaration.exec(match[1]);
  while (entry !== null) {
    const [, name, value] = entry;
    if (name !== undefined && value !== undefined) {
      palette[name] = value;
    }
    entry = declaration.exec(match[1]);
  }
  return palette;
}

function channel(value: number): number {
  return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string): number {
  const clean = hex.replace("#", "");
  const full =
    clean.length === 3
      ? clean
          .split("")
          .map((part) => part + part)
          .join("")
      : clean.slice(0, 6);
  const [r, g, b] = [0, 2, 4].map((offset) =>
    channel(parseInt(full.slice(offset, offset + 2), 16) / 255),
  ) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(foreground: string, background: string): number {
  const a = luminance(foreground);
  const b = luminance(background);
  const lighter = Math.max(a, b);
  const darker = Math.min(a, b);
  return (lighter + 0.05) / (darker + 0.05);
}

const light = parseBlock(tokensCss, ":root");
const dark: Palette = { ...light, ...parseBlock(tokensCss, ".dark") };

const surfaces = [
  "surface",
  "surface-container-lowest",
  "surface-container-low",
  "surface-container",
  "surface-container-high",
  "surface-container-highest",
  "background",
];

/** Bare accent text is only safe on these surfaces (design-system §Contrast). */
const bareAccentSurfaces = [
  "surface",
  "surface-container-lowest",
  "surface-container-low",
];

function pairedChecks(palette: Palette, theme: string): string[] {
  const failures: string[] = [];
  const assert = (
    foreground: string,
    background: string,
    minimum: number,
    kind: string,
  ) => {
    const fg = palette[foreground];
    const bg = palette[background];
    if (fg === undefined || bg === undefined) {
      failures.push(`${theme}: missing token for ${foreground} on ${background}`);
      return;
    }
    const ratio = contrast(fg, bg);
    if (ratio < minimum) {
      failures.push(
        `${theme}: ${kind} ${foreground} on ${background} = ${ratio.toFixed(2)} < ${minimum}`,
      );
    }
  };

  for (const background of surfaces) {
    for (const foreground of [
      "on-surface",
      "on-surface-variant",
      "primary",
      "secondary",
      "tertiary",
      "error",
    ]) {
      assert(foreground, background, 4.5, "text");
    }
  }

  for (const background of bareAccentSurfaces) {
    for (const foreground of ["success", "warning", "info"]) {
      assert(foreground, background, 4.5, "text");
    }
  }

  for (const [foreground, background] of [
    ["on-primary", "primary"],
    ["on-primary-container", "primary-container"],
    ["on-secondary", "secondary"],
    ["on-secondary-container", "secondary-container"],
    ["on-tertiary", "tertiary"],
    ["on-tertiary-container", "tertiary-container"],
    ["on-error", "error"],
    ["on-error-container", "error-container"],
    ["on-success", "success"],
    ["on-success-container", "success-container"],
    ["on-warning", "warning"],
    ["on-warning-container", "warning-container"],
    ["on-info", "info"],
    ["on-info-container", "info-container"],
    ["inverse-on-surface", "inverse-surface"],
    ["on-background", "background"],
  ]) {
    assert(foreground, background, 4.5, "paired text");
  }

  for (const background of ["surface", "surface-container-lowest"]) {
    assert("outline", background, 3, "ui");
    assert("primary", background, 3, "ui focus");
  }

  return failures;
}

describe("semantic colour tokens", () => {
  it("define the full palette in both themes", () => {
    expect(Object.keys(light).length).toBeGreaterThan(30);
    expect(Object.keys(dark).length).toBe(Object.keys(light).length);
  });

  it("meet WCAG 2.2 AA contrast in the light theme", () => {
    expect(pairedChecks(light, "light")).toEqual([]);
  });

  it("meet WCAG 2.2 AA contrast in the dark theme", () => {
    expect(pairedChecks(dark, "dark")).toEqual([]);
  });
});
