import type { ArtifactRef } from "../../contracts";
import type { DeepDiveTurnView, ProbeView } from "../../lib/api";
import type { DeepDive } from "../../lib/useDeepDive";
import { Badge } from "../Badge";
import { Button } from "../Button";
import { Text } from "../Text";

function probeStatusLabel(probe: ProbeView): string {
  switch (probe.status) {
    case "active":
      return "Active";
    case "completed":
      return "Answered";
    case "skipped":
      return "Skipped";
    default:
      return probe.status;
  }
}

function probeStatusTone(
  probe: ProbeView,
): "primary" | "success" | "neutral" {
  if (probe.status === "active") {
    return "primary";
  }
  if (probe.status === "completed") {
    return "success";
  }
  return "neutral";
}

function sessionStatusLabel(status: string | undefined): string {
  switch (status) {
    case "active":
      return "In progress";
    case "completed":
      return "Completed";
    case "finished_early":
      return "Finished early";
    default:
      return "Not started";
  }
}

function QuestionIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M9.5 9a2.5 2.5 0 1 1 3.6 2.25c-.7.35-1.1 1.05-1.1 1.85v.4"
        stroke="currentColor"
        strokeWidth="1.9"
        strokeLinecap="round"
      />
      <circle cx="12" cy="17.4" r="1.1" fill="currentColor" />
      <path
        d="M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18Z"
        stroke="currentColor"
        strokeWidth="1.6"
        opacity="0.5"
      />
    </svg>
  );
}

function ReferenceSummary({
  references,
  referenceLabel,
}: {
  references: ArtifactRef[];
  referenceLabel: (ref: ArtifactRef) => string;
}) {
  const labels = references
    .map((ref) => referenceLabel(ref))
    .filter((label) => label.length > 0);
  if (labels.length === 0) {
    return null;
  }
  return (
    <div className="flex flex-wrap items-center gap-1 border-t border-outline-variant pt-2 font-mono text-mono-sm text-on-surface-variant">
      <span aria-hidden="true" className="text-primary">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none">
          <circle cx="12" cy="12" r="3.2" stroke="currentColor" strokeWidth="1.8" />
          <path
            d="M12 3v3M12 18v3M3 12h3M18 12h3"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </svg>
      </span>
      <span>Highlighted on canvas:</span>
      <span className="text-primary">{labels.join(" · ")}</span>
    </div>
  );
}

function QuestionCard({
  probe,
  maxFollowUps,
  referenceLabel,
}: {
  probe: ProbeView;
  maxFollowUps: number;
  referenceLabel: (ref: ArtifactRef) => string;
}) {
  return (
    <article className="flex flex-col gap-3 rounded-xl border border-outline-variant bg-surface-container-low p-3">
      <div className="flex items-start justify-between gap-2">
        <Text as="h3" variant="title-sm" className="text-on-surface">
          {probe.title.length > 0 ? probe.title : probe.topic}
        </Text>
        <Badge tone="neutral" className="shrink-0 font-mono">
          {probe.category}
        </Badge>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-b border-outline-variant pb-2">
        {probe.is_hypothetical ? (
          <Badge tone="info" className="uppercase tracking-wide">
            Hypothetical
          </Badge>
        ) : null}
        <span className="font-body text-body-sm text-on-surface-variant">
          {probe.is_hypothetical
            ? "Stress scenario · drawn from the problem profile"
            : `Probe ${probe.order}`}
        </span>
        <span className="ml-auto font-mono text-mono-sm text-on-surface-variant">
          {probe.remaining_follow_ups} of {maxFollowUps} follow-ups left
        </span>
      </div>

      <p className="whitespace-pre-wrap font-body text-body-md text-on-surface text-pretty">
        {probe.question_text}
      </p>

      <ReferenceSummary
        references={probe.references}
        referenceLabel={referenceLabel}
      />
    </article>
  );
}

