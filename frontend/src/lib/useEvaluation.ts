import { useCallback, useRef, useState } from "react";

import {
  ApiError,
  createRevision,
  fetchLatestScorecard,
  fetchSubmissionReview,
  newIdempotencyKey,
  type ScorecardResponse,
  type SubmissionReviewResponse,
} from "./api";

export type EvaluationView = "workbench" | "review" | "scorecard";

export interface Evaluation {
  view: EvaluationView;
  review: SubmissionReviewResponse | null;
  scorecard: ScorecardResponse | null;
  reviewLoading: boolean;
  reviewError: string | null;
  submitting: boolean;
  submitError: string | null;
  scorecardLoading: boolean;
  scorecardError: string | null;
  openReview: (sessionId: string) => Promise<void>;
  closeReview: () => void;
  confirmSubmission: (sessionId: string) => Promise<void>;
  backToWorkbench: () => void;
  showScorecard: (sessionId: string) => Promise<void>;
  retryConfirm: (sessionId: string) => Promise<void>;
}

const POLL_ATTEMPTS = 20;
const POLL_INTERVAL_MS = 750;

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong.";
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms);
  });
}

function isRevisionConflict(error: unknown): boolean {
  return (
    error instanceof ApiError && error.code === "session.revision_conflict"
  );
}

/**
 * Submission review, immutable-revision creation, and scorecard state
 * (spec §4, §5.4, §9). Evaluation may run asynchronously, so a completed
 * response is polled without ever creating a duplicate revision.
 */
export function useEvaluation(
  flushSave: () => Promise<boolean>,
  onRevision?: (revision: number) => void,
): Evaluation {
  const [view, setView] = useState<EvaluationView>("workbench");
  const [review, setReview] = useState<SubmissionReviewResponse | null>(null);
  const [scorecard, setScorecard] = useState<ScorecardResponse | null>(null);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [scorecardLoading, setScorecardLoading] = useState(false);
  const [scorecardError, setScorecardError] = useState<string | null>(null);
  const pendingKeyRef = useRef<{ sessionId: string; key: string } | null>(null);

  const openReview = useCallback(
    async (sessionId: string) => {
      setReviewLoading(true);
      setReviewError(null);
      const saved = await flushSave();
      if (!saved) {
        setReviewError(
          "Save your pending changes before reviewing the submission.",
        );
        setReviewLoading(false);
        return;
      }
      try {
        const next = await fetchSubmissionReview(sessionId);
        setReview(next);
        setScorecardError(null);
        setView("review");
      } catch (error) {
        setReviewError(errorMessage(error));
      } finally {
        setReviewLoading(false);
      }
    },
    [flushSave],
  );

  const closeReview = useCallback(() => {
    setView("workbench");
  }, []);

  const waitForScorecard = useCallback(
    async (sessionId: string): Promise<ScorecardResponse> => {
      for (let attempt = 0; attempt < POLL_ATTEMPTS; attempt += 1) {
        await delay(POLL_INTERVAL_MS);
        try {
          return await fetchLatestScorecard(sessionId);
        } catch (error) {
          if (
            error instanceof ApiError &&
            error.code === "evaluation.not_completed"
          ) {
            continue;
          }
          throw error;
        }
      }
      throw new ApiError(
        409,
        "evaluation.not_completed",
        "The evaluation is still running. Check back shortly.",
        {},
      );
    },
    [],
  );

  const confirmSubmission = useCallback(
    async (sessionId: string) => {
      setSubmitting(true);
      setSubmitError(null);
      const saved = await flushSave();
      if (!saved) {
        setSubmitError(
          "Save your pending changes before starting the evaluation.",
        );
        setSubmitting(false);
        return;
      }
      if (pendingKeyRef.current?.sessionId !== sessionId) {
        pendingKeyRef.current = { sessionId, key: newIdempotencyKey() };
      }
      const key = pendingKeyRef.current.key;
      // A stale expected revision (for example because a Deep Dive turn bumped
      // the session after the review was loaded) is recoverable: refresh the
      // review's current revision and retry once with the same idempotency key
      // so a browser retry cannot create a duplicate revision (§5.2, §5.4).
      const createWithRecovery = async (
        expectedRevision: number | null,
      ): Promise<ScorecardResponse> => {
        try {
          return await createRevision(sessionId, true, expectedRevision, key);
        } catch (error) {
          if (!isRevisionConflict(error)) {
            throw error;
          }
          const fresh = await fetchSubmissionReview(sessionId);
          setReview(fresh);
          onRevision?.(fresh.current_revision);
          return await createRevision(
            sessionId,
            true,
            fresh.current_revision,
            key,
          );
        }
      };
      try {
        let next: ScorecardResponse;
        try {
          next = await createWithRecovery(review?.current_revision ?? null);
        } catch (error) {
          if (
            error instanceof ApiError &&
            error.code === "evaluation.not_completed"
          ) {
            next = await waitForScorecard(sessionId);
          } else {
            throw error;
          }
        }
        if (next.evaluation_status !== "completed") {
          next = await waitForScorecard(sessionId);
        }
        setScorecard(next);
        pendingKeyRef.current = null;
        setView("scorecard");
      } catch (error) {
        setSubmitError(errorMessage(error));
      } finally {
        setSubmitting(false);
      }
    },
    [flushSave, onRevision, review, waitForScorecard],
  );

  const retryConfirm = useCallback(
    async (sessionId: string) => {
      await confirmSubmission(sessionId);
    },
    [confirmSubmission],
  );

  const backToWorkbench = useCallback(() => {
    setView("workbench");
  }, []);

  const showScorecard = useCallback(async (sessionId: string) => {
    setScorecardLoading(true);
    setScorecardError(null);
    try {
      const next = await fetchLatestScorecard(sessionId);
      setScorecard(next);
      setView("scorecard");
    } catch (error) {
      setScorecardError(errorMessage(error));
    } finally {
      setScorecardLoading(false);
    }
  }, []);

  return {
    view,
    review,
    scorecard,
    reviewLoading,
    reviewError,
    submitting,
    submitError,
    scorecardLoading,
    scorecardError,
    openReview,
    closeReview,
    confirmSubmission,
    backToWorkbench,
    showScorecard,
    retryConfirm,
  };
}
