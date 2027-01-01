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

if (typeof window.ResizeObserver === "undefined") {
  class ResizeObserverMock {
    observe(): void {}
    unobserve(): void {}
    disconnect(): void {}
  }
  Object.defineProperty(window, "ResizeObserver", {
    configurable: true,
    value: ResizeObserverMock,
  });
}

/*
 * React Flow's updateNodeInternals reads the viewport zoom through
 * DOMMatrixReadOnly, which jsdom does not implement. A minimal stand-in lets
 * handle re-measurement run in tests without throwing a late rAF error.
 */
if (typeof window.DOMMatrixReadOnly === "undefined") {
  class DOMMatrixReadOnlyMock {
    readonly m22: number;

    constructor(transform?: string) {
      const scale = /scale\(([-\d.]+)\)/.exec(transform ?? "");
      this.m22 = scale === null ? 1 : Number(scale[1]);
    }
  }
  Object.defineProperty(window, "DOMMatrixReadOnly", {
    configurable: true,
    value: DOMMatrixReadOnlyMock,
  });
}

/*
 * Component tests must not make real network calls. Tests that exercise the
 * catalog/session/clarification API replace `globalThis.fetch` with a stub
 * (see `src/test/fakeApi.ts`); everything else stays in the loading state.
 */
globalThis.fetch = (() =>
  new Promise<Response>(() => {
    /* never resolves: the default test surface makes no network progress */
  })) as typeof fetch;