function Transcript({ turns }: { turns: DeepDiveTurnView[] }) {
  // The primary probe question is rendered once, in the question card above;
  // the transcript carries the candidate responses and follow-up turns.
  const visible = turns.filter((turn) => turn.operation !== "primary_probe");
  if (visible.length === 0) {
    return null;
  }
  return (
    <ol aria-label="Deep Dive conversation" className="flex flex-col gap-2">
      {visible.map((turn) => {
        const isCandidate = turn.role === "candidate";
        return (
          <li
            key={turn.turn_id}
            className={
              isCandidate
                ? "rounded-xl border border-outline-variant bg-surface-container-lowest p-3"
                : "rounded-xl border border-outline-variant bg-surface-container-low p-3"
            }
          >
            <div className="mb-1 flex items-center justify-between gap-2">
              <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
                {isCandidate ? "Your response" : "Interviewer"}
              </span>
              {isCandidate ? (
                <Badge tone="success">Saved</Badge>
              ) : null}
            </div>
            <p className="whitespace-pre-wrap font-body text-body-sm text-on-surface text-pretty">
              {turn.content}
            </p>
          </li>
        );
      })}
    </ol>
  );
}

function RecoveryAlert({ deepDive }: { deepDive: DeepDive }) {
  const error = deepDive.error;
  if (error === null) {
    return null;
  }
  const isTurnError = error.operation === "turn";
  const isValidation = error.code === "deep_dive.validation_failed";
  const isSaveRequired = error.code === "session.save_required";
  const title = isSaveRequired
    ? "Save your pending changes before continuing."
    : isValidation
    ? isTurnError
      ? "The interviewer's response didn't pass validation."
      : "Couldn't generate a valid probe."
    : isTurnError
      ? "The interviewer didn't respond. Your answer is saved."
      : error.operation === "generate"
        ? "Couldn't generate the next probe."
        : error.operation === "revisit"
          ? "Couldn't load that conversation."
          : "That action didn't complete.";
  return (
    <div
      role="alert"
      className="flex flex-col gap-2 rounded-xl border border-warning bg-warning-container/60 p-3"
    >
      <div className="flex items-start gap-2">
        <span aria-hidden="true" className="mt-0.5 shrink-0 text-on-warning-container">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
            <path
              d="M12 4 21 20H3L12 4Z"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinejoin="round"
            />
            <path
              d="M12 10v4M12 17.2v.1"
              stroke="currentColor"
              strokeWidth="1.9"
              strokeLinecap="round"
            />
          </svg>
        </span>
        <div className="flex flex-col gap-0.5">
          <Text as="h4" variant="title-sm" className="text-on-warning-container">
            {title}
          </Text>
          <span className="font-mono text-mono-sm text-on-warning-container">
            {error.category !== null ? `${error.category} · ` : ""}
            {error.message}
          </span>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2 pt-1">
        {error.retryable || error.operation === "turn" ? (
          <Button
            size="sm"
            onClick={() => void deepDive.retry()}
            disabled={
              deepDive.submitting || deepDive.starting || deepDive.skipping
            }
          >
            Retry
          </Button>
        ) : null}
        {deepDive.activeProbe !== null ? (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void deepDive.skip()}
            disabled={deepDive.skipping || deepDive.submitting}
          >
            Skip this probe
          </Button>
        ) : null}
        {deepDive.state?.status === "active" ? (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void deepDive.finish()}
            disabled={deepDive.finishing}
          >
            Finish Deep Dives
          </Button>
        ) : null}
      </div>
    </div>
  );
}

