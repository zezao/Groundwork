import { useMemo, useState } from "react";

import type { ArtifactRef } from "../../contracts";
import type {
  DimensionSummary,
  ScorecardCriterion,
  ScorecardResponse,
} from "../../lib/api";
import { Badge, type BadgeTone } from "../Badge";
import { Button } from "../Button";
import { Text } from "../Text";

export interface ScorecardViewProps {
  scorecard: ScorecardResponse;
  problemTitle: string;
  onBack: () => void;
  onResubmit: () => void;
  resubmitDisabled?: boolean;
}

const STATUS_TONE: Record<ScorecardCriterion["status"], BadgeTone> = {
  pass: "success",
  partial: "warning",
  fail: "error",
};

const STATUS_LABEL: Record<ScorecardCriterion["status"], string> = {
  pass: "PASS",
  partial: "PARTIAL",
  fail: "FAIL",
};

function shortHash(hash: string): string {
  return hash.length > 12 ? `${hash.slice(0, 8)}…${hash.slice(-4)}` : hash;
}

function humanizeCriterion(criterionId: string): string {
  const tail = criterionId.includes(".")
    ? criterionId.slice(criterionId.indexOf(".") + 1)
    : criterionId;
  const words = tail.replace(/[_.]+/g, " ").trim();
  return words.length === 0
    ? criterionId
    : words.charAt(0).toUpperCase() + words.slice(1);
}

function referenceLabel(reference: ArtifactRef): string {
  const field =
    reference.field !== null && reference.field.length > 0
      ? ` · field: ${reference.field}`
      : "";
  return `${reference.artifact_type}: ${reference.artifact_id}${field}`;
}

function outcomeTotals(dimensions: DimensionSummary[]): {
  pass: number;
  partial: number;
  fail: number;
} {
  return dimensions.reduce(
    (totals, dimension) => ({
      pass: totals.pass + dimension.pass_count,
      partial: totals.partial + dimension.partial_count,
      fail: totals.fail + dimension.fail_count,
    }),
    { pass: 0, partial: 0, fail: 0 },
  );
}

