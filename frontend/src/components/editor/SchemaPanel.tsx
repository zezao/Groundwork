import { useEffect, useState, type KeyboardEvent, type ReactNode } from "react";

import type { ApiInterfaceType, ApiOperation, Entity } from "../../contracts";
import {
  blankApiOperation,
  blankEntity,
  newApiId,
  newDataFlowStepId,
  newEntityId,
} from "../../lib/artifacts";
import { cn } from "../../lib/cn";
import { gateMessage } from "../../lib/graph";
import type { SaveScheduleOptions, Workbench } from "../../lib/useWorkbench";
import { CountPill } from "../Badge";
import { AddButton, Button } from "../Button";
import { Text } from "../Text";
import { Combobox } from "./Combobox";
import { TextAreaField, TextField } from "./Fields";

const INTERFACE_OPTIONS: Array<{ value: ApiInterfaceType; label: string }> = [
  { value: "rest", label: "REST/HTTP" },
  { value: "graphql", label: "GraphQL" },
  { value: "grpc", label: "RPC/gRPC" },
  { value: "websocket", label: "WebSocket" },
  { value: "sse", label: "SSE" },
  { value: "custom", label: "Custom" },
];

const METHOD_OPTIONS = ["GET", "POST", "PUT", "PATCH", "DELETE"].map((method) => ({
  value: method,
  label: method,
}));

const METHOD_TONE: Record<string, string> = {
  GET: "bg-info-container text-on-info-container",
  POST: "bg-success-container text-on-success-container",
  PUT: "bg-warning-container text-on-warning-container",
  PATCH: "bg-warning-container text-on-warning-container",
  DELETE: "bg-error-container text-on-error-container",
};

const METHOD_DESCRIPTION: Record<string, string> = {
  GET: "Read",
  POST: "Create",
  PUT: "Replace",
  PATCH: "Update",
  DELETE: "Delete",
};

function methodTone(method: string | null): string {
  return METHOD_TONE[method ?? ""] ?? "bg-surface-container text-on-surface-variant";
}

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

function SectionHeader({ title, badge }: { title: string; badge?: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <Text as="h2" variant="label-md" className="uppercase tracking-wide text-on-surface-variant">
        {title}
      </Text>
      {badge}
    </div>
  );
}