function Composer({ deepDive }: { deepDive: DeepDive }) {
  const busy =
    deepDive.submitting || deepDive.skipping || deepDive.finishing;
  const hasDraft = deepDive.draft.trim().length > 0;
  const hasSaved = deepDive.viewedTurns.some(
    (turn) => turn.role === "candidate",
  );

  let stateLabel = "Draft";
  if (deepDive.error?.operation === "turn") {
    stateLabel = "Error";
  } else if (deepDive.submitting) {
    stateLabel = "Submitting…";
  } else if (hasDraft) {
    stateLabel = "Draft";
  } else if (hasSaved) {
    stateLabel = "Saved";
  }

  return (
    <div className="flex flex-col gap-2 rounded-xl border border-outline-variant bg-surface-container-lowest p-3">
      <label
        htmlFor="deep-dive-response"
        className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant"
      >
        Defend &amp; refine your architecture
      </label>
      <textarea
        id="deep-dive-response"
        aria-label="Deep Dive response"
        rows={4}
        value={deepDive.draft}
        disabled={busy}
        placeholder={
          hasSaved
            ? "Add a follow-up note or edit your saved answer…"
            : "Explain your reasoning, trade-offs, and any canvas changes you make…"
        }
        onChange={(event) => deepDive.setDraft(event.target.value)}
        onKeyDown={(event) => {
          if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
            event.preventDefault();
            if (!busy && hasDraft) {
              void deepDive.submit();
            }
          }
        }}
        className="w-full resize-none rounded-md border border-outline-variant bg-surface-container-low px-3 py-2 font-body text-body-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus-visible:outline-none disabled:opacity-60"
      />
      <div className="flex items-center justify-between gap-2 pt-1">
        <div className="flex items-center gap-2">
          <span
            aria-live="polite"
            className="font-mono text-mono-sm text-on-surface-variant"
          >
            {stateLabel}
          </span>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void deepDive.skip()}
            disabled={busy}
          >
            Skip probe
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void deepDive.finish()}
            disabled={busy}
          >
            Finish
          </Button>
        </div>
        <Button
          size="sm"
          onClick={() => void deepDive.submit()}
          disabled={busy || !hasDraft}
        >
          Submit response
        </Button>
      </div>
    </div>
  );
}

function StartCard({
  deepDive,
  canStart,
  gateMessage,
}: {
  deepDive: DeepDive;
  canStart: boolean;
  gateMessage: string;
}) {
  return (
    <div className="flex flex-col gap-3 p-4">
      <Text as="h2" variant="title-md" className="text-on-surface">
        Ready for adaptive Deep Dives
      </Text>
      {canStart ? (
        <>
          <Text variant="body-sm" className="text-on-surface-variant">
            The interviewer will examine your current architecture and ask one
            focused question at a time. You can edit the canvas between turns,
            and every response is saved before the next turn is requested.
          </Text>
          <Button
            className="self-start"
            onClick={() => void deepDive.start()}
            disabled={deepDive.starting}
          >
            {deepDive.starting ? "Generating…" : "Start Deep Dives"}
          </Button>
        </>
      ) : (
        <Text variant="body-sm" className="text-on-surface-variant">
          {gateMessage}
        </Text>
      )}
    </div>
  );
}

function ContinueCard({ deepDive }: { deepDive: DeepDive }) {
  const state = deepDive.state;
  const remaining = state?.remaining_primary_probes ?? 0;
  const canGenerate = remaining > 0;
  return (
    <div className="flex flex-col gap-3 p-4">
      <Text as="h2" variant="title-md" className="text-on-surface">
        Probe closed
      </Text>
      <Text variant="body-sm" className="text-on-surface-variant">
        {canGenerate
          ? "Generate the next topic, or finish Deep Dives if you have covered what you want to discuss."
          : "You have used the available primary probes. Finish Deep Dives to continue."}
      </Text>
      <div className="flex flex-wrap gap-2">
        {canGenerate ? (
          <Button
            onClick={() => void deepDive.start()}
            disabled={deepDive.starting}
          >
            {deepDive.starting ? "Generating…" : "Generate next probe"}
          </Button>
        ) : null}
        <Button
          variant="secondary"
          onClick={() => void deepDive.finish()}
          disabled={deepDive.finishing}
        >
          {deepDive.finishing ? "Finishing…" : "Finish Deep Dives"}
        </Button>
      </div>
    </div>
  );
}

