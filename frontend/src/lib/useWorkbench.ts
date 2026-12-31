import { useCallback, useEffect, useRef, useState } from "react";

import type { SnapshotArtifacts } from "../contracts";
import {
  ApiError,
  askClarification,
  createSession,
  fetchCatalog,
  fetchClarifications,
  fetchSession,
  newIdempotencyKey,
  saveArtifacts,
  saveGraph,
  updatePhase,
  type CatalogProblem,
  type ClarificationAnswer,
  type SessionResponse,
} from "./api";
import {
  emptyArtifacts,
  serializableArtifacts,
} from "./artifacts";
import {
  emptyGraphState,
  serializableGraph,
  type GraphState,
} from "./graph";

const SESSION_STORAGE_KEY = "groundwork-session-id";
/**
 * Debounce for committed changes — discrete actions such as adding or
 * removing a row, priority clicks, and canvas document edits (spec §5.2).
 */
const AUTOSAVE_COMMIT_DELAY_MS = 700;
/**
 * Shared idle window for high-frequency changes (spec §5.2). Keystrokes in an
 * open draft row and canvas node moves schedule no save of their own: one
 * save fires after this much quiet time, and explicit commits ("Done",
 * phase changes, interviewer requests, submission) flush sooner.
 */
const AUTOSAVE_IDLE_DELAY_MS = 3000;

export type LoadStatus = "loading" | "empty" | "error" | "ready";
export type SaveStatus = "idle" | "unsaved" | "saving" | "saved" | "error";

export interface SaveScheduleOptions {
  /**
   * True (the default) for discrete committed actions, which save after the
   * short debounce. False for in-progress draft input such as keystrokes in a
   * text field: the change stays client-side and persists through the longer
   * idle window or the next explicit flush ("Done", a phase change, an
   * interviewer request, submission — spec §5.2).
   */
  commit?: boolean;
}

export interface ClarificationBudget {
  max: number;
  remaining: number;
}

function readStoredSessionId(): string | null {
  try {
    return window.localStorage.getItem(SESSION_STORAGE_KEY);
  } catch {
    return null;
  }
}

function storeSessionId(sessionId: string): void {
  try {
    window.localStorage.setItem(SESSION_STORAGE_KEY, sessionId);
  } catch {
    // A convenience only; storage may be unavailable.
  }
}

function clearStoredSessionId(): void {
  try {
    window.localStorage.removeItem(SESSION_STORAGE_KEY);
  } catch {
    // ignore
  }
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong.";
}

/**
 * The current server revision carried by a `session.revision_conflict` response,
 * or null when the error is something else. A conflict means another operation
 * (for example a Deep Dive turn) advanced the session revision, so the client
 * must adopt the server value and retry instead of staying pinned to a stale
 * expected revision (§5.2).
 */
function revisionConflictCurrent(error: unknown): number | null {
  if (
    error instanceof ApiError &&
    error.code === "session.revision_conflict" &&
    typeof error.detail.current_revision === "number"
  ) {
    return error.detail.current_revision;
  }
  return null;
}

export interface Workbench {
  status: LoadStatus;
  loadError: string | null;
  problems: CatalogProblem[];
  problem: CatalogProblem | null;
  session: SessionResponse | null;
  artifacts: SnapshotArtifacts;
  graph: GraphState;
  saveStatus: SaveStatus;
  saveError: string | null;
  clarifications: ClarificationAnswer[];
  budget: ClarificationBudget | null;
  askingClarification: boolean;
  clarificationError: string | null;
  starting: boolean;
  changingPhase: boolean;
  phaseError: string | null;
  startSession: (problemId: string) => Promise<void>;
  retryLoad: () => void;
  updateArtifacts: (
    updater: (current: SnapshotArtifacts) => SnapshotArtifacts,
    options?: SaveScheduleOptions,
  ) => void;
  updateGraph: (
    updater: (current: GraphState) => GraphState,
    options?: SaveScheduleOptions,
  ) => void;
  /**
   * Adopt a newer server revision after an operation that bumped it outside the
   * autosave path (for example a committed Deep Dive turn). Never lowers the
   * revision, so a late response cannot roll the client back (§5.2).
   */
  syncRevision: (revision: number) => void;
  retrySave: () => void;
  /** Persist pending drafts and resolve to whether the save succeeded. */
  flushSave: () => Promise<boolean>;
  changePhase: (phase: number) => Promise<void>;
  ask: (question: string) => Promise<boolean>;
  retryClarification: () => Promise<boolean>;
}

