import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  applyTheme,
  getInitialTheme,
  getStoredTheme,
  getSystemTheme,
  isTheme,
  nextTheme,
  resolveTheme,
  setStoredTheme,
  THEME_STORAGE_KEY,
} from "./theme";

const realStorage = Object.getOwnPropertyDescriptor(window, "localStorage");

function breakStorage(): void {
  Object.defineProperty(window, "localStorage", {
    configurable: true,
    get() {
      throw new Error("storage disabled");
    },
  });
}

beforeEach(() => {
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  document.documentElement.classList.remove("dark");
  document.documentElement.style.colorScheme = "";
});

afterEach(() => {
  vi.unstubAllGlobals();
  if (realStorage !== undefined) {
    Object.defineProperty(window, "localStorage", realStorage);
  }
});

describe("theme preference", () => {
  it("recognises only the two supported themes", () => {
    expect(isTheme("light")).toBe(true);
    expect(isTheme("dark")).toBe(true);
    expect(isTheme("system")).toBe(false);
    expect(isTheme(null)).toBe(false);
  });

  it("persists and reads a choice", () => {
    expect(getStoredTheme()).toBeNull();
    expect(setStoredTheme("dark")).toBe(true);
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(getStoredTheme()).toBe("dark");
  });

  it("tolerates storage being unavailable", () => {
    breakStorage();

    expect(getStoredTheme()).toBeNull();
    expect(setStoredTheme("dark")).toBe(false);
  });

  it("follows the OS colour scheme and defaults to light", () => {
    expect(getSystemTheme()).toBe("light");

    vi.stubGlobal("matchMedia", vi.fn().mockReturnValue({ matches: true }));
    expect(getSystemTheme()).toBe("dark");

    vi.stubGlobal(
      "matchMedia",
      vi.fn(() => {
        throw new Error("matchMedia unavailable");
      }),
    );
    expect(getSystemTheme()).toBe("light");
  });

  it("prefers a stored choice over the OS setting", () => {
    expect(resolveTheme("light", "dark")).toBe("light");
    expect(resolveTheme(null, "dark")).toBe("dark");
    expect(resolveTheme(null, "light")).toBe("light");
  });

  it("uses the value the pre-paint script recorded on the document", () => {
    document.documentElement.dataset.theme = "dark";
    expect(getInitialTheme()).toBe("dark");
  });

  it("falls back to stored then OS when the document has no theme", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "dark");
    vi.stubGlobal("matchMedia", vi.fn().mockReturnValue({ matches: false }));
    expect(getInitialTheme()).toBe("dark");
  });

  it("applies the theme to the document root", () => {
    applyTheme("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.colorScheme).toBe("dark");

    applyTheme("light");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(document.documentElement.style.colorScheme).toBe("light");
  });

  it("toggles between the two themes", () => {
    expect(nextTheme("light")).toBe("dark");
    expect(nextTheme("dark")).toBe("light");
  });
});
