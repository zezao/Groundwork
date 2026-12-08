import type {
  ArtifactRef,
  GraphDocument,
  SnapshotArtifacts,
} from "../contracts";

export interface ReferenceLabelSources {
  graph: GraphDocument;
  artifacts: SnapshotArtifacts;
  clarifications?: ReadonlyArray<{ id: string; question: string }>;
}

function humanText(value: string | null | undefined): string {
  return (value ?? "").trim();
}

function nodeLabel(graph: GraphDocument, nodeId: string): string {
  return humanText(graph.nodes.find((node) => node.id === nodeId)?.label);
}

function edgeLabel(graph: GraphDocument, edgeId: string): string {
  const edge = graph.edges.find((candidate) => candidate.id === edgeId);
  if (edge === undefined) {
    return "";
  }
  const source = nodeLabel(graph, edge.source_node_id);
  const target = nodeLabel(graph, edge.target_node_id);
  const endpoints =
    source.length > 0 && target.length > 0
      ? `${source} → ${target}`
      : source.length > 0
        ? source
        : target;
  return endpoints.length > 0 ? endpoints : humanText(edge.label);
}

/**
 * Resolves a model-provided artifact reference to a human-readable label drawn
 * from the same projection data the canvas renders. Unknown or deleted
 * references return an empty string so callers never display the raw internal
 * identifier (§10.10).
 */
export function artifactReferenceLabel(
  ref: ArtifactRef,
  sources: ReferenceLabelSources,
): string {
  const { graph, artifacts, clarifications = [] } = sources;
  switch (ref.artifact_type) {
    case "graph_node":
      return nodeLabel(graph, ref.artifact_id);
    case "graph_edge":
      return edgeLabel(graph, ref.artifact_id);
    case "requirement":
      return humanText(
        artifacts.functional_requirements.find(
          (requirement) => requirement.id === ref.artifact_id,
        )?.text,
      );
    case "nfr":
      return humanText(
        artifacts.non_functional_requirements.find(
          (requirement) => requirement.id === ref.artifact_id,
        )?.text,
      );
    case "assumption":
      return humanText(
        artifacts.assumptions.find(
          (assumption) => assumption.id === ref.artifact_id,
        )?.text,
      );
    case "estimate":
      return humanText(
        artifacts.estimates.find(
          (estimate) => estimate.id === ref.artifact_id,
        )?.text,
      );
    case "entity":
      return humanText(
        artifacts.entities.find((entity) => entity.id === ref.artifact_id)
          ?.name,
      );
    case "api_operation": {
      const operation = artifacts.api_operations.find(
        (candidate) => candidate.id === ref.artifact_id,
      );
      if (operation === undefined) {
        return "";
      }
      const method = humanText(operation.method);
      const path = humanText(operation.path_or_name);
      if (method.length > 0 && path.length > 0) {
        return `${method} ${path}`;
      }
      return path.length > 0 ? path : method;
    }
    case "data_flow_step":
      return humanText(
        artifacts.data_flow?.steps.find(
          (step) => step.id === ref.artifact_id,
        )?.description,
      );
    case "clarification":
      return humanText(
        clarifications.find(
          (exchange) => exchange.id === ref.artifact_id,
        )?.question,
      );
    default:
      return "";
  }
}
