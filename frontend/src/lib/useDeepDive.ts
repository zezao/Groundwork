import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { SessionResponse } from "./api";
import {
  ApiError,
  fetchDeepDive,
  fetchDeepDiveProbe,
  finishDeepDive,
  newIdempotencyKey,
  skipDeepDiveProbe,
  startDeepDive,
  submitDeepDiveTurn,
  type DeepDiveState,
  type DeepDiveTurnView,
  type ProbeDetail,
  type ProbeView,
} from "./api";

export type DeepDiveLoadStatus = "idle" | "loading" | "ready" | "error";

export type DeepDiveOperation =
  | "load"
  | "generate"
  | "turn"
  | "skip"
  | "finish"
  | "revisit";

/**
 * A recoverable Deep Dive operation error. `retryable` is false for terminal
 * configuration/state errors (for example an unconfigured provider) where
 * repeating the same request cannot help without a user/config change.
 */
export interface DeepDiveError {
  operation: DeepDiveOperation;
  message: string;
  code: string | null;
  category: string | null;
  retryable: boolean;
}

interface PendingTurn {
  probeId: string;
  content: string;
  key: string;
  /**
   * True once the turn has been sent to the backend at least once. A
   * dispatched turn can no longer change content or key: the backend may
   * already have committed it, and retrying with the same key resumes the
   * interviewer turn without duplicating the candidate message
   * (docs/api-contracts.md). Only a turn that was never sent (for example a
   * flush failure before the request) can be replaced by an edited draft.
   */
  dispatched: boolean;
}

function messageOf(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong.";
}

/**
 * True when a message is a serialized object/array rather than prose. The panel
 * must never render raw error JSON to the candidate (§4 failure and recovery),
 * so a backend or proxy that leaks structured detail is replaced by prose.
 */
function looksLikeJson(value: string): boolean {
  const trimmed = value.trim();
  if (!trimmed.startsWith("{") && !trimmed.startsWith("[")) {
    return false;
  }
  try {
    JSON.parse(trimmed);
    return true;
  } catch {
    return false;
  }
}

function recoveryMessage(operation: DeepDiveOperation): string {
  switch (operation) {
    case "turn":
      return "The interviewer could not respond. Your answer is saved.";
    case "generate":
      return "The next probe could not be generated.";
    case "skip":
      return "The probe could not be skipped. Retry when you are ready.";
    case "finish":
      return "Deep Dives could not be finished. Retry when you are ready.";
    case "revisit":
      return "That conversation could not be loaded.";
    default:
      return "The Deep Dive request could not be completed.";
  }
}

function friendlyMessage(error: ApiError, operation: DeepDiveOperation): string {
  if (error.code === "deep_dive.validation_failed") {
    return operation === "turn"
      ? "Your response is saved. Retry, skip this probe, or finish Deep Dives."
      : "Retry, or finish Deep Dives if you have covered what you want to discuss.";
  }
  const message = error.message;
  if (message.trim().length === 0 || looksLikeJson(message)) {
    return recoveryMessage(operation);
  }
  return message;
}

function toError(error: unknown, operation: DeepDiveOperation): DeepDiveError {
  if (error instanceof ApiError) {
    const category =
      typeof error.detail.category === "string" ? error.detail.category : null;
    return {
      operation,
      message: friendlyMessage(error, operation),
      code: error.code,
      category,
      retryable: error.status === 0 || error.status >= 500,
    };
  }
  const message = messageOf(error);
  return {
    operation,
    message:
      message.trim().length === 0 || looksLikeJson(message)
        ? recoveryMessage(operation)
        : message,
    code: null,
    category: null,
    retryable: true,
  };
}

export interface DeepDive {
  status: DeepDiveLoadStatus;
  state: DeepDiveState | null;
  loadError: string | null;
  error: DeepDiveError | null;
  starting: boolean;
  submitting: boolean;
  skipping: boolean;
  finishing: boolean;
  revisiting: boolean;
  draft: string;
  activeProbe: ProbeView | null;
  viewedProbe: ProbeView | null;
  viewedTurns: DeepDiveTurnView[];
  revisitedProbeId: string | null;
  setDraft: (value: string) => void;
  refresh: () => Promise<void>;
  start: () => Promise<void>;
  submit: () => Promise<void>;
  retry: () => Promise<void>;
  skip: () => Promise<void>;
  finish: () => Promise<void>;
  revisit: (probeId: string) => Promise<void>;
  closeRevisit: () => void;
  clearError: () => void;
}