function CompletionSummary({ deepDive }: { deepDive: DeepDive }) {
  const state = deepDive.state;
  if (state === null) {
    return null;
  }
  const finishedEarly = state.status === "finished_early";
  return (
    <div className="flex flex-1 flex-col gap-3 p-4">
      <div className="flex flex-col gap-3 rounded-xl border border-outline-variant bg-surface-container-low p-4">
        <div className="flex items-center justify-between gap-2">
          <Text as="h2" variant="title-md" className="text-on-surface">
            {finishedEarly ? "Deep Dives finished early" : "Deep Dives complete"}
          </Text>
          <Badge tone={finishedEarly ? "neutral" : "success"} className="font-mono">
            {state.primary_probes_used} / {state.max_primary_probes} probes
          </Badge>
        </div>
        <Text variant="body-sm" className="text-on-surface-variant">
          Your interview session and architecture changes are saved. The
          immutable evaluation snapshot is created only after you explicitly
          confirm submission, not here.
        </Text>
        <ul className="flex flex-col gap-2 border-t border-outline-variant pt-2">
          <li className="flex items-center gap-2">
            <Badge tone="success">Saved</Badge>
            <span className="font-body text-body-sm text-on-surface">
              Session and architecture changes saved
            </span>
          </li>
          <li className="flex items-center gap-2">
            <Badge tone="neutral" className="font-mono">
              {state.primary_probes_used} / {state.max_primary_probes}
            </Badge>
            <span className="font-body text-body-sm text-on-surface">
              Topics explored
            </span>
          </li>
        </ul>
      </div>
      <Text variant="body-sm" className="text-on-surface-variant">
        Continue through the top-bar Review &amp; finish action when the
        submission review is available. Deep Dive completion does not grade the
        attempt.
      </Text>
    </div>
  );
}

function RevisitView({
  deepDive,
  referenceLabel,
}: {
  deepDive: DeepDive;
  referenceLabel: (ref: ArtifactRef) => string;
}) {
  const probe = deepDive.viewedProbe;
  if (probe === null) {
    return null;
  }
  return (
    <div className="flex flex-1 flex-col gap-3 overflow-y-auto p-4">
      <div className="flex items-center justify-between gap-2">
        <Text as="h2" variant="title-sm" className="text-on-surface">
          {probe.topic} · revisit
        </Text>
        <Button variant="ghost" size="sm" onClick={deepDive.closeRevisit}>
          Back to current
        </Button>
      </div>
      <Badge tone={probeStatusTone(probe)}>{probeStatusLabel(probe)}</Badge>
      <QuestionCard
        probe={probe}
        maxFollowUps={deepDive.state?.max_follow_ups_per_probe ?? 0}
        referenceLabel={referenceLabel}
      />
      <Transcript turns={deepDive.viewedTurns} />
      <Text variant="body-sm" className="text-on-surface-variant">
        This is read-only history. Revisiting a completed probe never rewrites
        its order or previous turns.
      </Text>
    </div>
  );
}

export interface DeepDivePanelProps {
  deepDive: DeepDive;
  canStart: boolean;
  gateMessage: string;
  referenceLabel: (ref: ArtifactRef) => string;
  onCollapse: () => void;
}

