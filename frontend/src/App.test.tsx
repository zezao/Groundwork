import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import App from "./App";
import { THEME_STORAGE_KEY } from "./lib/theme";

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
  if (realStorage !== undefined) {
    Object.defineProperty(window, "localStorage", realStorage);
  }
});

describe("application shell", () => {
  it("renders the wordmark, spec drawer, canvas, and gate strip", () => {
    render(<App />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Groundwork" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("tablist", { name: "Spec drawer sections" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "Architecture canvas" }),
    ).toBeInTheDocument();
    expect(screen.getByText("No session")).toBeInTheDocument();
  });

  it("toggles the theme and persists the choice", () => {
    render(<App />);

    const toggle = screen.getByRole("button", { name: "Switch to dark theme" });
    fireEvent.click(toggle);

    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(
      screen.getByRole("button", { name: "Switch to light theme" }),
    ).toBeInTheDocument();
  });

  it("still switches theme when browser storage is unavailable", () => {
    breakStorage();

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Switch to dark theme" }));

    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("collapses and restores the spec drawer", () => {
    render(<App />);

    fireEvent.click(
      screen.getByRole("button", { name: "Collapse spec drawer" }),
    );
    expect(screen.queryByRole("complementary", { name: "Spec drawer" })).toBeNull();

    const canvas = screen.getByRole("region", { name: "Architecture canvas" });
    fireEvent.click(within(canvas).getByRole("button", { name: "Spec" }));

    expect(
      screen.getByRole("complementary", { name: "Spec drawer" }),
    ).toBeInTheDocument();
  });
});
