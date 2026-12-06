/**
 * Phase 1-2 artifact helpers: empty defaults, stable ID generation, and the
 * serialization the API expects.
 *
 * Entry-effort defaults follow spec §6.8 and the board's recorded workload-probe
 * waiver (`docs/walkthrough/workload-probe.md`): only the minimum fields are
 * required, structured NFR targets and the richer rows stay collapsed, and a new
 * entity or API operation needs only its identifying fields.
 */

import type {
  ApiInterfaceType,
  Entity,
  FunctionalRequirement,
  NonFunctionalRequirement,
  SnapshotArtifacts,
} from "../contracts";

export const EMPTY_ARTIFACTS: SnapshotArtifacts = {
  functional_requirements: [],
  non_functional_requirements: [],
  assumptions: [],
  estimates: [],
  entities: [],
  api_operations: [],
  data_flow: null,
};

export function emptyArtifacts(): SnapshotArtifacts {
  return {
    functional_requirements: [],
    non_functional_requirements: [],
    assumptions: [],
    estimates: [],
    entities: [],
    api_operations: [],
    data_flow: null,
  };
}

function nextNumericId(prefix: string, existing: string[]): string {
  let highest = 0;
  for (const id of existing) {
    const match = new RegExp(`^${prefix}_(\\d+)$`).exec(id);
    if (match?.[1] !== undefined) {
      highest = Math.max(highest, Number(match[1]));
    }
  }
  return `${prefix}_${highest + 1}`;
}

export function newRequirementId(artifacts: SnapshotArtifacts): string {
  return nextNumericId(
    "fr",
    artifacts.functional_requirements.map((item) => item.id),
  );
}

export function newNfrId(artifacts: SnapshotArtifacts): string {
  return nextNumericId(
    "nfr",
    artifacts.non_functional_requirements.map((item) => item.id),
  );
}

export function newAssumptionId(artifacts: SnapshotArtifacts): string {
  return nextNumericId(
    "asm",
    artifacts.assumptions.map((item) => item.id),
  );
}

export function newEstimateId(artifacts: SnapshotArtifacts): string {
  return nextNumericId(
    "est",
    artifacts.estimates.map((item) => item.id),
  );
}

export function newEntityId(artifacts: SnapshotArtifacts): string {
  return nextNumericId(
    "ent",
    artifacts.entities.map((item) => item.id),
  );
}

export function newApiId(artifacts: SnapshotArtifacts): string {
  return nextNumericId(
    "api",
    artifacts.api_operations.map((item) => item.id),
  );
}

export function newDataFlowStepId(artifacts: SnapshotArtifacts): string {
  return nextNumericId(
    "step",
    (artifacts.data_flow?.steps ?? []).map((step) => step.id),
  );
}

export function blankRequirement(id: string): FunctionalRequirement {
  return { id, priority: "P1", text: "" };
}

export function blankNfr(id: string): NonFunctionalRequirement {
  return { id, text: "", metric: null, threshold: null, unit: null, scope: null };
}

export function blankAssumption(id: string) {
  return { id, text: "" };
}

export function blankEstimate(id: string) {
  return { id, text: "", calculation: null, implication: null };
}

export function blankEntity(id: string): Entity {
  return {
    id,
    name: "",
    purpose: null,
    fields: [],
    keys: [],
    relationships: [],
    lifecycle_notes: null,
  };
}

export function blankApiOperation(id: string) {
  return {
    id,
    interface_type: "rest" as ApiInterfaceType,
    custom_interface_type: null,
    method: "GET",
    path_or_name: "",
    purpose: null,
    supports_requirement_ids: null,
    request: null,
    response: null,
    auth: null,
    idempotency: null,
    error_semantics: null,
    consistency: null,
    pagination: null,
    ordering: null,
  };
}

function trimmed(value: string | null | undefined): string | null {
  if (value === null || value === undefined) {
    return null;
  }
  const result = value.trim();
  return result.length === 0 ? null : result;
}

/**
 * Drops rows that do not yet meet their minimum required field and removes
 * references that would make the whole save fail. The backend remains the
 * authority; this only keeps drafts autosavable while the candidate types.
 */