export function DeepDivePanel({
  deepDive,
  canStart,
  gateMessage,
  referenceLabel,
  onCollapse,
}: DeepDivePanelProps) {
  const state = deepDive.state;
  const viewedId = deepDive.viewedProbe?.probe_id ?? null;
  const isRevisiting =
    deepDive.revisitedProbeId !== null &&
    deepDive.revisitedProbeId !== state?.active_probe_id;

  return (
    <aside
      aria-label="Deep Dive interviewer"
      className="flex min-h-0 w-[360px] shrink-0 flex-col overflow-hidden border-r border-outline-variant bg-surface-container-lowest xl:w-[392px]"
    >
      <div className="flex items-center justify-between gap-2 border-b border-outline-variant bg-surface-container-low px-4 py-2">
        <div className="flex min-w-0 items-center gap-2">
          <span
            aria-hidden="true"
            className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-info-container text-on-info-container"
          >
            <QuestionIcon />
          </span>
          <span className="font-label text-label-md text-on-surface">
            Deep Dive
          </span>
          <span className="font-mono text-mono-sm tabular-nums text-on-surface-variant">
            {state !== null ? `${state.primary_probes_used} of ${state.max_primary_probes}` : "—"}
          </span>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <span className="font-mono text-mono-sm text-on-surface-variant">
            {sessionStatusLabel(state?.status)}
          </span>
          <Button
            variant="ghost"
            size="sm"
            iconOnly
            aria-label="Collapse Deep Dive panel"
            onClick={onCollapse}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="m15 6-6 6 6 6"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </Button>
        </div>
      </div>

      {state !== null && state.probes.length > 0 ? (
        <nav
          aria-label="Deep Dive probes"
          className="flex flex-col gap-1 border-b border-outline-variant px-4 py-2"
        >
          <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
            Session probes
          </span>
          {state.probes.map((probe) => {
            const isViewed = probe.probe_id === viewedId;
            return (
              <button
                key={probe.probe_id}
                type="button"
                aria-current={isViewed ? "true" : undefined}
                onClick={() => {
                  if (probe.probe_id === state.active_probe_id) {
                    deepDive.closeRevisit();
                  } else {
                    void deepDive.revisit(probe.probe_id);
                  }
                }}
                className={
                  isViewed
                    ? "flex items-center justify-between gap-2 rounded-md border border-primary bg-surface-container-low px-2 py-1.5 text-left"
                    : "flex items-center justify-between gap-2 rounded-md border border-transparent px-2 py-1.5 text-left motion-state hover:bg-surface-container-low"
                }
              >
                <span className="min-w-0 truncate font-body text-body-sm text-on-surface">
                  {probe.order}. {probe.topic}
                </span>
                <Badge tone={probeStatusTone(probe)} className="shrink-0 font-mono">
                  {probeStatusLabel(probe)}
                </Badge>
              </button>
            );
          })}
        </nav>
      ) : null}

      <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">
        {deepDive.status === "loading" ? (
          <div className="p-4" role="status">
            <Text variant="body-sm" className="text-on-surface-variant">
              Loading Deep Dives…
            </Text>
          </div>
        ) : deepDive.status === "error" ? (
          <div className="flex flex-col gap-2 p-4" role="alert">
            <Text as="h2" variant="title-sm" className="text-on-surface">
              Could not load Deep Dives
            </Text>
            <Text variant="body-sm" className="text-on-surface-variant">
              {deepDive.loadError ?? "The interviewer is unavailable."}
            </Text>
            <Button
              variant="secondary"
              size="sm"
              className="self-start"
              onClick={() => void deepDive.refresh()}
            >
              Retry
            </Button>
          </div>
        ) : isRevisiting ? (
          <RevisitView deepDive={deepDive} referenceLabel={referenceLabel} />
        ) : state === null ? (
          <div className="p-4">
            <Text variant="body-sm" className="text-on-surface-variant">
              No Deep Dive session yet.
            </Text>
          </div>
        ) : deepDive.error !== null && deepDive.activeProbe === null && state.status === "not_started" ? (
          <div className="flex flex-col gap-3 p-4">
            <RecoveryAlert deepDive={deepDive} />
            <StartCard
              deepDive={deepDive}
              canStart={canStart}
              gateMessage={gateMessage}
            />
          </div>
        ) : state.status === "completed" || state.status === "finished_early" ? (
          <CompletionSummary deepDive={deepDive} />
        ) : deepDive.activeProbe !== null ? (
          <div className="flex flex-1 flex-col gap-3 p-4">
            <QuestionCard
              probe={deepDive.activeProbe}
              maxFollowUps={state.max_follow_ups_per_probe}
              referenceLabel={referenceLabel}
            />
            <Transcript turns={deepDive.viewedTurns} />
            <RecoveryAlert deepDive={deepDive} />
            <Composer deepDive={deepDive} />
          </div>
        ) : state.status === "not_started" ? (
          <StartCard
            deepDive={deepDive}
            canStart={canStart}
            gateMessage={gateMessage}
          />
        ) : (
          <div className="flex flex-col gap-3 p-4">
            <RecoveryAlert deepDive={deepDive} />
            <ContinueCard deepDive={deepDive} />
          </div>
        )}
      </div>
    </aside>
  );
}