export function useWorkbench(): Workbench {
  const [status, setStatus] = useState<LoadStatus>("loading");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [problems, setProblems] = useState<CatalogProblem[]>([]);
  const [problem, setProblem] = useState<CatalogProblem | null>(null);
  const [session, setSession] = useState<SessionResponse | null>(null);
  const [artifacts, setArtifacts] = useState<SnapshotArtifacts>(emptyArtifacts);
  const [graph, setGraph] = useState<GraphState>(emptyGraphState);
  const [saveStatus, setSaveStatus] = useState<SaveStatus>("idle");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [clarifications, setClarifications] = useState<ClarificationAnswer[]>([]);
  const [budget, setBudget] = useState<ClarificationBudget | null>(null);
  const [askingClarification, setAskingClarification] = useState(false);
  const [clarificationError, setClarificationError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [changingPhase, setChangingPhase] = useState(false);
  const [phaseError, setPhaseError] = useState<string | null>(null);
  const [loadNonce, setLoadNonce] = useState(0);

  const sessionRef = useRef<SessionResponse | null>(null);
  const artifactsRef = useRef<SnapshotArtifacts>(artifacts);
  const graphRef = useRef<GraphState>(graph);
  const artifactsDirtyRef = useRef(false);
  const graphDirtyRef = useRef(false);
  const layoutDirtyRef = useRef(false);
  const changeCounterRef = useRef(0);
  const graphVersionRef = useRef(0);
  const layoutVersionRef = useRef(0);
  const scheduleRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const scheduledDueRef = useRef<number | null>(null);
  const commitDueRef = useRef<number | null>(null);
  const draftDueRef = useRef<number | null>(null);
  const saveRunRef = useRef<Promise<void> | null>(null);
  const forceRevisionRef = useRef(false);
  const saveFailedRef = useRef(false);
  const lastQuestionRef = useRef<{ question: string; key: string } | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (scheduleRef.current !== null) {
        clearTimeout(scheduleRef.current);
        scheduleRef.current = null;
      }
      scheduledDueRef.current = null;
    };
  }, []);

  useEffect(() => {
    artifactsRef.current = artifacts;
  }, [artifacts]);

  useEffect(() => {
    graphRef.current = graph;
  }, [graph]);

  const applyProblems = useCallback(
    (items: CatalogProblem[]) => {
      setProblems(items);
      for (const candidate of items) {
        if (candidate.id === sessionRef.current?.problem_id) {
          setProblem(candidate);
        }
      }
    },
    [],
  );

  const adoptSession = useCallback(
    (next: SessionResponse, items: CatalogProblem[]) => {
      sessionRef.current = next;
      setSession(next);
      const initial = next.artifacts ?? emptyArtifacts();
      artifactsRef.current = initial;
      setArtifacts(initial);
      const initialGraph: GraphState = {
        document: next.graph_document ?? emptyGraphState().document,
        layout: next.graph_layout ?? emptyGraphState().layout,
      };
      graphRef.current = initialGraph;
      setGraph(initialGraph);
      artifactsDirtyRef.current = false;
      graphDirtyRef.current = false;
      layoutDirtyRef.current = false;
      commitDueRef.current = null;
      draftDueRef.current = null;
      if (scheduleRef.current !== null) {
        clearTimeout(scheduleRef.current);
        scheduleRef.current = null;
      }
      scheduledDueRef.current = null;
      changeCounterRef.current = 0;
      graphVersionRef.current = 0;
      layoutVersionRef.current = 0;
      saveFailedRef.current = false;
      setSaveStatus("saved");
      setSaveError(null);
      setProblem(items.find((item) => item.id === next.problem_id) ?? null);
    },
    [],
  );

  const loadClarifications = useCallback(async (sessionId: string) => {
    try {
      const history = await fetchClarifications(sessionId);
      setClarifications(history.clarifications);
      setBudget({
        max: history.max_questions,
        remaining: history.remaining_questions,
      });
    } catch (error) {
      setClarificationError(errorMessage(error));
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function load(): Promise<void> {
      setStatus("loading");
      setLoadError(null);
      let items: CatalogProblem[] = [];
      try {
        items = await fetchCatalog();
        if (!cancelled) applyProblems(items);
      } catch (error) {
        if (!cancelled) setLoadError(errorMessage(error));
      }

      const stored = readStoredSessionId();
      if (stored) {
        try {
          const existing = await fetchSession(stored);
          if (cancelled) return;
          adoptSession(existing, items);
          setStatus("ready");
          void loadClarifications(existing.id);
          return;
        } catch {
          if (cancelled) return;
          clearStoredSessionId();
        }
      }

      if (cancelled) return;
      setStatus(items.length > 0 ? "empty" : "error");
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [applyProblems, adoptSession, loadClarifications, loadNonce]);

  const runSaveRef = useRef<((drain: boolean) => Promise<void>) | null>(null);

  const clearScheduleTimer = useCallback(() => {
    if (scheduleRef.current !== null) {
      clearTimeout(scheduleRef.current);
      scheduleRef.current = null;
    }
    scheduledDueRef.current = null;
  }, []);

  /*
   * One timer serves every pending save, armed for the earliest deadline.
   * Committed actions keep a short deadline that later drafts cannot push
   * back; draft input resets only its own idle deadline (spec §5.2). The
   * callback goes through `runSaveRef` so the save loop can arm it too.
   */
  const armScheduleTimer = useCallback(() => {
    const commitDue = commitDueRef.current;
    const draftDue = draftDueRef.current;
    const due = Math.min(
      commitDue ?? Number.POSITIVE_INFINITY,
      draftDue ?? Number.POSITIVE_INFINITY,
    );
    if (!Number.isFinite(due)) {
      clearScheduleTimer();
      return;
    }
    if (scheduleRef.current !== null && scheduledDueRef.current === due) {
      return;
    }
    if (scheduleRef.current !== null) {
      clearTimeout(scheduleRef.current);
    }
    scheduledDueRef.current = due;
    scheduleRef.current = setTimeout(
      () => {
        scheduleRef.current = null;
        scheduledDueRef.current = null;
        if (mountedRef.current && !saveFailedRef.current) {
          void runSaveRef.current?.(false);
        }
      },
      Math.max(0, due - Date.now()),
    );
  }, [clearScheduleTimer]);

  const runSave = useCallback(
    (drain: boolean): Promise<void> => {
      if (saveRunRef.current) {
        if (!drain) {
          return saveRunRef.current;
        }
        // An explicit flush waits for the active save and then keeps going
        // until every pending change, including ones that arrived while it
        // was in flight, is persisted.
        const active = saveRunRef.current;
        return active.then(() => {
          if (!mountedRef.current || saveFailedRef.current) {
            return;
          }
          if (
            artifactsDirtyRef.current ||
            graphDirtyRef.current ||
            layoutDirtyRef.current
          ) {
            return runSaveRef.current?.(true);
          }
        });
      }

      const run = (async () => {
        while (
          mountedRef.current &&
          (artifactsDirtyRef.current ||
            graphDirtyRef.current ||
            layoutDirtyRef.current)
        ) {
          // Every resource dirty when the pass starts is included in it, so
          // the deadlines that scheduled the pass are satisfied. Edits that
          // arrive while the requests are in flight record fresh deadlines
          // and wait for the next pass.
          commitDueRef.current = null;
          draftDueRef.current = null;
          clearScheduleTimer();
          setSaveStatus("saving");
          setSaveError(null);

          const saveGraphNow = graphDirtyRef.current || layoutDirtyRef.current;
          const saveArtifactsNow = artifactsDirtyRef.current;
          const graphVersion = graphVersionRef.current;
          const layoutVersion = layoutVersionRef.current;
          const graphSnapshot = saveGraphNow
            ? serializableGraph(graphRef.current)
            : null;
          const artifactVersion = changeCounterRef.current;
          const artifactSnapshot = saveArtifactsNow
            ? serializableArtifacts(artifactsRef.current)
            : null;

          try {
            if (graphSnapshot !== null) {
              const current = sessionRef.current;
              if (!current) {
                return;
              }
              const updated = await saveGraph(
                current.id,
                graphSnapshot.document,
                graphSnapshot.layout,
                forceRevisionRef.current ? null : current.revision,
              );
              sessionRef.current = updated;
              setSession(updated);
              forceRevisionRef.current = false;
              saveFailedRef.current = false;
              if (graphVersionRef.current === graphVersion) {
                graphDirtyRef.current = false;
              }
              if (layoutVersionRef.current === layoutVersion) {
                layoutDirtyRef.current = false;
              }
            }
            if (artifactSnapshot !== null) {
              const current = sessionRef.current;
              if (!current) {
                return;
              }
              const updated = await saveArtifacts(
                current.id,
                artifactSnapshot,
                forceRevisionRef.current ? null : current.revision,
              );
              sessionRef.current = updated;
              setSession(updated);
              forceRevisionRef.current = false;
              saveFailedRef.current = false;
              if (changeCounterRef.current === artifactVersion) {
                artifactsDirtyRef.current = false;
              }
            }
          } catch (error) {
            if (
              error instanceof ApiError &&
              error.code === "session.revision_conflict" &&
              typeof error.detail.current_revision === "number"
            ) {
              const current = sessionRef.current;
              if (!current) {
                return;
              }
              sessionRef.current = {
                ...current,
                revision: error.detail.current_revision,
              };
              forceRevisionRef.current = true;
              continue;
            }
            saveFailedRef.current = true;
            setSaveStatus("error");
            setSaveError(errorMessage(error));
            return;
          }

          const stillDirty =
            artifactsDirtyRef.current ||
            graphDirtyRef.current ||
            layoutDirtyRef.current;
          // Only claim Saved when the acknowledged snapshots leave nothing
          // pending; newer in-flight edits stay visibly unsaved until the
          // pass that persists them completes (spec §5.2).
          setSaveStatus(stillDirty ? "unsaved" : "saved");
          if (!drain && stillDirty) {
            // Whatever arrived in flight already recorded its own deadline;
            // let that fire instead of writing again right away.
            armScheduleTimer();
            return;
          }
        }
      })();

      saveRunRef.current = run.finally(() => {
        saveRunRef.current = null;
      });
      return saveRunRef.current;
    },
    [armScheduleTimer, clearScheduleTimer],
  );
  useEffect(() => {
    runSaveRef.current = runSave;
  }, [runSave]);

  const markDirty = useCallback(
    (commit: boolean) => {
      saveFailedRef.current = false;
      // While a request is in flight the strip keeps reporting Saving; the
      // pending state is only for edits awaiting a save that has not started.
      if (saveRunRef.current === null) {
        setSaveStatus("unsaved");
      }
      const now = Date.now();
      if (commit) {
        const due = now + AUTOSAVE_COMMIT_DELAY_MS;
        commitDueRef.current =
          commitDueRef.current === null
            ? due
            : Math.min(commitDueRef.current, due);
      } else {
        draftDueRef.current = now + AUTOSAVE_IDLE_DELAY_MS;
      }
      armScheduleTimer();
    },
    [armScheduleTimer],
  );

  const updateArtifacts = useCallback(
    (
      updater: (current: SnapshotArtifacts) => SnapshotArtifacts,
      options?: SaveScheduleOptions,
    ) => {
      const next = updater(artifactsRef.current);
      artifactsRef.current = next;
      setArtifacts(next);
      changeCounterRef.current += 1;
      artifactsDirtyRef.current = true;
      markDirty(options?.commit ?? true);
    },
    [markDirty],
  );

  const updateGraph = useCallback(
    (
      updater: (current: GraphState) => GraphState,
      options?: SaveScheduleOptions,
    ) => {
      const previous = graphRef.current;
      const next = updater(previous);
      if (next === previous) {
        return;
      }
      graphRef.current = next;
      setGraph(next);
      let commit = options?.commit ?? true;
      const documentChanged = next.document !== previous.document;
      if (documentChanged) {
        graphDirtyRef.current = true;
        graphVersionRef.current += 1;
      }
      if (next.layout !== previous.layout) {
        layoutDirtyRef.current = true;
        layoutVersionRef.current += 1;
        if (!documentChanged) {
          // Pure node moves are presentation-only state (§5.4): they never
          // trigger their own prompt save, only the shared idle window.
          commit = false;
        }
      }
      markDirty(commit);
    },
    [markDirty],
  );

  const retrySave = useCallback(() => {
    forceRevisionRef.current = false;
    saveFailedRef.current = false;
    void runSave(true);
  }, [runSave]);

  const syncRevision = useCallback((revision: number) => {
    const current = sessionRef.current;
    if (
      current === null ||
      !Number.isFinite(revision) ||
      revision <= current.revision
    ) {
      return;
    }
    const next = { ...current, revision };
    sessionRef.current = next;
    setSession(next);
    // The stale-token guard only applies to the failed request that produced
    // the conflict; a server-provided revision is authoritative.
    forceRevisionRef.current = false;
  }, []);

  const flushSave = useCallback(async (): Promise<boolean> => {
    forceRevisionRef.current = false;
    saveFailedRef.current = false;
    await runSave(true);
    return !saveFailedRef.current;
  }, [runSave]);

  const startSession = useCallback(
    async (problemId: string) => {
      setStarting(true);
      setLoadError(null);
      try {
        const created = await createSession(problemId);
        storeSessionId(created.id);
        adoptSession(created, problems);
        setStatus("ready");
        setClarifications([]);
        setBudget(null);
        void loadClarifications(created.id);
      } catch (error) {
        setLoadError(errorMessage(error));
      } finally {
        setStarting(false);
      }
    },
    [adoptSession, loadClarifications, problems],
  );

  const retryLoad = useCallback(() => {
    setLoadNonce((nonce) => nonce + 1);
  }, []);

  const changePhase = useCallback(
    async (phase: number) => {
      const current = sessionRef.current;
      if (!current) {
        return;
      }
      if (phase === current.current_phase) {
        return;
      }
      setChangingPhase(true);
      setPhaseError(null);
      await runSave(true);
      if (saveFailedRef.current) {
        setChangingPhase(false);
        setPhaseError("Save your pending changes before changing phase.");
        return;
      }
      const latest = sessionRef.current;
      if (!latest) {
        setChangingPhase(false);
        return;
      }
      try {
        const updated = await updatePhase(latest.id, phase, latest.revision);
        sessionRef.current = updated;
        setSession(updated);
      } catch (error) {
        const currentRevision = revisionConflictCurrent(error);
        if (currentRevision === null) {
          setPhaseError(errorMessage(error));
          return;
        }
        // Another operation advanced the session, so retry once against the
        // server's current revision instead of trapping the candidate on an
        // unrecoverable conflict.
        const reconciled = { ...latest, revision: currentRevision };
        sessionRef.current = reconciled;
        setSession(reconciled);
        try {
          const retried = await updatePhase(
            reconciled.id,
            phase,
            currentRevision,
          );
          sessionRef.current = retried;
          setSession(retried);
        } catch (retryError) {
          setPhaseError(errorMessage(retryError));
        }
      } finally {
        setChangingPhase(false);
      }
    },
    [runSave],
  );

  const ask = useCallback(
    async (question: string): Promise<boolean> => {
      const current = sessionRef.current;
      if (!current) {
        return false;
      }
      const existing = lastQuestionRef.current;
      const key =
        existing?.question === question ? existing.key : newIdempotencyKey();
      lastQuestionRef.current = { question, key };
      setAskingClarification(true);
      setClarificationError(null);
      await runSave(true);
      if (saveFailedRef.current) {
        setAskingClarification(false);
        setClarificationError(
          "Save your pending changes before asking the interviewer.",
        );
        return false;
      }
      const latest = sessionRef.current;
      if (!latest) {
        setAskingClarification(false);
        return false;
      }
      try {
        const answer = await askClarification(latest.id, question, key);
        setClarifications((previous) =>
          previous.some((entry) => entry.id === answer.id)
            ? previous
            : [...previous, answer],
        );
        setBudget((previous) => ({
          max: previous?.max ?? 5,
          remaining: answer.remaining_questions,
        }));
        lastQuestionRef.current = null;
        return true;
      } catch (error) {
        setClarificationError(errorMessage(error));
        return false;
      } finally {
        setAskingClarification(false);
      }
    },
    [runSave],
  );

  const retryClarification = useCallback(async () => {
    const pending = lastQuestionRef.current;
    if (pending) {
      return ask(pending.question);
    }
    return false;
  }, [ask]);

  return {
    status,
    loadError,
    problems,
    problem,
    session,
    artifacts,
    graph,
    saveStatus,
    saveError,
    clarifications,
    budget,
    askingClarification,
    clarificationError,
    starting,
    changingPhase,
    phaseError,
    startSession,
    retryLoad,
    updateArtifacts,
    updateGraph,
    syncRevision,
    retrySave,
    flushSave,
    changePhase,
    ask,
    retryClarification,
  };
}
