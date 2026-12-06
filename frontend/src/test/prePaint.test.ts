import { describe, expect, it } from "vitest";

import indexHtml from "../../index.html?raw";

function prePaintScript(): string {
  const start = indexHtml.indexOf("<script>");
  const end = indexHtml.indexOf("</script>", start);
  if (start === -1 || end === -1) {
    throw new Error("pre-paint script not found");
  }
  return indexHtml.slice(start, end);
}

describe("pre-paint theme application", () => {
  it("runs before the application module so no wrong theme flashes", () => {
    const script = indexHtml.indexOf("<script>");
    const module = indexHtml.indexOf('type="module"');
    expect(script).toBeGreaterThan(-1);
    expect(module).toBeGreaterThan(-1);
    expect(script).toBeLessThan(module);
  });

  it("resolves storage, then OS preference, inside guarded try/catch", () => {
    const script = prePaintScript();
    expect(script).toContain("localStorage");
    expect(script).toContain("prefers-color-scheme: dark");
    expect(script).toContain("try");
    expect(script).toContain("catch");
    expect(script).toContain("classList.toggle");
    expect(script).toContain("colorScheme");
  });

  it("declares the supported colour schemes", () => {
    expect(indexHtml).toContain('name="color-scheme"');
  });
});
