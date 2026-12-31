import { useEffect, useState, type KeyboardEvent, type ReactNode } from "react";

import type { CatalogProblem } from "../../lib/api";
import {
  blankAssumption,
  blankEstimate,
  blankNfr,
  blankRequirement,
  newAssumptionId,
  newEstimateId,
  newNfrId,
  newRequirementId,
  nfrHasNumericTarget,
} from "../../lib/artifacts";
import type {
  FunctionalRequirement,
  NonFunctionalRequirement,
  Priority,
  SnapshotArtifacts,
} from "../../contracts";
import { cn } from "../../lib/cn";
import { gateMessage } from "../../lib/graph";
import type { SaveScheduleOptions, Workbench } from "../../lib/useWorkbench";
import { Badge, CountPill } from "../Badge";
import { AddButton, Button } from "../Button";
import { Text } from "../Text";
import { ClarificationPanel } from "./ClarificationPanel";
import { TextAreaField } from "./Fields";

function RemoveButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <Button
      variant="ghost"
      size="sm"
      iconOnly
      aria-label={label}
      title={label}
      className="shrink-0 self-start"
      onClick={onClick}
    >
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M4 7h16M9 7V4.5h6V7m-8 0 .8 12h8.4L17 7"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </Button>
  );
}

const PRIORITY_ORDER: Priority[] = ["P0", "P1", "P2"];

const PRIORITY_TONE: Record<Priority, string> = {
  P0: "border border-transparent bg-primary text-on-primary",
  P1: "border border-transparent bg-info-container text-on-info-container",
  P2: "border border-transparent bg-surface-container text-on-surface-variant",
};

function PriorityButton({
  priority,
  onCycle,
}: {
  priority: Priority;
  onCycle: () => void;
}) {
  return (
    <button
      type="button"
      title="Cycle priority"
      onClick={onCycle}
      className={cn(
        "shrink-0 rounded-sm px-1.5 py-0.5 font-mono text-mono-xs font-medium motion-state focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary",
        PRIORITY_TONE[priority],
      )}
    >
      {priority}
    </button>
  );
}

function TargetBox({
  label,
  value,
  onValueChange,
  placeholder,
  highlight = false,
}: {
  label: string;
  value: string;
  onValueChange: (value: string) => void;
  placeholder?: string;
  highlight?: boolean;
}) {
  return (
    <div
      className={cn(
        "flex flex-col gap-1 rounded-sm border p-1.5",
        highlight
          ? "border-primary bg-surface-container-low"
          : "border-outline-variant bg-surface-container-low",
      )}
    >
      <span
        className={cn(
          "px-0.5 font-mono text-mono-xs uppercase tracking-wide",
          highlight ? "text-primary" : "text-on-surface-variant",
        )}
      >
        {label}
      </span>
      <input
        aria-label={label}
        value={value}
        onChange={(event) => onValueChange(event.target.value)}
        placeholder={placeholder}
        className={cn(
          "w-full rounded-sm border bg-surface-container-lowest px-1.5 py-0.5 font-mono text-mono-xs text-on-surface placeholder:text-on-surface-variant focus-visible:outline-2 focus-visible:outline-offset-1",
          highlight ? "border-primary/60 focus-visible:outline-primary" : "border-outline-variant focus-visible:outline-primary",
        )}
      />
    </div>
  );
}

function SectionHeader({
  title,
  badge,
}: {
  title: string;
  badge?: ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-2">
      <Text as="h2" variant="label-md" className="uppercase tracking-wide text-on-surface-variant">
        {title}
      </Text>
      {badge}
    </div>
  );
}

function insertAfter<T extends { id: string }>(list: T[], id: string | null, item: T): T[] {
  if (id === null) {
    return [...list, item];
  }
  const index = list.findIndex((entry) => entry.id === id);
  if (index === -1) {
    return [...list, item];
  }
  return [...list.slice(0, index + 1), item, ...list.slice(index + 1)];
}