export function serializableArtifacts(
  artifacts: SnapshotArtifacts,
): SnapshotArtifacts {
  const functionalRequirements = artifacts.functional_requirements
    .filter((item) => item.text.trim().length > 0)
    .map((item) => ({ ...item, text: item.text.trim() }));
  const requirementIds = new Set(functionalRequirements.map((item) => item.id));

  const nonFunctionalRequirements = artifacts.non_functional_requirements
    .filter((item) => item.text.trim().length > 0)
    .map((item) => ({
      ...item,
      text: item.text.trim(),
      metric: trimmed(item.metric),
      threshold: trimmed(item.threshold),
      unit: trimmed(item.unit),
      scope: trimmed(item.scope),
    }));

  const assumptions = artifacts.assumptions
    .filter((item) => item.text.trim().length > 0)
    .map((item) => ({ ...item, text: item.text.trim() }));

  const estimates = artifacts.estimates
    .filter((item) => item.text.trim().length > 0)
    .map((item) => ({
      ...item,
      text: item.text.trim(),
      calculation: trimmed(item.calculation),
      implication: trimmed(item.implication),
    }));

  const entityIds = new Set(
    artifacts.entities
      .filter((item) => item.name.trim().length > 0)
      .map((item) => item.id),
  );
  const entities = artifacts.entities
    .filter((item) => item.name.trim().length > 0)
    .map((item) => ({
      ...item,
      name: item.name.trim(),
      purpose: trimmed(item.purpose),
      lifecycle_notes: trimmed(item.lifecycle_notes),
      fields: item.fields
        .filter((field) => field.name.trim().length > 0 && field.type.trim().length > 0)
        .map((field) => ({
          ...field,
          name: field.name.trim(),
          type: field.type.trim(),
          constraints: field.constraints
            .map((constraint) => constraint.trim())
            .filter((constraint) => constraint.length > 0),
        })),
      keys: item.keys.map((key) => key.trim()).filter((key) => key.length > 0),
      relationships: item.relationships
        .filter(
          (relationship) =>
            entityIds.has(relationship.target_entity_id) &&
            relationship.cardinality.trim().length > 0,
        )
        .map((relationship) => ({
          ...relationship,
          cardinality: relationship.cardinality.trim(),
          description: trimmed(relationship.description),
        })),
    }));

  const apiOperations = artifacts.api_operations
    .filter((operation) => operation.path_or_name.trim().length > 0)
    .filter(
      (operation) =>
        operation.interface_type !== "custom" ||
        (operation.custom_interface_type ?? "").trim().length > 0,
    )
    .map((operation) => ({
      ...operation,
      method: trimmed(operation.method),
      path_or_name: operation.path_or_name.trim(),
      custom_interface_type: trimmed(operation.custom_interface_type),
      purpose: trimmed(operation.purpose),
      supports_requirement_ids:
        operation.supports_requirement_ids === null
          ? null
          : operation.supports_requirement_ids.filter((id) => requirementIds.has(id)),
      request: trimmed(operation.request),
      response: trimmed(operation.response),
      auth: trimmed(operation.auth),
      idempotency: trimmed(operation.idempotency),
      error_semantics: trimmed(operation.error_semantics),
      consistency: trimmed(operation.consistency),
      pagination: trimmed(operation.pagination),
      ordering: trimmed(operation.ordering),
    }));

  const dataFlow =
    artifacts.data_flow === null
      ? null
      : {
          steps: artifacts.data_flow.steps
            .filter((step) => step.description.trim().length > 0)
            .map((step) => ({ ...step, description: step.description.trim() })),
        };

  return {
    functional_requirements: functionalRequirements,
    non_functional_requirements: nonFunctionalRequirements,
    assumptions,
    estimates,
    entities,
    api_operations: apiOperations,
    data_flow: dataFlow,
  };
}

/**
 * The §10.7.1 numeric-target presence rule: a set, non-empty structured
 * threshold, or any digit in the free text. Used only as an inline hint; the
 * backend gate remains authoritative.
 */
export function nfrHasNumericTarget(nfr: NonFunctionalRequirement): boolean {
  if (nfr.threshold !== null && nfr.threshold.trim().length > 0) {
    return true;
  }
  return /\d/.test(nfr.text);
}
