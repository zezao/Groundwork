import type { SubmissionArtifactSection, SubmissionReviewResponse } from "../../lib/api";
import { Badge, type BadgeTone } from "../Badge";
import { Button } from "../Button";
import { Text } from "../Text";

export interface SubmissionReviewDialogProps {
  review: SubmissionReviewResponse;
  submitting: boolean;
  error: string | null;
  onBack: () => void;
  onConfirm: () => void;
  onRetry: () => void;
}

const SECTION_TONE: Record<SubmissionArtifactSection["status"], BadgeTone> = {
  included: "success",
  skipped: "neutral",
  incomplete: "warning",
};

const SECTION_LABEL: Record<SubmissionArtifactSection["status"], string> = {
  included: "Included",
  skipped: "Skipped",
  incomplete: "Incomplete",
};

const DEEP_DIVE_TONE: Record<string, BadgeTone> = {
  complete: "success",
  partial: "warning",
  not_started: "neutral",
};

const DEEP_DIVE_LABEL: Record<string, string> = {
  complete: "Complete",
  partial: "Partial",
  not_started: "Not started",
};

function reviewHash(review: SubmissionReviewResponse): string {
  const hash = review.current_semantic_content_hash;
  return hash.length > 12 ? `${hash.slice(0, 8)}…${hash.slice(-4)}` : hash;
}

/**
 * Submission review and explicit confirmation (spec §4). Finishing a session
 * or leaving a Deep Dive never submits automatically; only "Confirm &
 * evaluate" creates the immutable revision.
 */
export function SubmissionReviewDialog({
  review,
  submitting,
  error,
  onBack,
  onConfirm,
  onRetry,
}: SubmissionReviewDialogProps) {
  const evaluator = review.evaluator;
  const deepDiveTone = DEEP_DIVE_TONE[review.deep_dive_status] ?? "neutral";
  const deepDiveLabel =
    DEEP_DIVE_LABEL[review.deep_dive_status] ?? review.deep_dive_status;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-on-surface/40 p-6">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="submission-review-title"
        className="flex max-h-[calc(100vh-3rem)] w-full max-w-2xl flex-col overflow-hidden rounded-xl border border-outline-variant bg-surface-container-lowest shadow-lg"
      >
        <div className="flex items-start justify-between gap-4 border-b border-outline-variant px-6 py-4">
          <div className="flex flex-col gap-1">
            <Text id="submission-review-title" variant="headline-lg" as="h1">
              Submission review
            </Text>
            <Text variant="body-sm" className="max-w-prose text-on-surface-variant">
              Confirming creates an immutable revision snapshot (
              <span className="font-mono text-mono-sm text-on-surface">
                rev {review.next_revision}
              </span>
              ) for evaluation. Leaving the workbench or finishing a Deep Dive
              never submits automatically.
            </Text>
          </div>
          <Badge tone="neutral" className="shrink-0 font-mono">
            {review.title}
          </Badge>
        </div>

        <div className="flex flex-col gap-4 overflow-y-auto px-6 py-4">
          <div className="flex items-center justify-between gap-2">
            <Text variant="label-sm" as="span" className="text-on-surface-variant">
              ARTIFACT SUMMARY
            </Text>
            <span className="font-mono text-mono-sm text-on-surface-variant">
              snapshot {reviewHash(review)}
            </span>
          </div>

          <div className="divide-y divide-outline-variant overflow-hidden rounded-xl border border-outline-variant">
            {review.artifact_sections.map((section) => (
              <div
                key={section.key}
                className="flex items-center justify-between gap-4 bg-surface-container-lowest px-3 py-2"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <Text variant="title-sm" as="span">
                    {section.title}
                  </Text>
                  <span className="truncate font-mono text-mono-sm text-on-surface-variant">
                    {section.detail}
                  </span>
                </div>
                <Badge tone={SECTION_TONE[section.status]}>
                  {SECTION_LABEL[section.status]}
                </Badge>
              </div>
            ))}
            <div className="flex items-center justify-between gap-4 bg-surface-container-lowest px-3 py-2">
              <div className="flex min-w-0 items-center gap-3">
                <Text variant="title-sm" as="span">
                  Deep Dives
                </Text>
                <span className="truncate font-mono text-mono-sm text-on-surface-variant">
                  {review.deep_dive_detail}
                </span>
              </div>
              <Badge tone={deepDiveTone}>{deepDiveLabel}</Badge>
            </div>
          </div>

          {review.missing_or_partial.length > 0 ? (
            <div
              role="note"
              className="flex items-start gap-2 rounded-lg border border-warning bg-warning-container/60 px-3 py-2"
            >
              <span
                aria-hidden="true"
                className="mt-0.5 font-mono text-title-sm text-on-warning-container"
              >
                !
              </span>
              <Text variant="body-sm" className="text-on-warning-container">
                <strong>Missing or partial artifacts:</strong>{" "}
                {review.missing_or_partial.join(" ")} You can still submit now,
                or return to the workbench to complete them before locking this
                revision.
              </Text>
            </div>
          ) : null}

          <div className="flex flex-col gap-2 rounded-lg border border-outline-variant bg-surface-container-low px-3 py-2">
            <div className="flex flex-wrap items-center gap-2">
              <Text variant="body-sm" as="span" className="text-on-surface-variant">
                Evaluated by
              </Text>
              <Text variant="body-sm" as="span" className="font-medium">
                {evaluator.is_mock
                  ? evaluator.label
                  : `${evaluator.provider} · ${evaluator.model}`}
              </Text>
              <Badge tone={evaluator.verified ? "success" : "warning"}>
                {evaluator.verified ? "Verified" : "Unverified"}
              </Badge>
            </div>
            <Text variant="body-sm" className="text-on-surface-variant">
              {evaluator.notice}
            </Text>
            <Text variant="body-sm" className="text-on-surface-variant">
              {review.disclosure.external_request &&
              review.disclosure.provider_host !== null ? (
                <>
                  Evaluation requests are sent to{" "}
                  <span className="font-mono text-mono-sm text-primary">
                    {review.disclosure.provider_host}
                  </span>{" "}
                  when you confirm.
                </>
              ) : (
                <>
                  This evaluation runs locally. No provider request leaves this
                  machine for the simulated evaluation.
                </>
              )}
            </Text>
          </div>

          {error !== null ? (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-error bg-error-container px-3 py-2 text-on-error-container"
            >
              <Text variant="body-sm" className="text-on-error-container">
                {error}
              </Text>
              <Button variant="secondary" size="sm" onClick={onRetry}>
                Retry
              </Button>
            </div>
          ) : null}
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-outline-variant bg-surface-container-low px-6 py-3">
          <Button variant="secondary" onClick={onBack} disabled={submitting}>
            Back to workbench
          </Button>
          <Button
            onClick={onConfirm}
            disabled={submitting || !review.can_submit}
            aria-busy={submitting}
          >
            {submitting ? "Evaluating…" : "Confirm & evaluate"}
          </Button>
        </div>
      </div>
    </div>
  );
}
