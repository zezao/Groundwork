import "@testing-library/jest-dom/vitest";

/*
 * Node 26 exposes an experimental `localStorage` global that is unavailable in
 * this test environment and shadows jsdom's implementation. Provide a small
 * in-memory Storage so tests exercise the real persistence code paths; tests
 * that need an unavailable store override the property themselves.
 */
function hasWorkingLocalStorage(): boolean {
  try {
    return window.localStorage !== undefined && window.localStorage !== null;
  } catch {
    return false;
  }
}

if (!hasWorkingLocalStorage()) {
  const entries = new Map<string, string>();
  const storage: Storage = {
    get length(): number {
      return entries.size;
    },
    clear(): void {
      entries.clear();
    },
    getItem(key: string): string | null {
      return entries.has(key) ? (entries.get(key) as string) : null;
    },
    key(index: number): string | null {
      return [...entries.keys()][index] ?? null;
    },
    removeItem(key: string): void {
      entries.delete(key);
    },
    setItem(key: string, value: string): void {
      entries.set(key, String(value));
    },
  };

  Object.defineProperty(window, "localStorage", {
    configurable: true,
    value: storage,
  });
}