function activeProbeOf(state: DeepDiveState | null): ProbeView | null {
  if (state === null || state.active_probe_id === null) {
    return null;
  }
  return (
    state.probes.find((probe) => probe.probe_id === state.active_probe_id) ??
    null
  );
}

/**
 * Owns the Deep Dive panel's view state. The backend owns every transition; this
 * hook only issues domain operations, keeps a per-probe draft, and surfaces the
 * recoverable errors the panel renders. Candidate turns are retried with the
 * same idempotency key so a browser retry never duplicates a saved answer
 * (spec §5.6, §8.2).
 */
export function useDeepDive(
  session: SessionResponse | null,
  enabled: boolean,
  onRevision?: (revision: number) => void,
  /**
   * Flushes pending workbench drafts before an operation that asks the
   * interviewer to react to the session (generate, turn, finish). The
   * interviewer builds its next turn from saved artifacts, so a failed
   * flush blocks the request instead of letting the model react to work the
   * server cannot see (spec §5.2, §5.6).
   */
  flushSave?: () => Promise<boolean>,
): DeepDive {
  const [status, setStatus] = useState<DeepDiveLoadStatus>("idle");
  const [state, setState] = useState<DeepDiveState | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<DeepDiveError | null>(null);
  const [starting, setStarting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [skipping, setSkipping] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [revisiting, setRevisiting] = useState(false);
  const [draft, setDraftState] = useState("");
  const [revisited, setRevisited] = useState<ProbeDetail | null>(null);

  const sessionRef = useRef<SessionResponse | null>(session);
  const stateRef = useRef<DeepDiveState | null>(state);
  const errorRef = useRef<DeepDiveError | null>(error);
  const onRevisionRef = useRef<((revision: number) => void) | undefined>(
    onRevision,
  );
  const flushSaveRef = useRef<(() => Promise<boolean>) | undefined>(flushSave);
  const mountedRef = useRef(true);
  const draftsRef = useRef<Record<string, string>>({});
  const draftKeyRef = useRef<string | null>(null);
  const pendingTurnRef = useRef<PendingTurn | null>(null);
  const generateKeyRef = useRef<string | null>(null);
  const skipKeyRef = useRef<{ probeId: string; key: string } | null>(null);
  const finishKeyRef = useRef<string | null>(null);

  useEffect(() => {
    sessionRef.current = session;
  }, [session]);

  useEffect(() => {
    onRevisionRef.current = onRevision;
  }, [onRevision]);

  useEffect(() => {
    flushSaveRef.current = flushSave;
  }, [flushSave]);

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  useEffect(() => {
    errorRef.current = error;
  }, [error]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const applyState = useCallback((next: DeepDiveState) => {
    stateRef.current = next;
    setState(next);
    // A Deep Dive turn that commits the candidate response advances the session
    // revision before the interviewer call. Keep the workbench's expected
    // revision current so the next architecture edit is not pinned to a stale
    // token (§5.2, §5.6).
    onRevisionRef.current?.(next.revision);
    const activeId = next.active_probe_id;
    if (activeId !== draftKeyRef.current) {
      draftKeyRef.current = activeId;
      setDraftState(activeId ? draftsRef.current[activeId] ?? "" : "");
    }
    setRevisited((current) => {
      if (current === null) {
        return null;
      }
      return next.probes.some((probe) => probe.probe_id === current.probe.probe_id)
        ? current
        : null;
    });
  }, []);

  const load = useCallback(
    async (quiet = false): Promise<void> => {
      const current = sessionRef.current;
      if (current === null) {
        return;
      }
      if (!quiet) {
        setStatus("loading");
        setLoadError(null);
      }
      try {
        const next = await fetchDeepDive(current.id);
        if (!mountedRef.current) {
          return;
        }
        applyState(next);
        setStatus("ready");
      } catch (caught) {
        if (!mountedRef.current) {
          return;
        }
        if (!quiet) {
          setStatus("error");
          setLoadError(messageOf(caught));
        }
      }
    },
    [applyState],
  );

  useEffect(() => {
    if (!enabled || session === null) {
      setStatus("idle");
      return;
    }
    void load();
    // Only re-load when the panel opens or the session changes, not on every
    // state bump.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, session?.id, load]);

  const setDraft = useCallback((value: string) => {
    setDraftState(value);
    const key = draftKeyRef.current;
    if (key !== null) {
      draftsRef.current[key] = value;
    }
  }, []);

  /**
   * §5.2: interviewer requests must flush pending edits before continuing.
   * Returns true when there are no pending drafts or they saved; a failed
   * flush surfaces a retryable error pinned to `operation` so the panel's
   * Retry re-runs the same operation (and therefore the flush) first.
   */
  const flushPendingChanges = useCallback(
    async (operation: DeepDiveOperation): Promise<boolean> => {
      const flush = flushSaveRef.current;
      if (flush === undefined) {
        return true;
      }
      if (await flush()) {
        return true;
      }
      if (!mountedRef.current) {
        return false;
      }
      setError({
        operation,
        message:
          "The interviewer reacts to your saved artifacts. Retry once your save succeeds.",
        code: "session.save_required",
        category: null,
        retryable: true,
      });
      return false;
    },
    [],
  );

  const start = useCallback(async (): Promise<void> => {
    const current = sessionRef.current;
    if (current === null) {
      return;
    }
    if (generateKeyRef.current === null) {
      generateKeyRef.current = newIdempotencyKey();
    }
    setStarting(true);
    setError(null);
    setRevisited(null);
    try {
      if (!(await flushPendingChanges("generate"))) {
        return;
      }
      const next = await startDeepDive(current.id, generateKeyRef.current);
      generateKeyRef.current = null;
      if (!mountedRef.current) {
        return;
      }
      applyState(next);
      setStatus("ready");
    } catch (caught) {
      if (!mountedRef.current) {
        return;
      }
      setError(toError(caught, "generate"));
      // The request may have completed on the backend; reconcile quietly so a
      // generated probe is never hidden behind a transient client error.
      await load(true);
    } finally {
      if (mountedRef.current) {
        setStarting(false);
      }
    }
  }, [applyState, load, flushPendingChanges]);

  const submitPendingTurn = useCallback(async (): Promise<void> => {
    const current = sessionRef.current;
    const pending = pendingTurnRef.current;
    if (current === null || pending === null) {
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      if (!(await flushPendingChanges("turn"))) {
        return;
      }
      pending.dispatched = true;
      const next = await submitDeepDiveTurn(
        current.id,
        pending.probeId,
        pending.content,
        pending.key,
      );
      pendingTurnRef.current = null;
      if (!mountedRef.current) {
        return;
      }
      // Clear the composer only when it still holds the submitted answer. If
      // the candidate edited it while resuming a dispatched turn, keep the
      // newer draft so it is not lost without being sent.
      const currentDraft = draftsRef.current[pending.probeId] ?? "";
      if (currentDraft.trim() === pending.content) {
        draftsRef.current[pending.probeId] = "";
        if (draftKeyRef.current === pending.probeId) {
          setDraftState("");
        }
      }
      applyState(next);
      setStatus("ready");
    } catch (caught) {
      if (!mountedRef.current) {
        return;
      }
      setError(toError(caught, "turn"));
      // The candidate response is committed before the interviewer turn, so a
      // failed provider call still leaves a saved answer to show and retry.
      await load(true);
    } finally {
      if (mountedRef.current) {
        setSubmitting(false);
      }
    }
  }, [applyState, load, flushPendingChanges]);

  const submit = useCallback(async (): Promise<void> => {
    const active = activeProbeOf(stateRef.current);
    const content = draft.trim();
    if (active === null || content.length === 0) {
      return;
    }
    pendingTurnRef.current = {
      probeId: active.probe_id,
      content,
      key: newIdempotencyKey(),
      dispatched: false,
    };
    await submitPendingTurn();
  }, [draft, submitPendingTurn]);

  const skip = useCallback(async (): Promise<void> => {
    const current = sessionRef.current;
    const active = activeProbeOf(stateRef.current);
    if (current === null || active === null) {
      return;
    }
    if (skipKeyRef.current?.probeId !== active.probe_id) {
      skipKeyRef.current = { probeId: active.probe_id, key: newIdempotencyKey() };
    }
    setSkipping(true);
    setError(null);
    try {
      const next = await skipDeepDiveProbe(
        current.id,
        active.probe_id,
        skipKeyRef.current.key,
      );
      skipKeyRef.current = null;
      pendingTurnRef.current = null;
      draftsRef.current[active.probe_id] = "";
      if (draftKeyRef.current === active.probe_id) {
        setDraftState("");
      }
      if (!mountedRef.current) {
        return;
      }
      applyState(next);
      setStatus("ready");
    } catch (caught) {
      if (!mountedRef.current) {
        return;
      }
      setError(toError(caught, "skip"));
      await load(true);
    } finally {
      if (mountedRef.current) {
        setSkipping(false);
      }
    }
  }, [applyState, load]);

  const finish = useCallback(async (): Promise<void> => {
    const current = sessionRef.current;
    if (current === null) {
      return;
    }
    if (finishKeyRef.current === null) {
      finishKeyRef.current = newIdempotencyKey();
    }
    setFinishing(true);
    setError(null);
    try {
      if (!(await flushPendingChanges("finish"))) {
        return;
      }
      const next = await finishDeepDive(current.id, finishKeyRef.current);
      finishKeyRef.current = null;
      if (!mountedRef.current) {
        return;
      }
      setRevisited(null);
      applyState(next);
      setStatus("ready");
    } catch (caught) {
      if (!mountedRef.current) {
        return;
      }
      setError(toError(caught, "finish"));
      await load(true);
    } finally {
      if (mountedRef.current) {
        setFinishing(false);
      }
    }
  }, [applyState, load, flushPendingChanges]);

  const retry = useCallback(async (): Promise<void> => {
    const current = errorRef.current;
    if (current === null) {
      return;
    }
    if (current.operation === "generate" || current.operation === "load") {
      await start();
      return;
    }
    if (current.operation === "turn") {
      const pending = pendingTurnRef.current;
      const content = draft.trim();
      if (
        current.code === "session.save_required" &&
        pending !== null &&
        !pending.dispatched
      ) {
        if (content.length === 0) {
          // The candidate cleared the answer that was never sent: drop the
          // pending turn and dismiss the error instead of sending old text
          // the composer no longer shows.
          pendingTurnRef.current = null;
          setError(null);
          return;
        }
        if (content !== pending.content) {
          // The turn was never sent (the flush failed before the request),
          // so an edited draft is a new answer: submit it with a fresh
          // idempotency key instead of sending the old text. A dispatched
          // turn must keep its content and key so replaying the retry
          // cannot duplicate the candidate message.
          await submit();
          return;
        }
      }
      await submitPendingTurn();
      return;
    }
    if (current.operation === "skip") {
      await skip();
      return;
    }
    if (current.operation === "finish") {
      await finish();
      return;
    }
    await load();
  }, [start, submitPendingTurn, submit, draft, skip, finish, load]);

  const revisit = useCallback(
    async (probeId: string): Promise<void> => {
      const current = sessionRef.current;
      if (current === null) {
        return;
      }
      setRevisiting(true);
      setError(null);
      try {
        const detail = await fetchDeepDiveProbe(current.id, probeId);
        if (!mountedRef.current) {
          return;
        }
        setRevisited(detail);
      } catch (caught) {
        if (!mountedRef.current) {
          return;
        }
        setError(toError(caught, "revisit"));
      } finally {
        if (mountedRef.current) {
          setRevisiting(false);
        }
      }
    },
    [],
  );

  const closeRevisit = useCallback(() => {
    setRevisited(null);
  }, []);

  const clearError = useCallback(() => {
    setError(null);
  }, []);

  const activeProbe = useMemo(() => activeProbeOf(state), [state]);
  const viewedProbe = revisited?.probe ?? activeProbe;
  const viewedTurns = useMemo(() => {
    if (revisited !== null) {
      return revisited.turns;
    }
    if (state === null || activeProbe === null) {
      return [];
    }
    return state.turns.filter((turn) => turn.probe_id === activeProbe.probe_id);
  }, [revisited, state, activeProbe]);

  return {
    status,
    state,
    loadError,
    error,
    starting,
    submitting,
    skipping,
    finishing,
    revisiting,
    draft,
    activeProbe,
    viewedProbe,
    viewedTurns,
    revisitedProbeId: revisited?.probe.probe_id ?? null,
    setDraft,
    refresh: () => load(),
    start,
    submit,
    retry,
    skip,
    finish,
    revisit,
    closeRevisit,
    clearError,
  };
}
