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
import type { FunctionalRequirement, NonFunctionalRequirement, SnapshotArtifacts } from "../../contracts";
import { gateMessage } from "../../lib/graph";
import type { Workbench } from "../../lib/useWorkbench";
import { Badge } from "../Badge";
import { Button } from "../Button";
import { Text } from "../Text";
import { ClarificationPanel } from "./ClarificationPanel";
import { Disclosure, SelectField, TextAreaField, TextField } from "./Fields";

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

  const setRequirements = (list: FunctionalRequirement[]) =>
    updateArtifacts((current) => ({ ...current, functional_requirements: list }));
  const setNfrs = (list: NonFunctionalRequirement[]) =>
    updateArtifacts((current) => ({ ...current, non_functional_requirements: list }));
  const setAssumptions = (list: SnapshotArtifacts["assumptions"]) =>
    updateArtifacts((current) => ({ ...current, assumptions: list }));
  const setEstimates = (list: SnapshotArtifacts["estimates"]) =>
    updateArtifacts((current) => ({ ...current, estimates: list }));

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
    setFocusTarget(`fr-text-${id}`);
  }

  function addNfr(afterId: string | null = null): void {
    const id = newNfrId(artifacts);
    setNfrs(insertAfter(artifacts.non_functional_requirements, afterId, blankNfr(id)));
    setFocusTarget(`nfr-text-${id}`);
  }

  function addAssumption(afterId: string | null = null): void {
    const id = newAssumptionId(artifacts);
    setAssumptions(insertAfter(artifacts.assumptions, afterId, blankAssumption(id)));
    setFocusTarget(`asm-text-${id}`);
  }

  function addEstimate(afterId: string | null = null): void {
    const id = newEstimateId(artifacts);
    setEstimates(insertAfter(artifacts.estimates, afterId, blankEstimate(id)));
    setFocusTarget(`est-text-${id}`);
  }

  function updateRequirement(id: string, patch: Partial<FunctionalRequirement>): void {
    setRequirements(
      artifacts.functional_requirements.map((item) =>
        item.id === id ? { ...item, ...patch } : item,
      ),
    );
  }

  function updateNfr(id: string, patch: Partial<NonFunctionalRequirement>): void {
    setNfrs(
      artifacts.non_functional_requirements.map((item) =>
        item.id === id ? { ...item, ...patch } : item,
      ),
    );
  }

  function updateAssumption(id: string, text: string): void {
    setAssumptions(
      artifacts.assumptions.map((item) => (item.id === id ? { ...item, text } : item)),
    );
  }

  function updateEstimate(id: string, patch: Partial<SnapshotArtifacts["estimates"][number]>): void {
    setEstimates(
      artifacts.estimates.map((item) => (item.id === id ? { ...item, ...patch } : item)),
    );
  }

  function enterToAdd(
    event: KeyboardEvent<HTMLInputElement>,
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
              <Badge tone="neutral">
                {artifacts.functional_requirements.length} recorded
              </Badge>
            }
          />
          {artifacts.functional_requirements.length === 0 ? (
            <Text variant="body-sm" className="text-on-surface-variant">
              No functional requirements captured yet. The gate needs at least two.
            </Text>
          ) : (
            <ul className="flex flex-col gap-2">
              {artifacts.functional_requirements.map((requirement, index) => (
                <li key={requirement.id} className="flex items-start gap-1.5">
                  <SelectField
                    label={`Priority for requirement ${index + 1}`}
                    hideLabel
                    value={requirement.priority}
                    onValueChange={(value) =>
                      updateRequirement(requirement.id, {
                        priority: value as FunctionalRequirement["priority"],
                      })
                    }
                    options={[
                      { value: "P0", label: "P0" },
                      { value: "P1", label: "P1" },
                      { value: "P2", label: "P2" },
                    ]}
                    className="w-16 shrink-0"
                  />
                  <TextField
                    id={`fr-text-${requirement.id}`}
                    label={`Functional requirement ${index + 1}`}
                    hideLabel
                    value={requirement.text}
                    onValueChange={(text) => updateRequirement(requirement.id, { text })}
                    onKeyDown={(event) =>
                      enterToAdd(event, (afterId) => addRequirement(afterId), requirement.id)
                    }
                    placeholder="What must a user or client be able to do?"
                  />
                  <RemoveButton
                    label={`Remove functional requirement ${index + 1}`}
                    onClick={() =>
                      setRequirements(
                        artifacts.functional_requirements.filter(
                          (item) => item.id !== requirement.id,
                        ),
                      )
                    }
                  />
                </li>
              ))}
            </ul>
          )}
          <Button variant="secondary" size="sm" className="self-start" onClick={() => addRequirement()}>
            Add requirement
          </Button>
        </section>

        <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
          <SectionHeader
            title="NFR targets & math"
            badge={
              requirementWithTarget ? (
                <Badge tone="success" dot>
                  Numeric target
                </Badge>
              ) : (
                <Badge tone="neutral">No numeric target</Badge>
              )
            }
          />
          <Text variant="body-sm" className="text-on-surface-variant">
            Write a number in the NFR text, or set a structured threshold, to
            satisfy the Phase 1 gate.
          </Text>
          {artifacts.non_functional_requirements.length === 0 ? (
            <Text variant="body-sm" className="text-on-surface-variant">
              No non-functional targets captured yet.
            </Text>
          ) : (
            <ul className="flex flex-col gap-3">
              {artifacts.non_functional_requirements.map((nfr, index) => (
                <li
                  key={nfr.id}
                  className="flex flex-col gap-2 rounded-md border border-outline-variant bg-surface-container-lowest p-2.5"
                >
                  <div className="flex items-start gap-1.5">
                    <TextField
                      id={`nfr-text-${nfr.id}`}
                      label={`Non-functional requirement ${index + 1}`}
                      hideLabel
                      value={nfr.text}
                      onValueChange={(text) => updateNfr(nfr.id, { text })}
                      onKeyDown={(event) =>
                        enterToAdd(event, (afterId) => addNfr(afterId), nfr.id)
                      }
                      placeholder="p99 read latency < 200 ms"
                    />
                    <RemoveButton
                      label={`Remove non-functional requirement ${index + 1}`}
                      onClick={() =>
                        setNfrs(
                          artifacts.non_functional_requirements.filter(
                            (item) => item.id !== nfr.id,
                          ),
                        )
                      }
                    />
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {nfrHasNumericTarget(nfr) ? (
                      <Badge tone="success" dot>
                        Numeric target recorded
                      </Badge>
                    ) : (
                      <Badge tone="neutral">No number yet</Badge>
                    )}
                  </div>
                  <Disclosure summary="Structured target" optional>
                    <div className="grid grid-cols-2 gap-2">
                      <TextField
                        label="Metric"
                        value={nfr.metric ?? ""}
                        onValueChange={(value) => updateNfr(nfr.id, { metric: value || null })}
                        placeholder="p99 latency"
                      />
                      <TextField
                        label="Threshold"
                        value={nfr.threshold ?? ""}
                        onValueChange={(value) =>
                          updateNfr(nfr.id, { threshold: value || null })
                        }
                        placeholder="200"
                        inputMode="decimal"
                      />
                      <TextField
                        label="Unit"
                        value={nfr.unit ?? ""}
                        onValueChange={(value) => updateNfr(nfr.id, { unit: value || null })}
                        placeholder="ms"
                      />
                      <TextField
                        label="Scope"
                        value={nfr.scope ?? ""}
                        onValueChange={(value) => updateNfr(nfr.id, { scope: value || null })}
                        placeholder="reads"
                      />
                    </div>
                  </Disclosure>
                </li>
              ))}
            </ul>
          )}
          <Button variant="secondary" size="sm" className="self-start" onClick={() => addNfr()}>
            Add NFR
          </Button>
        </section>

        <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
          <SectionHeader
            title="Assumptions"
            badge={<Badge tone="neutral">{artifacts.assumptions.length} recorded</Badge>}
          />
          {artifacts.assumptions.length === 0 ? (
            <Text variant="body-sm" className="text-on-surface-variant">
              No assumptions captured yet.
            </Text>
          ) : (
            <ul className="flex flex-col gap-2">
              {artifacts.assumptions.map((assumption, index) => (
                <li key={assumption.id} className="flex items-start gap-1.5">
                  <TextField
                    id={`asm-text-${assumption.id}`}
                    label={`Assumption ${index + 1}`}
                    hideLabel
                    value={assumption.text}
                    onValueChange={(text) => updateAssumption(assumption.id, text)}
                    onKeyDown={(event) =>
                      enterToAdd(event, (afterId) => addAssumption(afterId), assumption.id)
                    }
                    placeholder="State an assumption where the brief is silent."
                  />
                  <RemoveButton
                    label={`Remove assumption ${index + 1}`}
                    onClick={() =>
                      setAssumptions(
                        artifacts.assumptions.filter((item) => item.id !== assumption.id),
                      )
                    }
                  />
                </li>
              ))}
            </ul>
          )}
          <Button variant="secondary" size="sm" className="self-start" onClick={() => addAssumption()}>
            Add assumption
          </Button>
        </section>

        <section className="flex flex-col gap-2">
          <SectionHeader
            title="Capacity estimates"
            badge={<Badge tone="neutral">{artifacts.estimates.length} recorded</Badge>}
          />
          {artifacts.estimates.length === 0 ? (
            <Text variant="body-sm" className="text-on-surface-variant">
              Estimates are optional. Record the math when it changes a design decision.
            </Text>
          ) : (
            <ul className="flex flex-col gap-3">
              {artifacts.estimates.map((estimate, index) => (
                <li
                  key={estimate.id}
                  className="flex flex-col gap-2 rounded-md border border-outline-variant bg-surface-container-lowest p-2.5"
                >
                  <div className="flex items-start gap-1.5">
                    <TextField
                      id={`est-text-${estimate.id}`}
                      label={`Estimate ${index + 1}`}
                      hideLabel
                      value={estimate.text}
                      onValueChange={(text) => updateEstimate(estimate.id, { text })}
                      onKeyDown={(event) =>
                        enterToAdd(event, (afterId) => addEstimate(afterId), estimate.id)
                      }
                      placeholder="QPS, storage, bandwidth…"
                    />
                    <RemoveButton
                      label={`Remove estimate ${index + 1}`}
                      onClick={() =>
                        setEstimates(
                          artifacts.estimates.filter((item) => item.id !== estimate.id),
                        )
                      }
                    />
                  </div>
                  <Disclosure summary="Calculation and implication" optional>
                    <TextAreaField
                      label="Calculation"
                      value={estimate.calculation ?? ""}
                      onValueChange={(value) =>
                        updateEstimate(estimate.id, { calculation: value || null })
                      }
                      rows={2}
                    />
                    <TextAreaField
                      label="Implication"
                      value={estimate.implication ?? ""}
                      onValueChange={(value) =>
                        updateEstimate(estimate.id, { implication: value || null })
                      }
                      rows={2}
                    />
                  </Disclosure>
                </li>
              ))}
            </ul>
          )}
          <Button variant="secondary" size="sm" className="self-start" onClick={() => addEstimate()}>
            Add estimate
          </Button>
        </section>

        <section className="flex flex-col gap-2 border-t border-outline-variant pt-4">
          <SectionHeader title="Next phase" />
          <p className="font-body text-body-sm text-on-surface-variant">
            Phase 2 · Core Entities &amp; API. Define the system&rsquo;s nouns
            and the contracts clients use.
          </p>
          {phase2Unlocked ? null : (
            <p className="font-body text-body-sm text-on-surface-variant">
              {phase2Blocker}
            </p>
          )}
          <Button
            className="self-start"
            disabled={!phase2Unlocked || workbench.changingPhase}
            onClick={() => void workbench.changePhase(2)}
          >
            {workbench.changingPhase
              ? "Opening Phase 2…"
              : "Continue to Phase 2 · Entities & API"}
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
      </div>
    </div>
  );
}
