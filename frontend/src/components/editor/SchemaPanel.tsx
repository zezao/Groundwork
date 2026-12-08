import { useEffect, useState, type KeyboardEvent, type ReactNode } from "react";

import type { ApiInterfaceType, ApiOperation, Entity } from "../../contracts";
import {
  blankApiOperation,
  blankEntity,
  newApiId,
  newDataFlowStepId,
  newEntityId,
} from "../../lib/artifacts";
import { gateMessage } from "../../lib/graph";
import type { Workbench } from "../../lib/useWorkbench";
import { Badge } from "../Badge";
import { Button } from "../Button";
import { Text } from "../Text";
import { Disclosure, SelectField, TextAreaField, TextField } from "./Fields";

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

/** Phase 2 — Core Entities &amp; API/interface editors (spec §4, §6.8). */
export function SchemaPanel({ workbench }: SchemaPanelProps) {
  const { artifacts, updateArtifacts } = workbench;
  const setFocusTarget = useFocusTarget();

  const setEntities = (list: Entity[]) =>
    updateArtifacts((current) => ({ ...current, entities: list }));
  const setOperations = (list: ApiOperation[]) =>
    updateArtifacts((current) => ({ ...current, api_operations: list }));

  function addEntity(afterId: string | null = null): void {
    const id = newEntityId(artifacts);
    setEntities(insertAfter(artifacts.entities, afterId, blankEntity(id)));
    setFocusTarget(`entity-name-${id}`);
  }

  function addOperation(afterId: string | null = null): void {
    const id = newApiId(artifacts);
    setOperations(insertAfter(artifacts.api_operations, afterId, blankApiOperation(id)));
    setFocusTarget(`api-path-${id}`);
  }

  function updateEntity(id: string, patch: Partial<Entity>): void {
    setEntities(
      artifacts.entities.map((entity) => (entity.id === id ? { ...entity, ...patch } : entity)),
    );
  }

  function updateOperation(id: string, patch: Partial<ApiOperation>): void {
    setOperations(
      artifacts.api_operations.map((operation) =>
        operation.id === id ? { ...operation, ...patch } : operation,
      ),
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

  const entityTargets = artifacts.entities.filter((entity) => entity.name.trim().length > 0);
  const phase3Unlocked = (workbench.session?.unlocked_phase ?? 1) >= 3;
  const phase2Gate = workbench.session?.gates.phase_2;
  const phase3Blocker =
    phase2Gate?.issues[0] !== undefined
      ? gateMessage(phase2Gate.issues[0].code, phase2Gate.issues[0].message)
      : "Complete the Phase 2 gate to continue.";

  return (
    <div className="flex flex-col gap-5 p-4">
      <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
        <SectionHeader
          title="Entities"
          badge={<Badge tone="neutral">{artifacts.entities.length} recorded</Badge>}
        />
        {artifacts.entities.length === 0 ? (
          <Text variant="body-sm" className="text-on-surface-variant">
            No entities yet. The gate needs at least one with a name.
          </Text>
        ) : (
          <ul className="flex flex-col gap-3">
            {artifacts.entities.map((entity, index) => (
              <li
                key={entity.id}
                className="flex flex-col gap-2 rounded-md border border-outline-variant bg-surface-container-lowest p-2.5"
              >
                <div className="flex items-start gap-1.5">
                  <TextField
                    id={`entity-name-${entity.id}`}
                    label={`Entity ${index + 1} name`}
                    hideLabel
                    value={entity.name}
                    onValueChange={(name) => updateEntity(entity.id, { name })}
                    onKeyDown={(event) =>
                      enterToAdd(event, (afterId) => addEntity(afterId), entity.id)
                    }
                    placeholder="Entity name (for example Link)"
                  />
                  <RemoveButton
                    label={`Remove entity ${index + 1}`}
                    onClick={() =>
                      setEntities(artifacts.entities.filter((item) => item.id !== entity.id))
                    }
                  />
                </div>

                <div className="flex flex-col gap-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <Text variant="label-sm" className="uppercase tracking-wide text-on-surface-variant">
                      Fields
                    </Text>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        updateEntity(entity.id, {
                          fields: [
                            ...entity.fields,
                            { name: "", type: "", nullable: false, constraints: [] },
                          ],
                        })
                      }
                    >
                      Add field
                    </Button>
                  </div>
                  {entity.fields.length === 0 ? (
                    <Text variant="body-sm" className="text-on-surface-variant">
                      No fields yet. Fields are optional at entry.
                    </Text>
                  ) : (
                    <ul className="flex flex-col gap-1.5">
                      {entity.fields.map((field, fieldIndex) => (
                        <li key={fieldIndex} className="flex items-start gap-1.5">
                          <TextField
                            label={`Field ${fieldIndex + 1} name`}
                            hideLabel
                            value={field.name}
                            onValueChange={(name) =>
                              updateEntity(entity.id, {
                                fields: entity.fields.map((entry, entryIndex) =>
                                  entryIndex === fieldIndex ? { ...entry, name } : entry,
                                ),
                              })
                            }
                            placeholder="name"
                            className="flex-1"
                          />
                          <TextField
                            label={`Field ${fieldIndex + 1} type`}
                            hideLabel
                            value={field.type}
                            onValueChange={(type) =>
                              updateEntity(entity.id, {
                                fields: entity.fields.map((entry, entryIndex) =>
                                  entryIndex === fieldIndex ? { ...entry, type } : entry,
                                ),
                              })
                            }
                            placeholder="type"
                            className="flex-1"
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

                <Disclosure summary="More details">
                  <TextAreaField
                    label="Purpose"
                    value={entity.purpose ?? ""}
                    onValueChange={(value) => updateEntity(entity.id, { purpose: value || null })}
                    rows={2}
                  />
                  <TextField
                    label="Keys"
                    value={entity.keys.join(", ")}
                    onValueChange={(value) =>
                      updateEntity(entity.id, {
                        keys: value
                          .split(",")
                          .map((key) => key.trim())
                          .filter((key) => key.length > 0),
                      })
                    }
                    placeholder="pk_link_id"
                  />
                  <TextAreaField
                    label="Lifecycle notes"
                    value={entity.lifecycle_notes ?? ""}
                    onValueChange={(value) =>
                      updateEntity(entity.id, { lifecycle_notes: value || null })
                    }
                    rows={2}
                  />
                  <div className="flex flex-col gap-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <Text variant="label-sm" className="uppercase tracking-wide text-on-surface-variant">
                        Relationships
                      </Text>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() =>
                          updateEntity(entity.id, {
                            relationships: [
                              ...entity.relationships,
                              { target_entity_id: "", cardinality: "", description: null },
                            ],
                          })
                        }
                      >
                        Add relationship
                      </Button>
                    </div>
                    {entity.relationships.map((relationship, relationshipIndex) => (
                      <div
                        key={relationshipIndex}
                        className="flex items-start gap-1.5"
                      >
                        <SelectField
                          label={`Relationship ${relationshipIndex + 1} target`}
                          hideLabel
                          value={relationship.target_entity_id}
                          onValueChange={(target) =>
                            updateEntity(entity.id, {
                              relationships: entity.relationships.map((entry, entryIndex) =>
                                entryIndex === relationshipIndex
                                  ? { ...entry, target_entity_id: target }
                                  : entry,
                              ),
                            })
                          }
                          options={[
                            { value: "", label: "Target entity" },
                            ...entityTargets
                              .filter((target) => target.id !== entity.id)
                              .map((target) => ({ value: target.id, label: target.name })),
                          ]}
                        />
                        <TextField
                          label={`Relationship ${relationshipIndex + 1} cardinality`}
                          hideLabel
                          value={relationship.cardinality}
                          onValueChange={(cardinality) =>
                            updateEntity(entity.id, {
                              relationships: entity.relationships.map((entry, entryIndex) =>
                                entryIndex === relationshipIndex
                                  ? { ...entry, cardinality }
                                  : entry,
                              ),
                            })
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
                </Disclosure>
              </li>
            ))}
          </ul>
        )}
        <Button variant="secondary" size="sm" className="self-start" onClick={() => addEntity()}>
          Add entity
        </Button>
      </section>

      <section className="flex flex-col gap-3 border-b border-outline-variant pb-4">
        <SectionHeader
          title="API contracts"
          badge={<Badge tone="neutral">{artifacts.api_operations.length} recorded</Badge>}
        />
        {artifacts.api_operations.length === 0 ? (
          <Text variant="body-sm" className="text-on-surface-variant">
            No API operations yet. The gate needs at least one path or operation name.
          </Text>
        ) : (
          <ul className="flex flex-col gap-3">
            {artifacts.api_operations.map((operation, index) => (
              <li
                key={operation.id}
                className="flex flex-col gap-2 rounded-md border border-outline-variant bg-surface-container-lowest p-2.5"
              >
                <div className="flex items-center gap-1.5">
                  <SelectField
                    label={`Interface type for operation ${index + 1}`}
                    hideLabel
                    value={operation.interface_type}
                    onValueChange={(value) => {
                      const interfaceType = value as ApiInterfaceType;
                      updateOperation(operation.id, {
                        interface_type: interfaceType,
                        method:
                          interfaceType === "rest" ? (operation.method ?? "GET") : null,
                        custom_interface_type:
                          interfaceType === "custom"
                            ? (operation.custom_interface_type ?? "")
                            : null,
                      });
                    }}
                    options={INTERFACE_OPTIONS}
                    className="w-32 shrink-0"
                  />
                  {operation.interface_type === "rest" ? (
                    <SelectField
                      label={`HTTP method for operation ${index + 1}`}
                      hideLabel
                      value={operation.method ?? "GET"}
                      onValueChange={(method) => updateOperation(operation.id, { method })}
                      options={METHOD_OPTIONS}
                      className="w-24 shrink-0"
                    />
                  ) : null}
                  <RemoveButton
                    label={`Remove operation ${index + 1}`}
                    onClick={() =>
                      setOperations(
                        artifacts.api_operations.filter((item) => item.id !== operation.id),
                      )
                    }
                  />
                </div>
                <TextField
                  id={`api-path-${operation.id}`}
                  label={
                    operation.interface_type === "rest"
                      ? `Path for operation ${index + 1}`
                      : `Operation name for operation ${index + 1}`
                  }
                  hideLabel
                  value={operation.path_or_name}
                  onValueChange={(path) => updateOperation(operation.id, { path_or_name: path })}
                  onKeyDown={(event) =>
                    enterToAdd(event, (afterId) => addOperation(afterId), operation.id)
                  }
                  placeholder={
                    operation.interface_type === "rest"
                      ? "/v1/links"
                      : "operation name"
                  }
                />

                {operation.interface_type === "custom" ? (
                  <TextField
                    label="Custom interface name"
                    value={operation.custom_interface_type ?? ""}
                    onValueChange={(value) =>
                      updateOperation(operation.id, { custom_interface_type: value })
                    }
                    placeholder="Custom protocol or interface"
                  />
                ) : null}

                <div className="flex flex-col gap-2">
                  <TextAreaField
                    label="Request"
                    value={operation.request ?? ""}
                    onValueChange={(value) => updateOperation(operation.id, { request: value || null })}
                    rows={2}
                  />
                  <TextAreaField
                    label="Response"
                    value={operation.response ?? ""}
                    onValueChange={(value) => updateOperation(operation.id, { response: value || null })}
                    rows={2}
                  />
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <Text variant="label-sm" className="uppercase tracking-wide text-on-surface-variant">
                    Supports requirements
                  </Text>
                  {artifacts.functional_requirements.length === 0 ? (
                    <Text variant="body-sm" className="text-on-surface-variant">
                      Add a functional requirement to link one.
                    </Text>
                  ) : (
                    artifacts.functional_requirements.map((requirement, requirementIndex) => {
                      const selected = (
                        operation.supports_requirement_ids ?? []
                      ).includes(requirement.id);
                      return (
                        <button
                          key={requirement.id}
                          type="button"
                          aria-pressed={selected}
                          onClick={() => {
                            const current = operation.supports_requirement_ids ?? [];
                            const next = selected
                              ? current.filter((id) => id !== requirement.id)
                              : [...current, requirement.id];
                            updateOperation(operation.id, {
                              supports_requirement_ids: next,
                            });
                          }}
                          className={
                            selected
                              ? "rounded-full border border-transparent bg-primary-container px-2 py-0.5 font-label text-label-sm text-on-primary-container motion-state"
                              : "rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 font-label text-label-sm text-on-surface-variant motion-state hover:border-primary"
                          }
                        >
                          FR{requirementIndex + 1}
                        </button>
                      );
                    })
                  )}
                </div>

                <Disclosure summary="More details">
                  <TextAreaField
                    label="Purpose"
                    value={operation.purpose ?? ""}
                    onValueChange={(value) => updateOperation(operation.id, { purpose: value || null })}
                    rows={2}
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <TextField
                      label="Auth"
                      value={operation.auth ?? ""}
                      onValueChange={(value) => updateOperation(operation.id, { auth: value || null })}
                    />
                    <TextField
                      label="Idempotency"
                      value={operation.idempotency ?? ""}
                      onValueChange={(value) =>
                        updateOperation(operation.id, { idempotency: value || null })
                      }
                    />
                    <TextField
                      label="Error semantics"
                      value={operation.error_semantics ?? ""}
                      onValueChange={(value) =>
                        updateOperation(operation.id, { error_semantics: value || null })
                      }
                    />
                    <TextField
                      label="Consistency"
                      value={operation.consistency ?? ""}
                      onValueChange={(value) =>
                        updateOperation(operation.id, { consistency: value || null })
                      }
                    />
                    <TextField
                      label="Pagination"
                      value={operation.pagination ?? ""}
                      onValueChange={(value) =>
                        updateOperation(operation.id, { pagination: value || null })
                      }
                    />
                    <TextField
                      label="Ordering"
                      value={operation.ordering ?? ""}
                      onValueChange={(value) =>
                        updateOperation(operation.id, { ordering: value || null })
                      }
                    />
                  </div>
                </Disclosure>
              </li>
            ))}
          </ul>
        )}
        <Button variant="secondary" size="sm" className="self-start" onClick={() => addOperation()}>
          Add operation
        </Button>
      </section>

      <section className="flex flex-col gap-2">
        <SectionHeader
          title="Data flow"
          badge={<Badge tone="neutral">{artifacts.data_flow?.steps.length ?? 0} steps</Badge>}
        />
        <Text variant="body-sm" className="text-on-surface-variant">
          Optional. Document a multi-step processing flow only when it matters.
        </Text>
        {artifacts.data_flow === null || artifacts.data_flow.steps.length === 0 ? null : (
          <ol className="flex flex-col gap-1.5">
            {artifacts.data_flow.steps.map((step, index) => (
              <li key={step.id} className="flex items-start gap-1.5">
                <span className="mt-1.5 w-5 shrink-0 font-mono text-mono-sm text-on-surface-variant">
                  {index + 1}.
                </span>
                <TextField
                  label={`Data flow step ${index + 1}`}
                  hideLabel
                  value={step.description}
                  onValueChange={(description) =>
                    updateArtifacts((current) => ({
                      ...current,
                      data_flow: {
                        steps: (current.data_flow?.steps ?? []).map((entry) =>
                          entry.id === step.id ? { ...entry, description } : entry,
                        ),
                      },
                    }))
                  }
                  placeholder="Describe one step."
                />
                <RemoveButton
                  label={`Remove data flow step ${index + 1}`}
                  onClick={() =>
                    updateArtifacts((current) => ({
                      ...current,
                      data_flow: {
                        steps: (current.data_flow?.steps ?? []).filter(
                          (entry) => entry.id !== step.id,
                        ),
                      },
                    }))
                  }
                />
              </li>
            ))}
          </ol>
        )}
        <Button
          variant="secondary"
          size="sm"
          className="self-start"
          onClick={() => {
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
            setFocusTarget(`step-${stepId}`);
          }}
        >
          Add data flow step
        </Button>
      </section>

      <section className="flex flex-col gap-2 border-t border-outline-variant pt-4">
        <SectionHeader title="Next phase" />
        <p className="font-body text-body-sm text-on-surface-variant">
          Phase 3 · Architecture. Draw the high-level design on the canvas and
          refine it with Deep Dives.
        </p>
        {phase3Unlocked ? null : (
          <p className="font-body text-body-sm text-on-surface-variant">
            {phase3Blocker}
          </p>
        )}
        <Button
          className="self-start"
          disabled={!phase3Unlocked || workbench.changingPhase}
          onClick={() => void workbench.changePhase(3)}
        >
          {workbench.changingPhase
            ? "Opening Phase 3…"
            : "Continue to Phase 3 · Architecture"}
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
  );
}