function FieldBox({
  label,
  required = false,
  children,
  highlight = false,
}: {
  label: string;
  required?: boolean;
  children: ReactNode;
  highlight?: boolean;
}) {
  return (
    <div
      className={cn(
        "flex flex-col gap-1 rounded-sm border bg-surface-container-low p-1.5",
        highlight ? "border-primary" : "border-outline-variant",
      )}
    >
      <div className="flex items-center justify-between px-0.5">
        <span
          className={cn(
            "font-mono text-mono-xs uppercase tracking-wide",
            highlight ? "text-primary" : "text-on-surface-variant",
          )}
        >
          {label}
        </span>
        {required ? (
          <span className="font-mono text-mono-xs text-on-surface-variant">Required</span>
        ) : null}
      </div>
      {children}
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

function useFocusTarget(): (id: string) => void {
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
  return setTarget;
}

export interface SchemaPanelProps {
  workbench: Workbench;
}

/** Phase 2 — Core Entities & API/interface editors (spec §4, §6.8). */
export function SchemaPanel({ workbench }: SchemaPanelProps) {
  const { artifacts, updateArtifacts } = workbench;
  const setFocusTarget = useFocusTarget();
  // Rows start collapsed on load; a row opens only on an explicit click or
  // when the candidate adds a new one. Auto-opening the first row would
  // reopen entries the candidate had deliberately closed before a reload.
  const [activeEntityId, setActiveEntityId] = useState<string | null>(null);
  const [activeOperationId, setActiveOperationId] = useState<string | null>(null);
  const [entityTab, setEntityTab] = useState<"schema" | "details">("schema");
  const [apiTab, setApiTab] = useState<"contract" | "guarantees">("contract");
  const [activeStepId, setActiveStepId] = useState<string | null>(null);

  /*
   * Collapsing or switching away from an open row is the explicit commit
   * gesture for its draft: persist immediately instead of waiting for the
   * idle window (spec §5.2).
   */
  function commitDrafts(): void {
    void workbench.flushSave();
  }

  const setEntities = (
    list: Entity[],
    options?: SaveScheduleOptions,
  ) =>
    updateArtifacts((current) => ({ ...current, entities: list }), options);
  const setOperations = (
    list: ApiOperation[],
    options?: SaveScheduleOptions,
  ) =>
    updateArtifacts((current) => ({ ...current, api_operations: list }), options);

  function addEntity(afterId: string | null = null): void {
    const id = newEntityId(artifacts);
    setEntities(insertAfter(artifacts.entities, afterId, blankEntity(id)));
    setActiveEntityId(id);
    setEntityTab("schema");
    setFocusTarget(`entity-name-${id}`);
  }

  function addOperation(afterId: string | null = null): void {
    const id = newApiId(artifacts);
    setOperations(insertAfter(artifacts.api_operations, afterId, blankApiOperation(id)));
    setActiveOperationId(id);
    setApiTab("contract");
    setFocusTarget(`api-path-${id}`);
  }

  function updateEntity(
    id: string,
    patch: Partial<Entity>,
    options?: SaveScheduleOptions,
  ): void {
    setEntities(
      artifacts.entities.map((entity) => (entity.id === id ? { ...entity, ...patch } : entity)),
      options,
    );
  }

  function updateOperation(
    id: string,
    patch: Partial<ApiOperation>,
    options?: SaveScheduleOptions,
  ): void {
    setOperations(
      artifacts.api_operations.map((operation) =>
        operation.id === id ? { ...operation, ...patch } : operation,
      ),
      options,
    );
  }

  function removeEntity(id: string): void {
    const remaining = artifacts.entities.filter((entity) => entity.id !== id);
    setEntities(remaining);
    if (activeEntityId === id) {
      setActiveEntityId(remaining[0]?.id ?? null);
    }
  }

  function removeOperation(id: string): void {
    const remaining = artifacts.api_operations.filter(
      (operation) => operation.id !== id,
    );
    setOperations(remaining);
    if (activeOperationId === id) {
      setActiveOperationId(remaining[0]?.id ?? null);
    }
  }

  function updateStep(
    id: string,
    description: string,
    options?: SaveScheduleOptions,
  ): void {
    updateArtifacts(
      (current) => ({
        ...current,
        data_flow: {
          steps: (current.data_flow?.steps ?? []).map((step) =>
            step.id === id ? { ...step, description } : step,
          ),
        },
      }),
      options,
    );
  }

  function removeStep(id: string): void {
    const remaining = (artifacts.data_flow?.steps ?? []).filter(
      (step) => step.id !== id,
    );
    updateArtifacts((current) => ({
      ...current,
      data_flow: { steps: remaining },
    }));
    if (activeStepId === id) {
      setActiveStepId(remaining[0]?.id);
    }
  }

  function addStep(): void {
    const stepId = newDataFlowStepId(artifacts);
    updateArtifacts((current) => ({
      ...current,
      data_flow: {
        steps: [
          ...(current.data_flow?.steps ?? []),
          { id: stepId, description: "" },
        ],
      },
    }));
    setActiveStepId(stepId);
    setFocusTarget(`step-${stepId}`);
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

  const entityTargets = artifacts.entities.filter((entity) => entity.name.trim().length > 0);
  const phase3Unlocked = (workbench.session?.unlocked_phase ?? 1) >= 3;
  const phase2Gate = workbench.session?.gates.phase_2;
  const phase3Blocker =
    phase2Gate?.issues[0] !== undefined
      ? gateMessage(phase2Gate.issues[0].code, phase2Gate.issues[0].message)
      : "Complete the Phase 2 gate to continue.";

  function entitySummary(entity: Entity): string {
    const keys = entity.keys.length > 0 ? entity.keys.join(", ") : "No keys";
    const fieldCount = `${entity.fields.length} ${
      entity.fields.length === 1 ? "field" : "fields"
    }`;
    const relations =
      entity.relationships.length > 0
        ? entity.relationships
            .map((relationship) => {
              const target = artifacts.entities.find(
                (candidate) => candidate.id === relationship.target_entity_id,
              );
              return `${relationship.cardinality || "—"} ${
                target?.name ?? "unlinked"
              }`;
            })
            .join(", ")
        : "No relationships";
    return `${keys} · ${fieldCount} · ${relations}`;
  }

  function apiSummary(operation: ApiOperation): string {
    return operation.path_or_name.trim() || "Untitled operation";
  }

  function firstLinkedFrNumber(operation: ApiOperation): number | null {
    const firstId = operation.supports_requirement_ids?.[0];
    if (firstId === undefined) {
      return null;
    }
    const index = artifacts.functional_requirements.findIndex(
      (requirement) => requirement.id === firstId,
    );
    return index >= 0 ? index + 1 : null;
  }

  return (
    <div className="flex flex-col gap-5 p-4">
      <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
        <SectionHeader
          title="Entities"
          badge={<CountPill>{artifacts.entities.length} recorded</CountPill>}
        />
        {artifacts.entities.length === 0 ? (
          <Text variant="body-sm" className="text-on-surface-variant">
            No entities yet. The gate needs at least one with a name.
          </Text>
        ) : (
          <ul className="flex flex-col gap-1.5">
            {artifacts.entities.map((entity, index) =>
              activeEntityId === entity.id ? (
                <li
                  key={entity.id}
                  className="flex flex-col gap-2.5 rounded-xl border border-primary/50 bg-surface-container-lowest p-3 shadow-sm"
                >
                  <div className="flex items-center justify-between gap-2 border-b border-outline-variant pb-2">
                    <div
                      role="group"
                      aria-label="Entity composer tabs"
                      className="inline-flex rounded-sm border border-outline-variant bg-surface-container-low p-0.5 font-mono text-mono-xs"
                    >
                      {(["schema", "details"] as const).map((tab) => (
                        <button
                          key={tab}
                          type="button"
                          aria-pressed={entityTab === tab}
                          onClick={() => setEntityTab(tab)}
                          className={cn(
                            "rounded-sm px-2 py-0.5 font-medium motion-state",
                            entityTab === tab
                              ? "bg-surface-container-lowest text-on-surface shadow-sm"
                              : "text-on-surface-variant hover:text-on-surface",
                          )}
                        >
                          {tab === "schema" ? "Schema" : "Details"}
                        </button>
                      ))}
                    </div>
                    <div className="flex items-center gap-2">
                      <RemoveButton
                        label={`Remove entity ${index + 1}`}
                        onClick={() => removeEntity(entity.id)}
                      />
                      <button
                        type="button"
                        onClick={() => {
                          commitDrafts();
                          setActiveEntityId(null);
                        }}
                        className="font-mono text-mono-xs font-medium text-primary motion-state hover:underline"
                      >
                        Done &gt;
                      </button>
                    </div>
                  </div>

                  {entityTab === "schema" ? (
                    <div className="flex flex-col gap-2.5">
                      <div className="grid grid-cols-2 gap-1.5">
                        <FieldBox label="Entity name" highlight>
                          <TextField
                            id={`entity-name-${entity.id}`}
                            label={`Entity ${index + 1} name`}
                            hideLabel
                            value={entity.name}
                            onValueChange={(name) =>
                              updateEntity(entity.id, { name }, {
                                commit: false,
                              })
                            }
                            onKeyDown={(event) =>
                              enterToAdd(
                                event,
                                (afterId) => addEntity(afterId),
                                entity.id,
                              )
                            }
                            placeholder="Entity name (for example Link)"
                          />
                        </FieldBox>
                        <FieldBox label="Keys">
                          <TextField
                            label="Keys"
                            hideLabel
                            value={entity.keys.join(", ")}
                            onValueChange={(value) =>
                              updateEntity(
                                entity.id,
                                {
                                  keys: value
                                    .split(",")
                                    .map((key) => key.trim())
                                    .filter((key) => key.length > 0),
                                },
                                { commit: false },
                              )
                            }
                            placeholder="PK: entity_id"
                          />
                        </FieldBox>
                      </div>

                      <div className="flex flex-col gap-1">
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-mono-xs uppercase tracking-wide text-on-surface-variant">
                            Fields
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              updateEntity(entity.id, {
                                fields: [
                                  ...entity.fields,
                                  { name: "", type: "", nullable: false, constraints: [] },
                                ],
                              })
                            }
                            className="font-mono text-mono-xs font-medium text-primary motion-state hover:underline"
                          >
                            + Add field
                          </button>
                        </div>
                        {entity.fields.length === 0 ? (
                          <Text variant="body-sm" className="text-on-surface-variant">
                            No fields yet. Fields are optional at entry.
                          </Text>
                        ) : (
                          <ul className="flex flex-col gap-1 rounded-sm border border-outline-variant bg-surface-container-low p-1.5">
                            {entity.fields.map((field, fieldIndex) => (
                              <li key={fieldIndex} className="flex items-start gap-1">
                                <TextField
                                  label={`Field ${fieldIndex + 1} name`}
                                  hideLabel
                                  value={field.name}
                                  onValueChange={(name) =>
                                    updateEntity(
                                      entity.id,
                                      {
                                        fields: entity.fields.map(
                                          (entry, entryIndex) =>
                                            entryIndex === fieldIndex
                                              ? { ...entry, name }
                                              : entry,
                                        ),
                                      },
                                      { commit: false },
                                    )
                                  }
                                  placeholder="name"
                                  className="flex-1"
                                />
                                <TextField
                                  label={`Field ${fieldIndex + 1} type`}
                                  hideLabel
                                  value={field.type}
                                  onValueChange={(type) =>
                                    updateEntity(
                                      entity.id,
                                      {
                                        fields: entity.fields.map(
                                          (entry, entryIndex) =>
                                            entryIndex === fieldIndex
                                              ? { ...entry, type }
                                              : entry,
                                        ),
                                      },
                                      { commit: false },
                                    )
                                  }
                                  placeholder="type"
                                  className="w-24 shrink-0"
                                />
                                <RemoveButton
                                  label={`Remove field ${fieldIndex + 1}`}
                                  onClick={() =>
                                    updateEntity(entity.id, {
                                      fields: entity.fields.filter(
                                        (_, entryIndex) => entryIndex !== fieldIndex,
                                      ),
                                    })
                                  }
                                />
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>

                      <div className="flex flex-col gap-1">
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-mono-xs uppercase tracking-wide text-on-surface-variant">
                            Relationships
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              updateEntity(entity.id, {
                                relationships: [
                                  ...entity.relationships,
                                  { target_entity_id: "", cardinality: "", description: null },
                                ],
                              })
                            }
                            className="font-mono text-mono-xs font-medium text-primary motion-state hover:underline"
                          >
                            + Add relationship
                          </button>
                        </div>
                        {entity.relationships.length === 0 ? (
                          <Text variant="body-sm" className="text-on-surface-variant">
                            No relationships yet.
                          </Text>
                        ) : (
                          <div className="flex flex-col gap-1 rounded-sm border border-outline-variant bg-surface-container-low p-1.5">
                            {entity.relationships.map((relationship, relationshipIndex) => (
                              <div
                                key={relationshipIndex}
                                className="flex items-start gap-1"
                              >
                                <Combobox
                                  label={`Relationship ${relationshipIndex + 1} target`}
                                  hideLabel
                                  value={relationship.target_entity_id}
                                  onValueChange={(target) =>
                                    updateEntity(entity.id, {
                                      relationships: entity.relationships.map(
                                        (entry, entryIndex) =>
                                          entryIndex === relationshipIndex
                                            ? { ...entry, target_entity_id: target }
                                            : entry,
                                      ),
                                    })
                                  }
                                  placeholder="Target entity"
                                  options={[
                                    { value: "", label: "Target entity" },
                                    ...entityTargets
                                      .filter((target) => target.id !== entity.id)
                                      .map((target) => ({
                                        value: target.id,
                                        label: target.name,
                                      })),
                                  ]}
                                  className="flex-1"
                                />
                                <TextField
                                  label={`Relationship ${relationshipIndex + 1} cardinality`}
                                  hideLabel
                                  value={relationship.cardinality}
                                  onValueChange={(cardinality) =>
                                    updateEntity(
                                      entity.id,
                                      {
                                        relationships: entity.relationships.map(
                                          (entry, entryIndex) =>
                                            entryIndex === relationshipIndex
                                              ? { ...entry, cardinality }
                                              : entry,
                                        ),
                                      },
                                      { commit: false },
                                    )
                                  }
                                  placeholder="1:N"
                                  className="w-24 shrink-0"
                                />
                                <RemoveButton
                                  label={`Remove relationship ${relationshipIndex + 1}`}
                                  onClick={() =>
                                    updateEntity(entity.id, {
                                      relationships: entity.relationships.filter(
                                        (_, entryIndex) => entryIndex !== relationshipIndex,
                                      ),
                                    })
                                  }
                                />
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  ) : (
                    <div className="flex flex-col gap-2">
                      <FieldBox label="Purpose">
                        <TextAreaField
                          label="Purpose"
                          hideLabel
                          value={entity.purpose ?? ""}
                          onValueChange={(value) =>
                            updateEntity(
                              entity.id,
                              { purpose: value || null },
                              { commit: false },
                            )
                          }
                          rows={2}
                        />
                      </FieldBox>
                      <FieldBox label="Lifecycle notes">
                        <TextAreaField
                          label="Lifecycle notes"
                          hideLabel
                          value={entity.lifecycle_notes ?? ""}
                          onValueChange={(value) =>
                            updateEntity(
                              entity.id,
                              { lifecycle_notes: value || null },
                              { commit: false },
                            )
                          }
                          rows={2}
                        />
                      </FieldBox>
                    </div>
                  )}
                </li>
              ) : (
                <li key={entity.id}>
                  <button
                    type="button"
                    aria-label={`Edit entity ${index + 1}`}
                    onClick={() => {
                      commitDrafts();
                      setActiveEntityId(entity.id);
                      setEntityTab("schema");
                    }}
                    className="flex w-full items-center justify-between gap-2 rounded-lg border border-outline-variant bg-surface-container-low/60 px-2 py-2 text-left motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
                  >
                    <span className="flex min-w-0 items-center gap-2">
                      <span className="shrink-0 font-mono text-mono-sm font-semibold text-on-surface">
                        {entity.name.trim() || "Untitled entity"}
                      </span>
                      <span className="truncate font-mono text-mono-xs text-on-surface-variant">
                        {entitySummary(entity)}
                      </span>
                    </span>
                    <span className="shrink-0 font-mono text-mono-sm text-primary">▸</span>
                  </button>
                </li>
              ),
            )}
          </ul>
        )}
        <AddButton size="sm" className="self-start" onClick={() => addEntity()}>
          Add entity
        </AddButton>
      </section>

      <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
        <SectionHeader
          title="API contracts"
          badge={<CountPill>{artifacts.api_operations.length} recorded</CountPill>}
        />
        {artifacts.api_operations.length === 0 ? (
          <Text variant="body-sm" className="text-on-surface-variant">
            No API operations yet. The gate needs at least one path or operation name.
          </Text>
        ) : (
          <ul className="flex flex-col gap-1.5">
            {artifacts.api_operations.map((operation, index) =>
              activeOperationId === operation.id ? (
                <li
                  key={operation.id}
                  className="flex flex-col gap-2.5 rounded-xl border-2 border-primary/60 bg-surface-container-lowest p-3 shadow-sm"
                >
                  <div className="flex items-center justify-between gap-2 border-b border-outline-variant pb-2">
                    <div
                      role="group"
                      aria-label="API contract tabs"
                      className="inline-flex rounded-sm border border-outline-variant bg-surface-container-low p-0.5 font-mono text-mono-xs"
                    >
                      {(["contract", "guarantees"] as const).map((tab) => (
                        <button
                          key={tab}
                          type="button"
                          aria-pressed={apiTab === tab}
                          onClick={() => setApiTab(tab)}
                          className={cn(
                            "rounded-sm px-2 py-0.5 font-medium motion-state",
                            apiTab === tab
                              ? "bg-surface-container-lowest text-on-surface shadow-sm"
                              : "text-on-surface-variant hover:text-on-surface",
                          )}
                        >
                          {tab === "contract" ? "Contract" : "Guarantees"}
                        </button>
                      ))}
                    </div>
                    <div className="flex items-center gap-2">
                      <RemoveButton
                        label={`Remove operation ${index + 1}`}
                        onClick={() => removeOperation(operation.id)}
                      />
                      <button
                        type="button"
                        onClick={() => {
                          commitDrafts();
                          setActiveOperationId(null);
                        }}
                        className="font-mono text-mono-xs font-medium text-primary motion-state hover:underline"
                      >
                        Done &gt;
                      </button>
                    </div>
                  </div>

                  {apiTab === "contract" ? (
                    <div className="flex flex-col gap-2">
                      <div
                        role="group"
                        aria-label="API interface type"
                        className="inline-flex items-center self-start rounded-md border border-outline-variant bg-surface-container p-0.5 font-mono text-mono-xs"
                      >
                        {INTERFACE_OPTIONS.map((option) => {
                          const active = operation.interface_type === option.value;
                          return (
                            <button
                              key={option.value}
                              type="button"
                              aria-pressed={active}
                              onClick={() => {
                                const interfaceType = option.value;
                                updateOperation(operation.id, {
                                  interface_type: interfaceType,
                                  method:
                                    interfaceType === "rest"
                                      ? (operation.method ?? "GET")
                                      : null,
                                  custom_interface_type:
                                    interfaceType === "custom"
                                      ? (operation.custom_interface_type ?? "")
                                      : null,
                                });
                              }}
                              className={cn(
                                "rounded-sm px-1.5 py-0.5 font-medium motion-state",
                                active
                                  ? "bg-surface-container-lowest text-on-surface shadow-sm"
                                  : "text-on-surface-variant hover:text-on-surface",
                              )}
                            >
                              {option.label}
                            </button>
                          );
                        })}
                      </div>

                      {operation.interface_type === "custom" ? (
                        <TextField
                          label="Custom interface name"
                          value={operation.custom_interface_type ?? ""}
                          onValueChange={(value) =>
                            updateOperation(
                              operation.id,
                              { custom_interface_type: value },
                              { commit: false },
                            )
                          }
                          placeholder="Custom protocol or interface"
                        />
                      ) : null}

                      <FieldBox label="Endpoint" highlight required>
                        <div className="flex items-center gap-1.5">
                          {operation.interface_type === "rest" ? (
                            <Combobox
                              label={`HTTP method for operation ${index + 1}`}
                              hideLabel
                              variant="badge"
                              value={operation.method ?? "GET"}
                              onValueChange={(method) =>
                                updateOperation(operation.id, { method })
                              }
                              options={METHOD_OPTIONS.map((option) => ({
                                value: option.value,
                                label: option.value,
                                toneClass: methodTone(option.value),
                                triggerContent: option.value,
                                content: (
                                  <span
                                    className={cn(
                                      "rounded-sm px-1.5 py-0.5 font-mono text-mono-xs font-medium",
                                      methodTone(option.value),
                                    )}
                                  >
                                    {option.value}
                                  </span>
                                ),
                                meta: (
                                  <span className="font-mono text-mono-xs text-on-surface-variant">
                                    {METHOD_DESCRIPTION[option.value]}
                                  </span>
                                ),
                              }))}
                              className="shrink-0"
                            />
                          ) : null}
                          <TextField
                            id={`api-path-${operation.id}`}
                            label={
                              operation.interface_type === "rest"
                                ? `Path for operation ${index + 1}`
                                : `Operation name for operation ${index + 1}`
                            }
                            hideLabel
                            value={operation.path_or_name}
                            onValueChange={(path) =>
                              updateOperation(
                                operation.id,
                                { path_or_name: path },
                                { commit: false },
                              )
                            }
                            onKeyDown={(event) =>
                              enterToAdd(
                                event,
                                (afterId) => addOperation(afterId),
                                operation.id,
                              )
                            }
                            placeholder={
                              operation.interface_type === "rest"
                                ? "/v1/channels/{id}/messages"
                                : "operation name"
                            }
                            className="flex-1"
                          />
                        </div>
                      </FieldBox>

                      <div className="grid grid-cols-2 gap-1.5">
                        <FieldBox label="Request">
                          <TextAreaField
                            label="Request"
                            hideLabel
                            value={operation.request ?? ""}
                            onValueChange={(value) =>
                              updateOperation(
                                operation.id,
                                { request: value || null },
                                { commit: false },
                              )
                            }
                            rows={2}
                          />
                        </FieldBox>
                        <FieldBox label="Response">
                          <TextAreaField
                            label="Response"
                            hideLabel
                            value={operation.response ?? ""}
                            onValueChange={(value) =>
                              updateOperation(
                                operation.id,
                                { response: value || null },
                                { commit: false },
                              )
                            }
                            rows={2}
                          />
                        </FieldBox>
                      </div>

                      <div className="flex flex-wrap items-center gap-1">
                        <span className="mr-1 font-mono text-mono-xs text-on-surface-variant">
                          FRs:
                        </span>
                        {artifacts.functional_requirements.length === 0 ? (
                          <Text variant="body-sm" className="text-on-surface-variant">
                            Add a functional requirement to link one.
                          </Text>
                        ) : (
                          artifacts.functional_requirements.map(
                            (requirement, requirementIndex) => {
                              const selected = (
                                operation.supports_requirement_ids ?? []
                              ).includes(requirement.id);
                              return (
                                <button
                                  key={requirement.id}
                                  type="button"
                                  aria-pressed={selected}
                                  onClick={() => {
                                    const current =
                                      operation.supports_requirement_ids ?? [];
                                    const next = selected
                                      ? current.filter((id) => id !== requirement.id)
                                      : [...current, requirement.id];
                                    updateOperation(operation.id, {
                                      supports_requirement_ids: next,
                                    });
                                  }}
                                  className={cn(
                                    "rounded-sm px-1.5 py-0.5 font-mono text-mono-xs font-medium motion-state",
                                    selected
                                      ? "bg-primary text-on-primary"
                                      : "border border-outline-variant bg-surface-container-low text-on-surface-variant hover:border-primary",
                                  )}
                                >
                                  FR{requirementIndex + 1}
                                </button>
                              );
                            },
                          )
                        )}
                      </div>
                    </div>
                  ) : (
                    <div className="flex flex-col gap-2">
                      <FieldBox label="Purpose">
                        <TextAreaField
                          label="Purpose"
                          hideLabel
                          value={operation.purpose ?? ""}
                          onValueChange={(value) =>
                            updateOperation(
                              operation.id,
                              { purpose: value || null },
                              { commit: false },
                            )
                          }
                          rows={2}
                        />
                      </FieldBox>
                      <div className="grid grid-cols-2 gap-1.5">
                        {(
                          [
                            ["Auth", "auth"],
                            ["Idempotency", "idempotency"],
                            ["Error semantics", "error_semantics"],
                            ["Consistency", "consistency"],
                            ["Pagination", "pagination"],
                            ["Ordering", "ordering"],
                          ] as const
                        ).map(([label, key]) => (
                          <FieldBox key={key} label={label}>
                            <TextField
                              label={label}
                              hideLabel
                              value={operation[key] ?? ""}
                              onValueChange={(value) =>
                                updateOperation(
                                  operation.id,
                                  { [key]: value || null },
                                  { commit: false },
                                )
                              }
                            />
                          </FieldBox>
                        ))}
                      </div>
                    </div>
                  )}
                </li>
              ) : (
                <li key={operation.id}>
                  <button
                    type="button"
                    aria-label={`Edit operation ${index + 1}`}
                    onClick={() => {
                      commitDrafts();
                      setActiveOperationId(operation.id);
                      setApiTab("contract");
                    }}
                    className="flex w-full items-center justify-between gap-2 rounded-lg border border-outline-variant bg-surface-container-low/60 px-2 py-2 text-left motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
                  >
                    <span className="flex min-w-0 items-center gap-1.5">
                      <span
                        className={cn(
                          "shrink-0 rounded-sm px-1.5 py-0.5 font-mono text-mono-xs font-medium",
                          operation.interface_type === "rest"
                            ? methodTone(operation.method)
                            : "bg-surface-container text-on-surface-variant",
                        )}
                      >
                        {operation.interface_type === "rest"
                          ? (operation.method ?? "GET")
                          : operation.interface_type.toUpperCase()}
                      </span>
                      <span className="truncate font-mono text-mono-sm text-on-surface">
                        {apiSummary(operation)}
                      </span>
                      {firstLinkedFrNumber(operation) !== null ? (
                        <span className="shrink-0 rounded-sm bg-primary/10 px-1.5 py-0.5 font-mono text-mono-xs font-medium text-primary">
                          FR{firstLinkedFrNumber(operation)}
                        </span>
                      ) : null}
                    </span>
                    <span className="shrink-0 font-mono text-mono-sm text-primary">▸</span>
                  </button>
                </li>
              ),
            )}
          </ul>
        )}
        <AddButton size="sm" className="self-start" onClick={() => addOperation()}>
          Add operation
        </AddButton>
      </section>

      <section className="flex flex-col gap-2">
        <SectionHeader
          title="Data flow"
          badge={<CountPill>{artifacts.data_flow?.steps.length ?? 0} steps</CountPill>}
        />
        <Text variant="body-sm" className="text-on-surface-variant">
          Optional. Document a multi-step processing flow only when it matters.
        </Text>
        {artifacts.data_flow === null || artifacts.data_flow.steps.length === 0 ? null : (
          <ul className="flex flex-col gap-1.5">
            {artifacts.data_flow.steps.map((step, index) =>
              activeStepId === step.id ? (
                <li
                  key={step.id}
                  className="flex flex-col gap-2 rounded-xl border border-primary/50 bg-surface-container-lowest p-3 shadow-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-sm border border-outline-variant bg-surface-container px-1.5 py-0.5 font-mono text-mono-xs font-medium text-on-surface-variant">
                      Step {index + 1}
                    </span>
                    <div className="flex items-center gap-2">
                      <RemoveButton
                        label={`Remove data flow step ${index + 1}`}
                        onClick={() => removeStep(step.id)}
                      />
                      <button
                        type="button"
                        onClick={() => {
                          commitDrafts();
                          setActiveStepId(null);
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
                        Flow step
                      </span>
                      <span className="font-mono text-mono-xs text-on-surface-variant">
                        {index + 1} of {artifacts.data_flow?.steps.length ?? 0}
                      </span>
                    </div>
                    <TextField
                      id={`step-${step.id}`}
                      label={`Data flow step ${index + 1}`}
                      hideLabel
                      value={step.description}
                      onValueChange={(description) =>
                        updateStep(step.id, description, { commit: false })
                      }
                      placeholder="Describe one step."
                    />
                  </div>
                </li>
              ) : (
                <li key={step.id}>
                  <button
                    type="button"
                    aria-label={`Edit data flow step ${index + 1}`}
                    onClick={() => {
                      commitDrafts();
                      setActiveStepId(step.id);
                    }}
                    className="flex w-full items-center justify-between gap-2 rounded-lg border border-outline-variant bg-surface-container-low/60 px-2 py-2 text-left motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
                  >
                    <span className="flex min-w-0 items-center gap-1.5">
                      <span className="shrink-0 font-mono text-mono-xs font-medium text-on-surface-variant">
                        {index + 1}.
                      </span>
                      <span className="truncate font-body text-body-sm text-on-surface">
                        {step.description.trim() || "Untitled step"}
                      </span>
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
        <AddButton size="sm" className="self-start" onClick={addStep}>
          Add data flow step
        </AddButton>
      </section>

      {phase3Unlocked ? null : (
        <section className="flex flex-col gap-2 border-t border-outline-variant pt-4">
          <SectionHeader title="Next phase" />
          <p className="font-body text-body-sm text-on-surface-variant">
            Phase 3 · Architecture. Draw the high-level design on the canvas and
            refine it with Deep Dives.
          </p>
          <p className="font-body text-body-sm text-on-surface-variant">
            {phase3Blocker}
          </p>
          <Button
            className="self-start"
            disabled
            onClick={() => void workbench.changePhase(3)}
          >
            Continue to Phase 3 · Architecture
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
  );
}