function EvidenceBlock({ criterion }: { criterion: ScorecardCriterion }) {
  if (criterion.evidence.length === 0) {
    return (
      <Text variant="body-sm" className="text-on-surface-variant">
        No supporting evidence was cited for this criterion.
      </Text>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <span className="font-label text-label-sm text-on-surface-variant">
        EVIDENCE
      </span>
      <div className="grid gap-2 sm:grid-cols-2">
        {criterion.evidence.map((item, index) => (
          <div
            key={`${item.reference.artifact_id}-${index}`}
            className="flex flex-col gap-1 rounded-lg border border-outline-variant bg-surface-container-low px-3 py-2"
          >
            <span className="font-mono text-mono-sm text-primary">
              {referenceLabel(item.reference)}
            </span>
            <blockquote className="border-l-2 border-outline-variant pl-2 font-body text-body-sm text-on-surface">
              “{item.display_text}”
            </blockquote>
          </div>
        ))}
      </div>
    </div>
  );
}

function CriterionCard({
  criterion,
  dimensionIndex,
}: {
  criterion: ScorecardCriterion;
  dimensionIndex: number;
}) {
  return (
    <article
      className="flex flex-col gap-3 rounded-xl border border-outline-variant bg-surface-container-lowest p-4"
      aria-label={`Criterion ${humanizeCriterion(criterion.criterion_id)}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <Badge tone={STATUS_TONE[criterion.status]}>
            {STATUS_LABEL[criterion.status]}
          </Badge>
          <Text variant="title-md" as="h3">
            {humanizeCriterion(criterion.criterion_id)}
          </Text>
        </div>
        <span className="shrink-0 font-mono text-mono-sm text-on-surface-variant">
          Dim {dimensionIndex}
        </span>
      </div>

      <Text variant="body-sm" className="text-on-surface-variant">
        {criterion.rationale}
      </Text>

      {criterion.improvements.length > 0 ? (
        <div className="flex items-start gap-2 rounded-lg border border-warning/40 bg-warning-container/40 px-3 py-2">
          <span
            aria-hidden="true"
            className="mt-0.5 font-mono text-title-sm text-warning"
          >
            ↑
          </span>
          <div className="flex flex-col gap-1">
            <Text variant="body-sm" className="text-on-surface">
              <strong>Improvements</strong>
            </Text>
            <ul className="list-disc pl-5 font-body text-body-sm text-on-surface-variant">
              {criterion.improvements.map((item, index) => (
                <li key={`improvement-${index}`}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}

      {criterion.strengths.length > 0 ? (
        <div className="flex flex-col gap-1">
          <span className="font-label text-label-sm text-on-surface-variant">
            STRENGTHS
          </span>
          <ul className="list-disc pl-5 font-body text-body-sm text-on-surface-variant">
            {criterion.strengths.map((item, index) => (
              <li key={`strength-${index}`}>{item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {criterion.gaps.length > 0 ? (
        <div className="flex flex-col gap-1">
          <span className="font-label text-label-sm text-on-surface-variant">
            GAPS
          </span>
          <ul className="list-disc pl-5 font-body text-body-sm text-on-surface-variant">
            {criterion.gaps.map((item, index) => (
              <li key={`gap-${index}`}>{item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <EvidenceBlock criterion={criterion} />
    </article>
  );
}

/**
 * Evidence-linked scorecard (spec §4, §5.4, §9, §10.7.1, §10.10). Renders
 * criteria, statuses, anchored evidence, and static findings. It never renders
 * an aggregate score, and a mocked evaluator is always labelled and unverified.
 */
export function ScorecardView({
  scorecard,
  problemTitle,
  onBack,
  onResubmit,
  resubmitDisabled = false,
}: ScorecardViewProps) {
  const [filter, setFilter] = useState<string>("all");
  const evaluator = scorecard.evaluator;
  // The backend compares the evaluated semantic hash with the current draft's
  // semantic hash (spec §5.4, §8.3). The client never re-derives staleness from
  // a cached session snapshot: Deep Dive and clarification changes are not
  // mirrored into that snapshot, which produced false "stale" scorecards.
  const stale = scorecard.stale;
  const totals = outcomeTotals(scorecard.dimensions);

  const dimensionOrder = scorecard.dimensions.map((item) => item.dimension);
  const dimensionNumber = useMemo(() => {
    const map = new Map<string, number>();
    dimensionOrder.forEach((name, index) => map.set(name, index + 1));
    return map;
  }, [dimensionOrder]);

  const filteredCriteria =
    filter === "all"
      ? scorecard.criteria
      : scorecard.criteria.filter((item) => item.dimension === filter);

  return (
    <div className="flex min-h-screen flex-col bg-surface text-on-surface">
      <header className="sticky top-0 z-40 flex h-11 shrink-0 items-center justify-between gap-3 border-b border-outline-variant bg-surface-container-lowest px-4">
        <div className="flex min-w-0 items-center gap-3">
          <Text variant="title-md" as="h1" className="shrink-0">
            Groundwork
          </Text>
          <span aria-hidden="true" className="text-outline-variant">
            /
          </span>
          <span className="truncate font-title text-title-md">{problemTitle}</span>
          <span className="hidden shrink-0 rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 font-mono text-mono-sm text-on-surface-variant xl:inline">
            Phase 4 · Evaluation
          </span>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Button variant="secondary" size="sm" onClick={onBack}>
            Edit in workbench
          </Button>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-[1200px] flex-col gap-5 px-6 py-6">
        {stale ? (
          <div
            role="note"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning bg-warning-container/60 px-4 py-2"
          >
            <div className="flex items-center gap-2">
              <Badge tone="warning">Stale</Badge>
              <Text variant="body-sm" className="text-on-warning-container">
                You edited this design after this evaluation. Showing results
                for revision {scorecard.revision_number} · hash{" "}
                <span className="font-mono text-mono-sm">
                  {shortHash(scorecard.evaluated_semantic_content_hash)}
                </span>
              </Text>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={onResubmit}
              disabled={resubmitDisabled}
            >
              Review &amp; resubmit
            </Button>
          </div>
        ) : null}

        <section className="flex flex-col gap-3 rounded-xl border border-outline-variant bg-surface-container-lowest p-5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 font-mono text-mono-sm">
              PHASE 4 · EVALUATION {scorecard.evaluation_status.toUpperCase()}
            </span>
            <span className="font-mono text-mono-sm text-on-surface-variant">
              Snapshot rev {scorecard.revision_number} ·{" "}
              {shortHash(scorecard.evaluated_semantic_content_hash)}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Text variant="body-sm" as="span" className="text-on-surface-variant">
              Evaluated by{" "}
              <span className="font-medium text-on-surface">
                {evaluator.provider} · {evaluator.model}
              </span>
            </Text>
            <Badge tone={evaluator.verified ? "success" : "warning"}>
              {evaluator.verified ? "Verified" : "Unverified"}
            </Badge>
          </div>

          <Text variant="headline-lg" as="h2">
            {evaluator.is_mock ? evaluator.label : "Evaluation completed"}
          </Text>
          <Text variant="body-sm" className="max-w-3xl text-on-surface-variant">
            {evaluator.notice}
          </Text>
          <Text variant="body-sm" className="max-w-3xl text-on-surface-variant">
            This scorecard shows per-criterion statuses and evidence. It does not
            reduce the result to a single aggregate score.
          </Text>

          <div className="flex flex-wrap items-center gap-4 rounded-lg border border-outline-variant bg-surface-container-low px-4 py-2">
            <span className="font-label text-label-sm text-on-surface-variant">
              CRITERIA OUTCOME
            </span>
            <span className="flex items-center gap-1.5 font-mono text-mono-sm">
              <span className="inline-block h-2 w-2 rounded-full bg-success" aria-hidden="true" />
              {totals.pass} PASS
            </span>
            <span className="flex items-center gap-1.5 font-mono text-mono-sm">
              <span className="inline-block h-2 w-2 rounded-full bg-warning" aria-hidden="true" />
              {totals.partial} PARTIAL
            </span>
            <span className="flex items-center gap-1.5 font-mono text-mono-sm">
              <span className="inline-block h-2 w-2 rounded-full bg-error" aria-hidden="true" />
              {totals.fail} FAIL
            </span>
          </div>
        </section>

        <div className="grid items-stretch gap-4 md:grid-cols-3">
          {scorecard.dimensions.map((dimension, index) => (
            <div
              key={dimension.dimension}
              className="flex h-full flex-col gap-2 rounded-xl border border-outline-variant bg-surface-container-lowest p-4"
            >
              <Text variant="title-md" as="h3">
                {index + 1}. {dimension.dimension}
              </Text>
              <Text variant="body-sm" className="text-on-surface-variant">
                {dimension.criteria_count}{" "}
                {dimension.criteria_count === 1 ? "criterion" : "criteria"} ·{" "}
                {dimension.pass_count} PASS · {dimension.partial_count} PARTIAL ·{" "}
                {dimension.fail_count} FAIL
              </Text>
            </div>
          ))}
        </div>

        <section className="grid grid-cols-12 items-start gap-5">
          <div className="col-span-12 flex flex-col gap-4 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Text variant="headline-md" as="h2">
                Evidence-linked rubric
              </Text>
              <div
                role="tablist"
                aria-label="Filter criteria by dimension"
                className="flex flex-wrap items-center gap-1"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={filter === "all"}
                  onClick={() => setFilter("all")}
                  className={`rounded-full px-3 py-1 font-label text-label-sm motion-state ${
                    filter === "all"
                      ? "bg-primary text-on-primary"
                      : "border border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:border-primary"
                  }`}
                >
                  All ({scorecard.criteria.length})
                </button>
                {scorecard.dimensions.map((dimension) => (
                  <button
                    key={dimension.dimension}
                    type="button"
                    role="tab"
                    aria-selected={filter === dimension.dimension}
                    onClick={() => setFilter(dimension.dimension)}
                    className={`rounded-full px-3 py-1 font-label text-label-sm motion-state ${
                      filter === dimension.dimension
                        ? "bg-primary text-on-primary"
                        : "border border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:border-primary"
                    }`}
                  >
                    {dimension.dimension}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-col gap-3">
              {filteredCriteria.length === 0 ? (
                <Text variant="body-sm" className="text-on-surface-variant">
                  No criteria in this dimension.
                </Text>
              ) : (
                filteredCriteria.map((criterion) => (
                  <CriterionCard
                    key={criterion.criterion_id}
                    criterion={criterion}
                    dimensionIndex={dimensionNumber.get(criterion.dimension) ?? 0}
                  />
                ))
              )}
            </div>

            <section className="flex flex-col gap-2 rounded-xl border border-outline-variant bg-surface-container-lowest p-4">
              <Text variant="headline-md" as="h2">
                Static findings
              </Text>
              <Text variant="body-sm" className="text-on-surface-variant">
                Facts computed by the app before the judge ran. They are not
                criteria and do not affect the outcome.
              </Text>
              {scorecard.static_findings.length === 0 ? (
                <Text variant="body-sm" className="text-on-surface-variant">
                  No static findings were produced for this revision.
                </Text>
              ) : (
                <div className="flex flex-col gap-2">
                  {scorecard.static_findings.map((finding) => (
                    <div
                      key={finding.finding_id}
                      className="flex items-center justify-between gap-3 rounded-lg border border-outline-variant bg-surface-container-low px-3 py-2"
                    >
                      <Text variant="body-sm" className="text-on-surface">
                        {finding.fact_text}
                      </Text>
                      <div className="flex shrink-0 flex-wrap justify-end gap-1">
                        {finding.artifact_refs.length === 0 ? (
                          <span className="rounded-sm border border-outline-variant bg-surface-container px-1.5 py-0.5 font-mono text-mono-sm text-on-surface-variant">
                            {finding.kind}
                          </span>
                        ) : (
                          finding.artifact_refs.map((reference) => (
                            <span
                              key={`${finding.finding_id}-${reference.artifact_id}`}
                              className="rounded-sm border border-outline-variant bg-surface-container px-1.5 py-0.5 font-mono text-mono-sm text-on-surface-variant"
                            >
                              {reference.artifact_type}: {reference.artifact_id}
                            </span>
                          ))
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <aside className="col-span-12 flex flex-col gap-4 lg:col-span-5">
            <div className="flex flex-col overflow-hidden rounded-xl border border-outline-variant bg-surface-container-lowest">
              <div className="flex items-center justify-between gap-2 border-b border-outline-variant bg-surface-container-low px-4 py-3">
                <Text variant="title-md" as="h2">
                  Reference solution
                </Text>
                <Badge
                  tone={scorecard.reference_solution_unlocked ? "success" : "neutral"}
                >
                  {scorecard.reference_solution_unlocked ? "UNLOCKED" : "LOCKED"}
                </Badge>
              </div>

              {scorecard.reference_solution_unlocked &&
              scorecard.reference_solution !== null ? (
                <div className="flex flex-col gap-3 p-4">
                  <ReferenceText
                    label="Requirements restated"
                    value={scorecard.reference_solution.requirements_restated}
                  />
                  <ReferenceText
                    label="Key generation"
                    value={scorecard.reference_solution.key_generation}
                  />
                  <ReferenceText
                    label="Storage"
                    value={scorecard.reference_solution.storage}
                  />
                  <ReferenceText
                    label="Write path"
                    value={scorecard.reference_solution.write_path}
                  />
                  <ReferenceText
                    label="Redirect path"
                    value={scorecard.reference_solution.redirect_path}
                  />
                  <ReferenceText
                    label="Analytics path"
                    value={scorecard.reference_solution.analytics_path}
                  />
                  <ReferenceText
                    label="Availability & failure handling"
                    value={
                      scorecard.reference_solution
                        .availability_and_failure_handling
                    }
                  />
                  <ReferenceText
                    label="Capacity"
                    value={scorecard.reference_solution.capacity}
                  />

                  {scorecard.reference_solution.alternatives.length > 0 ? (
                    <div className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-variant">
                        ALTERNATIVES
                      </span>
                      <ul className="flex list-disc flex-col gap-1 pl-5 font-body text-body-sm text-on-surface-variant">
                        {scorecard.reference_solution.alternatives.map(
                          (alternative, index) => (
                            <li key={`alternative-${index}`}>
                              <span className="text-on-surface">
                                {alternative.decision}
                              </span>
                              : {alternative.option_a} vs.{" "}
                              {alternative.option_b}. {alternative.trade_off}
                            </li>
                          ),
                        )}
                      </ul>
                    </div>
                  ) : null}

                  {scorecard.reference_solution.strong_deep_dive.length > 0 ? (
                    <div className="flex flex-col gap-1">
                      <span className="font-label text-label-sm text-on-surface-variant">
                        STRONG DEEP DIVE COVERAGE
                      </span>
                      <ul className="flex list-disc flex-col gap-1 pl-5 font-body text-body-sm text-on-surface-variant">
                        {scorecard.reference_solution.strong_deep_dive.map(
                          (item, index) => (
                            <li key={`deep-dive-${index}`}>{item}</li>
                          ),
                        )}
                      </ul>
                    </div>
                  ) : null}
                </div>
              ) : (
                <div className="p-4">
                  <Text variant="body-sm" className="text-on-surface-variant">
                    The reference solution unlocks only after an evaluation has
                    completed successfully.
                  </Text>
                </div>
              )}
            </div>

            <div className="flex flex-col gap-2 rounded-xl border border-outline-variant bg-surface-container-low p-4">
              <Text variant="title-sm" as="h2">
                Immutable revision policy
              </Text>
              <Text variant="body-sm" className="text-on-surface-variant">
                This scorecard is bound to revision {scorecard.revision_number}.
                Modifying any requirement, API contract, or canvas node in the
                workbench preserves this scorecard as{" "}
                <span className="font-mono text-mono-sm text-warning">STALE</span>{" "}
                until you submit a new snapshot.
              </Text>
            </div>
          </aside>
        </section>
      </main>
    </div>
  );
}

function ReferenceText({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="font-label text-label-sm text-on-surface-variant">
        {label.toUpperCase()}
      </span>
      <Text variant="body-sm" className="text-on-surface">
        {value}
      </Text>
    </div>
  );
}