function useFocusTarget(): [string | null, (id: string) => void] {
  const [target, setTarget] = useState<string | null>(null);
  useEffect(() => {
    if (target === null) {
      return;
    }
    const element = document.getElementById(target);
    if (element instanceof HTMLElement) {
      element.focus();
    }
    setTarget(null);
  }, [target]);
  return [target, setTarget];
}

function ProblemBrief({ problem }: { problem: CatalogProblem | null }) {
  return (
    <section className="flex flex-col gap-1 border-b border-outline-variant bg-surface-container px-4 py-3">
      <SectionHeader title="Problem brief" />
      {problem ? (
        <>
          <Text variant="title-sm" className="text-on-surface">
            {problem.title}
          </Text>
          <Text variant="body-sm" className="text-on-surface-variant">
            {problem.public_prompt}
          </Text>
        </>
      ) : (
        <Text variant="body-sm" className="text-on-surface-variant">
          The problem brief is unavailable. Reload to fetch the catalog.
        </Text>
      )}
    </section>
  );
}

export interface ScopePanelProps {
  workbench: Workbench;
  onRequestShortcut?: () => void;
}

/** Phase 1 — Problem &amp; Scoping editors (spec §4, §6.8). */
export function ScopePanel({ workbench }: ScopePanelProps) {
  const { artifacts, updateArtifacts } = workbench;
  const [, setFocusTarget] = useFocusTarget();
  /*
   * Rows start collapsed, including after a reload: expanding the first row
   * automatically would reopen entries the candidate had deliberately closed.
   * A row opens only on an explicit click or when the candidate adds a new one.
   */
  const [activeRequirementId, setActiveRequirementId] = useState<string | null>(
    null,
  );
  const [activeNfrId, setActiveNfrId] = useState<string | null>(null);
  const [activeAssumptionId, setActiveAssumptionId] = useState<string | null>(
    null,
  );
  const [activeEstimateId, setActiveEstimateId] = useState<string | null>(null);
  const [estimateTab, setEstimateTab] = useState<"estimate" | "math">(
    "estimate",
  );

  /*
   * Collapsing or switching away from an open row is the explicit commit
   * gesture for its draft: persist immediately instead of waiting for the
   * idle window (spec §5.2).
   */
  function commitDrafts(): void {
    void workbench.flushSave();
  }

  const setRequirements = (
    list: FunctionalRequirement[],
    options?: SaveScheduleOptions,
  ) =>
    updateArtifacts(
      (current) => ({ ...current, functional_requirements: list }),
      options,
    );
  const setNfrs = (
    list: NonFunctionalRequirement[],
    options?: SaveScheduleOptions,
  ) =>
    updateArtifacts(
      (current) => ({ ...current, non_functional_requirements: list }),
      options,
    );
  const setAssumptions = (
    list: SnapshotArtifacts["assumptions"],
    options?: SaveScheduleOptions,
  ) =>
    updateArtifacts((current) => ({ ...current, assumptions: list }), options);
  const setEstimates = (
    list: SnapshotArtifacts["estimates"],
    options?: SaveScheduleOptions,
  ) =>
    updateArtifacts((current) => ({ ...current, estimates: list }), options);

  const requirementWithTarget = artifacts.non_functional_requirements.some(
    (nfr) => nfrHasNumericTarget(nfr),
  );
  const phase2Unlocked = (workbench.session?.unlocked_phase ?? 1) >= 2;
  const phase1Gate = workbench.session?.gates.phase_1;
  const phase2Blocker =
    phase1Gate?.issues[0] !== undefined
      ? gateMessage(phase1Gate.issues[0].code, phase1Gate.issues[0].message)
      : "Complete the Phase 1 gate to continue.";

  function addRequirement(afterId: string | null = null): void {
    const id = newRequirementId(artifacts);
    setRequirements(insertAfter(artifacts.functional_requirements, afterId, blankRequirement(id)));
    setActiveRequirementId(id);
    setFocusTarget(`fr-text-${id}`);
  }

  function addNfr(afterId: string | null = null): void {
    const id = newNfrId(artifacts);
    setNfrs(insertAfter(artifacts.non_functional_requirements, afterId, blankNfr(id)));
    setActiveNfrId(id);
    setFocusTarget(`nfr-text-${id}`);
  }

  function cyclePriority(requirement: FunctionalRequirement): void {
    const index = PRIORITY_ORDER.indexOf(requirement.priority);
    const next = PRIORITY_ORDER[(index + 1) % PRIORITY_ORDER.length] ?? "P0";
    updateRequirement(requirement.id, { priority: next });
  }

  function addAssumption(afterId: string | null = null): void {
    const id = newAssumptionId(artifacts);
    setAssumptions(insertAfter(artifacts.assumptions, afterId, blankAssumption(id)));
    setActiveAssumptionId(id);
    setFocusTarget(`asm-text-${id}`);
  }

  function addEstimate(afterId: string | null = null): void {
    const id = newEstimateId(artifacts);
    setEstimates(insertAfter(artifacts.estimates, afterId, blankEstimate(id)));
    setActiveEstimateId(id);
    setEstimateTab("estimate");
    setFocusTarget(`est-text-${id}`);
  }

  function updateRequirement(
    id: string,
    patch: Partial<FunctionalRequirement>,
    options?: SaveScheduleOptions,
  ): void {
    setRequirements(
      artifacts.functional_requirements.map((item) =>
        item.id === id ? { ...item, ...patch } : item,
      ),
      options,
    );
  }

  function updateNfr(
    id: string,
    patch: Partial<NonFunctionalRequirement>,
    options?: SaveScheduleOptions,
  ): void {
    setNfrs(
      artifacts.non_functional_requirements.map((item) =>
        item.id === id ? { ...item, ...patch } : item,
      ),
      options,
    );
  }

  function removeRequirement(id: string): void {
    const remaining = artifacts.functional_requirements.filter(
      (item) => item.id !== id,
    );
    setRequirements(remaining);
    if (activeRequirementId === id) {
      setActiveRequirementId(remaining[0]?.id);
    }
  }

  function removeNfr(id: string): void {
    const remaining = artifacts.non_functional_requirements.filter(
      (item) => item.id !== id,
    );
    setNfrs(remaining);
    if (activeNfrId === id) {
      setActiveNfrId(remaining[0]?.id);
    }
  }

  function removeAssumption(id: string): void {
    const remaining = artifacts.assumptions.filter((item) => item.id !== id);
    setAssumptions(remaining);
    if (activeAssumptionId === id) {
      setActiveAssumptionId(remaining[0]?.id);
    }
  }

  function removeEstimate(id: string): void {
    const remaining = artifacts.estimates.filter((item) => item.id !== id);
    setEstimates(remaining);
    if (activeEstimateId === id) {
      setActiveEstimateId(remaining[0]?.id);
    }
  }

  function updateAssumption(
    id: string,
    text: string,
    options?: SaveScheduleOptions,
  ): void {
    setAssumptions(
      artifacts.assumptions.map((item) => (item.id === id ? { ...item, text } : item)),
      options,
    );
  }

  function updateEstimate(
    id: string,
    patch: Partial<SnapshotArtifacts["estimates"][number]>,
    options?: SaveScheduleOptions,
  ): void {
    setEstimates(
      artifacts.estimates.map((item) => (item.id === id ? { ...item, ...patch } : item)),
      options,
    );
  }

  function enterToAdd(
    event: KeyboardEvent<HTMLTextAreaElement>,
    add: (afterId: string) => void,
    id: string,
  ): void {
    if (event.key === "Enter") {
      event.preventDefault();
      add(id);
    }
  }

  return (
    <div className="flex flex-col">
      <ProblemBrief problem={workbench.problem} />

      <div className="flex flex-col gap-5 p-4">
        <ClarificationPanel
          clarifications={workbench.clarifications}
          budget={workbench.budget}
          asking={workbench.askingClarification}
          error={workbench.clarificationError}
          onAsk={workbench.ask}
          onRetry={workbench.retryClarification}
        />

        <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
          <SectionHeader
            title="Functional requirements"
            badge={
              <CountPill>
                {artifacts.functional_requirements.length} recorded
              </CountPill>
            }
          />
          {artifacts.functional_requirements.length === 0 ? (
            <Text variant="body-sm" className="text-on-surface-variant">
              No functional requirements captured yet. The gate needs at least two.
            </Text>
          ) : (
            <ul className="flex flex-col gap-1.5">
              {artifacts.functional_requirements.map((requirement, index) =>
                activeRequirementId === requirement.id ? (
                  <li
                    key={requirement.id}
                    className="flex flex-col gap-2 rounded-xl border border-primary/50 bg-surface-container-lowest p-3 shadow-sm"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="inline-flex items-center rounded-md border border-outline-variant bg-surface-container p-0.5 font-mono text-mono-xs">
                        {PRIORITY_ORDER.map((priority) => (
                          <button
                            key={priority}
                            type="button"
                            aria-pressed={requirement.priority === priority}
                            onClick={() =>
                              updateRequirement(requirement.id, { priority })
                            }
                            className={cn(
                              "rounded-sm px-2 py-0.5 font-medium motion-state",
                              requirement.priority === priority
                                ? "bg-primary text-on-primary shadow-sm"
                                : "text-on-surface-variant hover:text-on-surface",
                            )}
                          >
                            {priority}
                          </button>
                        ))}
                      </div>
                      <div className="flex items-center gap-2">
                        <RemoveButton
                          label={`Remove functional requirement ${index + 1}`}
                          onClick={() => removeRequirement(requirement.id)}
                        />
                        <button
                          type="button"
                          onClick={() => {
                            commitDrafts();
                            setActiveRequirementId(null);
                          }}
                          className="font-mono text-mono-sm font-semibold text-primary motion-state hover:underline"
                        >
                          Done &gt;
                        </button>
                      </div>
                    </div>
                    <div className="flex flex-col gap-1 rounded-sm border border-primary bg-surface-container-low p-1.5">
                      <div className="flex items-center justify-between px-0.5">
                        <span className="font-mono text-mono-xs uppercase tracking-wide text-primary">
                          Requirement
                        </span>
                        <span className="font-mono text-mono-xs text-on-surface-variant">
                          FR{index + 1}
                        </span>
                      </div>
                      <TextAreaField
                        id={`fr-text-${requirement.id}`}
                        label={`Functional requirement ${index + 1}`}
                        hideLabel
                        rows={1}
                        value={requirement.text}
                        onValueChange={(text) =>
                          updateRequirement(requirement.id, { text }, {
                            commit: false,
                          })
                        }
                        onKeyDown={(event) =>
                          enterToAdd(
                            event,
                            (afterId) => addRequirement(afterId),
                            requirement.id,
                          )
                        }
                        placeholder="What must a user or client be able to do?"
                      />
                    </div>
                  </li>
                ) : (
                  <li
                    key={requirement.id}
                    className="flex items-stretch gap-1.5 rounded-lg border border-outline-variant bg-surface-container-low/60 pl-2 motion-state hover:border-primary"
                  >
                    <span className="flex items-center">
                      <PriorityButton
                        priority={requirement.priority}
                        onCycle={() => cyclePriority(requirement)}
                      />
                    </span>
                    <button
                      type="button"
                      aria-label={`Edit functional requirement ${index + 1}`}
                      onClick={() => {
                        commitDrafts();
                        setActiveRequirementId(requirement.id);
                      }}
                      className="flex min-w-0 flex-1 items-center justify-between gap-2 py-2 pr-2 text-left font-body text-body-sm motion-state focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-primary"
                    >
                      <span className="truncate text-on-surface">
                        {requirement.text.trim() || "Untitled requirement"}
                      </span>
                      <span
                        className="shrink-0 font-mono text-mono-sm text-primary"
                        aria-hidden="true"
                      >
                        ▸
                      </span>
                    </button>
                  </li>
                ),
              )}
            </ul>
          )}
          <AddButton size="sm" className="self-start" onClick={() => addRequirement()}>
            Add requirement
          </AddButton>
        </section>

        <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
          <SectionHeader
            title="NFR targets & math"
            badge={
              <Badge
                tone={requirementWithTarget ? "success" : "neutral"}
                dot
                mono
              >
                {requirementWithTarget ? "Numeric target" : "No numeric target"}
              </Badge>
            }
          />
          {phase1Gate?.passed ? null : (
            <Text variant="body-sm" className="text-on-surface-variant">
              Write a number in the NFR text, or set a structured threshold, to
              satisfy the Phase 1 gate.
            </Text>
          )}
          {artifacts.non_functional_requirements.length === 0 ? (
            <Text variant="body-sm" className="text-on-surface-variant">
              No non-functional targets captured yet.
            </Text>
          ) : (
            <ul className="flex flex-col gap-1.5">
              {artifacts.non_functional_requirements.map((nfr, index) =>
                activeNfrId === nfr.id ? (
                  <li
                    key={nfr.id}
                    className="flex flex-col gap-2 rounded-lg border border-outline-variant bg-surface-container-lowest p-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-body text-body-sm font-medium text-on-surface">
                        Non-functional target
                      </span>
                      <div className="flex items-center gap-1.5">
                        {nfrHasNumericTarget(nfr) ? (
                          <Badge tone="success" dot mono>
                            Recorded
                          </Badge>
                        ) : (
                          <Badge tone="neutral" dot mono>
                            No number
                          </Badge>
                        )}
                        <RemoveButton
                          label={`Remove non-functional requirement ${index + 1}`}
                          onClick={() => removeNfr(nfr.id)}
                        />
                        <button
                          type="button"
                          onClick={() => {
                            commitDrafts();
                            setActiveNfrId(null);
                          }}
                          className="font-mono text-mono-sm font-semibold text-primary motion-state hover:underline"
                        >
                          Done &gt;
                        </button>
                      </div>
                    </div>
                    <TextAreaField
                      id={`nfr-text-${nfr.id}`}
                      label={`Non-functional requirement ${index + 1}`}
                      hideLabel
                      rows={1}
                      value={nfr.text}
                      onValueChange={(text) =>
                        updateNfr(nfr.id, { text }, { commit: false })
                      }
                      onKeyDown={(event) =>
                        enterToAdd(event, (afterId) => addNfr(afterId), nfr.id)
                      }
                      placeholder="p99 read latency < 200 ms"
                    />
                    <div className="grid grid-cols-2 gap-1.5">
                      <TargetBox
                        label="Metric"
                        value={nfr.metric ?? ""}
                        onValueChange={(value) =>
                          updateNfr(nfr.id, { metric: value || null }, {
                            commit: false,
                          })
                        }
                        placeholder="p99 latency"
                      />
                      <TargetBox
                        label="Threshold"
                        value={nfr.threshold ?? ""}
                        onValueChange={(value) =>
                          updateNfr(nfr.id, { threshold: value || null }, {
                            commit: false,
                          })
                        }
                        placeholder="200"
                        highlight
                      />
                      <TargetBox
                        label="Unit"
                        value={nfr.unit ?? ""}
                        onValueChange={(value) =>
                          updateNfr(nfr.id, { unit: value || null }, {
                            commit: false,
                          })
                        }
                        placeholder="ms"
                      />
                      <TargetBox
                        label="Scope"
                        value={nfr.scope ?? ""}
                        onValueChange={(value) =>
                          updateNfr(nfr.id, { scope: value || null }, {
                            commit: false,
                          })
                        }
                        placeholder="reads"
                      />
                    </div>
                  </li>
                ) : (
                  <li key={nfr.id}>
                    <button
                      type="button"
                      aria-label={`Edit non-functional requirement ${index + 1}`}
                      onClick={() => {
                        commitDrafts();
                        setActiveNfrId(nfr.id);
                      }}
                      className="flex w-full items-center justify-between gap-2 rounded-lg border border-outline-variant bg-surface-container-low/60 px-2 py-2 text-left motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
                    >
                      <span className="min-w-0 flex-1 truncate font-body text-body-sm text-on-surface">
                        {nfr.text.trim() || "Untitled NFR"}
                      </span>
                      <span
                        className="shrink-0 font-mono text-mono-sm text-primary"
                        aria-hidden="true"
                      >
                        ▸
                      </span>
                    </button>
                  </li>
                ),
              )}
            </ul>
          )}
          <AddButton size="sm" className="self-start" onClick={() => addNfr()}>
            Add NFR
          </AddButton>
        </section>

        <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
          <SectionHeader
            title="Assumptions"
            badge={<CountPill>{artifacts.assumptions.length} recorded</CountPill>}
          />
          {artifacts.assumptions.length === 0 ? (
            <Text variant="body-sm" className="text-on-surface-variant">
              No assumptions captured yet.
            </Text>
          ) : (
            <ul className="flex flex-col gap-1.5">
              {artifacts.assumptions.map((assumption, index) =>
                activeAssumptionId === assumption.id ? (
                  <li
                    key={assumption.id}
                    className="flex flex-col gap-2 rounded-xl border border-primary/50 bg-surface-container-lowest p-3 shadow-sm"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-mono-xs uppercase tracking-wide text-primary">
                        Assumption
                      </span>
                      <div className="flex items-center gap-2">
                        <RemoveButton
                          label={`Remove assumption ${index + 1}`}
                          onClick={() => removeAssumption(assumption.id)}
                        />
                        <button
                          type="button"
                          onClick={() => {
                            commitDrafts();
                            setActiveAssumptionId(null);
                          }}
                          className="font-mono text-mono-sm font-semibold text-primary motion-state hover:underline"
                        >
                          Done &gt;
                        </button>
                      </div>
                    </div>
                    <TextAreaField
                      id={`asm-text-${assumption.id}`}
                      label={`Assumption ${index + 1}`}
                      hideLabel
                      rows={1}
                      value={assumption.text}
                      onValueChange={(text) =>
                        updateAssumption(assumption.id, text, { commit: false })
                      }
                      onKeyDown={(event) =>
                        enterToAdd(event, (afterId) => addAssumption(afterId), assumption.id)
                      }
                      placeholder="State an assumption where the brief is silent."
                    />
                  </li>
                ) : (
                  <li key={assumption.id}>
                    <button
                      type="button"
                      aria-label={`Edit assumption ${index + 1}`}
                      onClick={() => {
                        commitDrafts();
                        setActiveAssumptionId(assumption.id);
                      }}
                      className="flex w-full items-center justify-between gap-2 rounded-lg border border-outline-variant bg-surface-container-low/60 px-2 py-2 text-left motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
                    >
                      <span className="truncate font-body text-body-sm text-on-surface">
                        {assumption.text.trim() || "Untitled assumption"}
                      </span>
                      <span
                        className="shrink-0 font-mono text-mono-sm text-primary"
                        aria-hidden="true"
                      >
                        ▸
                      </span>
                    </button>
                  </li>
                ),
              )}
            </ul>
          )}
          <AddButton size="sm" className="self-start" onClick={() => addAssumption()}>
            Add assumption
          </AddButton>
        </section>

        <section className="flex flex-col gap-2">
          <SectionHeader
            title="Capacity estimates"
            badge={<CountPill>{artifacts.estimates.length} recorded</CountPill>}
          />
          {artifacts.estimates.length === 0 ? (
            <Text variant="body-sm" className="text-on-surface-variant">
              Estimates are optional. Record the math when it changes a design decision.
            </Text>
          ) : (
            <ul className="flex flex-col gap-1.5">
              {artifacts.estimates.map((estimate, index) =>
                activeEstimateId === estimate.id ? (
                  <li
                    key={estimate.id}
                    className="flex flex-col gap-2 rounded-xl border border-primary/50 bg-surface-container-lowest p-3 shadow-sm"
                  >
                    <div className="flex items-center justify-between gap-2 border-b border-outline-variant pb-2">
                      <div
                        role="group"
                        aria-label="Capacity estimate tabs"
                        className="inline-flex rounded-sm border border-outline-variant bg-surface-container-low p-0.5 font-mono text-mono-xs"
                      >
                        {(["estimate", "math"] as const).map((tab) => (
                          <button
                            key={tab}
                            type="button"
                            aria-pressed={estimateTab === tab}
                            onClick={() => setEstimateTab(tab)}
                            className={cn(
                              "rounded-sm px-2 py-0.5 font-medium motion-state",
                              estimateTab === tab
                                ? "bg-surface-container-lowest text-on-surface shadow-sm"
                                : "text-on-surface-variant hover:text-on-surface",
                            )}
                          >
                            {tab === "estimate" ? "Estimate" : "Math"}
                          </button>
                        ))}
                      </div>
                      <div className="flex items-center gap-2">
                        <RemoveButton
                          label={`Remove estimate ${index + 1}`}
                          onClick={() => removeEstimate(estimate.id)}
                        />
                        <button
                          type="button"
                          onClick={() => {
                            commitDrafts();
                            setActiveEstimateId(null);
                          }}
                          className="font-mono text-mono-sm font-semibold text-primary motion-state hover:underline"
                        >
                          Done &gt;
                        </button>
                      </div>
                    </div>
                    {estimateTab === "estimate" ? (
                      <div className="flex flex-col gap-1">
                        <span className="font-mono text-mono-xs uppercase tracking-wide text-primary">
                          Estimate
                        </span>
                        <TextAreaField
                          id={`est-text-${estimate.id}`}
                          label={`Estimate ${index + 1}`}
                          hideLabel
                          rows={1}
                          value={estimate.text}
                          onValueChange={(text) =>
                            updateEstimate(estimate.id, { text }, {
                              commit: false,
                            })
                          }
                          onKeyDown={(event) =>
                            enterToAdd(
                              event,
                              (afterId) => addEstimate(afterId),
                              estimate.id,
                            )
                          }
                          placeholder="QPS, storage, bandwidth…"
                        />
                      </div>
                    ) : (
                      <div className="flex flex-col gap-2">
                        <TextAreaField
                          label="Calculation"
                          value={estimate.calculation ?? ""}
                          onValueChange={(value) =>
                            updateEstimate(
                              estimate.id,
                              { calculation: value || null },
                              { commit: false },
                            )
                          }
                          rows={2}
                        />
                        <TextAreaField
                          label="Implication"
                          value={estimate.implication ?? ""}
                          onValueChange={(value) =>
                            updateEstimate(
                              estimate.id,
                              { implication: value || null },
                              { commit: false },
                            )
                          }
                          rows={2}
                        />
                      </div>
                    )}
                  </li>
                ) : (
                  <li key={estimate.id}>
                    <button
                      type="button"
                      aria-label={`Edit estimate ${index + 1}`}
                      onClick={() => {
                        commitDrafts();
                        setActiveEstimateId(estimate.id);
                        setEstimateTab("estimate");
                      }}
                      className="flex w-full items-center justify-between gap-2 rounded-lg border border-outline-variant bg-surface-container-low/60 px-2 py-2 text-left motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
                    >
                      <span className="flex min-w-0 items-center gap-2">
                        <span className="truncate font-body text-body-sm text-on-surface">
                          {estimate.text.trim() || "Untitled estimate"}
                        </span>
                        {estimate.calculation ? (
                          <span className="shrink-0 font-mono text-mono-xs text-on-surface-variant">
                            Math
                          </span>
                        ) : null}
                      </span>
                      <span
                        className="shrink-0 font-mono text-mono-sm text-primary"
                        aria-hidden="true"
                      >
                        ▸
                      </span>
                    </button>
                  </li>
                ),
              )}
            </ul>
          )}
          <AddButton size="sm" className="self-start" onClick={() => addEstimate()}>
            Add estimate
          </AddButton>
        </section>

        {phase2Unlocked ? null : (
          <section className="flex flex-col gap-2 border-t border-outline-variant pt-4">
            <SectionHeader title="Next phase" />
            <p className="font-body text-body-sm text-on-surface-variant">
              Phase 2 · Core Entities &amp; API. Define the system&rsquo;s nouns
              and the contracts clients use.
            </p>
            <p className="font-body text-body-sm text-on-surface-variant">
              {phase2Blocker}
            </p>
            <Button
              className="self-start"
              disabled
              onClick={() => void workbench.changePhase(2)}
            >
              Continue to Phase 2 · Entities &amp; API
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M5 12h14M14 7l5 5-5 5"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </Button>
          </section>
        )}
      </div>
    </div>
  );
}
