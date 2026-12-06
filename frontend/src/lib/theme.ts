export type Theme = "light" | "dark";

export const THEME_STORAGE_KEY = "groundwork-theme";

export function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark";
}

/**
 * Reads the persisted per-browser preference. Storage can be unavailable
 * (privacy modes, disabled storage, quota errors), so every access is guarded.
 */
export function getStoredTheme(): Theme | null {
  try {
    const value = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isTheme(value) ? value : null;
  } catch {
    return null;
  }
}

/** Persists the preference, returning false when storage is unavailable. */
export function setStoredTheme(theme: Theme): boolean {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    return true;
  } catch {
    return false;
  }
}

/** The operating system colour-scheme preference, defaulting to light. */
export function getSystemTheme(): Theme {
  try {
    if (
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-color-scheme: dark)").matches
    ) {
      return "dark";
    }
  } catch {
    return "light";
  }
  return "light";
}

/** A stored user choice takes precedence over the OS setting. */
export function resolveTheme(stored: Theme | null, system: Theme): Theme {
  return stored ?? system;
}

/**
 * The theme the app should start with. The inline pre-paint script in
 * `index.html` already resolves and records the theme on the document, so we
 * reuse it when present to keep the first React render in sync.
 */
export function getInitialTheme(): Theme {
  const fromDocument = document.documentElement.dataset.theme;
  if (isTheme(fromDocument)) {
    return fromDocument;
  }
  return resolveTheme(getStoredTheme(), getSystemTheme());
}

export function applyTheme(theme: Theme): void {
  const root = document.documentElement;
  root.classList.toggle("dark", theme === "dark");
  root.dataset.theme = theme;
  root.style.colorScheme = theme;
}

export function nextTheme(theme: Theme): Theme {
  return theme === "dark" ? "light" : "dark";
}
