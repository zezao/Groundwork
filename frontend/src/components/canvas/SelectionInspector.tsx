import { useState } from "react";

import type {
  EdgeProtocol,
  GraphDocument,
  GraphEdge,
  GraphNode,
  InteractionPattern,
  NodeRole,
  ProtocolKind,
} from "../../contracts";
import {
  displayRole,
  INTERACTION_OPTIONS,
  PROTOCOL_OPTIONS,
  ROLE_OPTIONS,
  ICON_OPTIONS,
} from "../../lib/graph";
import { Badge } from "../Badge";
import { Button } from "../Button";
import { Text } from "../Text";
import { Disclosure, SelectField, TextField } from "../editor/Fields";
import type { CanvasSelection } from "./adapter";

function CloseIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M6 6l12 12M18 6 6 18"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
    </svg>
  );
}

function TrashIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M4 7h16M9 7V4.5h6V7m-8 0 .8 12h8.4L17 7"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function AnnotationList({
  label,
  values,
  onChange,
}: {
  label: string;
  values: string[];
  onChange: (values: string[]) => void;
}) {
  return (
    <div className="flex flex-col gap-1">
      <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
        {label}
        <span className="ml-1 font-body text-body-sm normal-case tracking-normal text-on-surface-variant">
          (optional)
        </span>
      </span>
      {values.map((value, index) => (
        <div key={index} className="flex items-start gap-1">
          <TextField
            label={`${label} ${index + 1}`}
            hideLabel
            value={value}
            onValueChange={(next) =>
              onChange(values.map((entry, i) => (i === index ? next : entry)))
            }
            className="flex-1"
          />
          <Button
            variant="ghost"
            size="sm"
            iconOnly
            aria-label={`Remove ${label.toLowerCase()} ${index + 1}`}
            title={`Remove ${label.toLowerCase()} ${index + 1}`}
            onClick={() => onChange(values.filter((_, i) => i !== index))}
          >
            <TrashIcon />
          </Button>
        </div>
      ))}
      <Button
        variant="ghost"
        size="sm"
        className="self-start"
        onClick={() => onChange([...values, ""])}
      >
        Add note
      </Button>
    </div>
  );
}

function ProtocolFields({
  edge,
  onSetEdge,
}: {
  edge: GraphEdge;
  onSetEdge: (patch: Partial<GraphEdge>) => void;
}) {
  const protocol = edge.protocol;
  const options = [{ value: "", label: "None" }, ...PROTOCOL_OPTIONS];

  function changeKind(value: string): void {
    if (value === "") {
      onSetEdge({ protocol: null });
      return;
    }
    const kind = value as ProtocolKind;
    const next: EdgeProtocol =
      kind === "custom"
        ? {
            kind,
            custom_name:
              protocol?.custom_name ?? edge.label ?? "Custom",
          }
        : { kind, custom_name: null };
    onSetEdge({ protocol: next });
  }

  return (
    <>
      <SelectField
        label="Protocol"
        value={protocol?.kind ?? ""}
        onValueChange={changeKind}
        options={options}
      />
      {protocol?.kind === "custom" ? (
        <TextField
          label="Custom protocol"
          value={protocol.custom_name ?? ""}
          onValueChange={(value) =>
            onSetEdge({
              protocol: { kind: "custom", custom_name: value },
            })
          }
        />
      ) : null}
    </>
  );
}

function InteractionFields({
  edge,
  onSetEdge,
}: {
  edge: GraphEdge;
  onSetEdge: (patch: Partial<GraphEdge>) => void;
}) {
  function change(value: string): void {
    const pattern = value as InteractionPattern;
    if (pattern === "custom") {
      onSetEdge({
        interaction_pattern: pattern,
        custom_interaction_name:
          edge.custom_interaction_name ?? edge.label ?? "Custom",
      });
      return;
    }
    onSetEdge({
      interaction_pattern: pattern,
      custom_interaction_name: null,
    });
  }

  return (
    <>
      <SelectField
        label="Interaction pattern"
        value={edge.interaction_pattern}
        onValueChange={change}
        options={INTERACTION_OPTIONS}
      />
      {edge.interaction_pattern === "custom" ? (
        <TextField
          label="Custom interaction"
          value={edge.custom_interaction_name ?? ""}
          onValueChange={(value) =>
            onSetEdge({ custom_interaction_name: value })
          }
        />
      ) : null}
    </>
  );
}

function NodeInspector({
  node,
  document,
  onSetNode,
  onDeleteNode,
  onConnect,
}: {
  node: GraphNode;
  document: GraphDocument;
  onSetNode: (patch: Partial<GraphNode>) => void;
  onDeleteNode: () => void;
  onConnect: (targetId: string) => void;
}) {
  const otherNodes = document.nodes.filter((entry) => entry.id !== node.id);
  const [target, setTarget] = useState("");
  const selectedTarget = otherNodes.some((entry) => entry.id === target)
    ? target
    : (otherNodes[0]?.id ?? "");

  function changeRole(value: string): void {
    const role = value as NodeRole;
    if (role === "custom") {
      onSetNode({
        role,
        custom_role_name:
          node.custom_role_name ?? node.label ?? "Custom",
      });
      return;
    }
    onSetNode({ role, custom_role_name: null });
  }

  return (
    <>
      <SelectField
        label="Role"
        value={node.role}
        onValueChange={changeRole}
        options={ROLE_OPTIONS}
      />
      {node.role === "custom" ? (
        <TextField
          label="Custom role"
          value={node.custom_role_name ?? ""}
          onValueChange={(value) => onSetNode({ custom_role_name: value })}
        />
      ) : null}
      <TextField
        label="Label"
        value={node.label}
        onValueChange={(value) => onSetNode({ label: value })}
      />

      <Disclosure summary="More details" optional>
        <TextField
          label="Technology"
          value={node.technology ?? ""}
          onValueChange={(value) => onSetNode({ technology: value })}
          optional
        />
        <TextField
          label="Subtitle"
          value={node.subtitle ?? ""}
          onValueChange={(value) => onSetNode({ subtitle: value })}
          optional
        />
        <SelectField
          label="Icon"
          value={node.icon_key ?? ""}
          onValueChange={(value) =>
            onSetNode({ icon_key: value === "" ? null : value })
          }
          options={ICON_OPTIONS}
        />
        <AnnotationList
          label="Annotations"
          values={node.annotations}
          onChange={(annotations) => onSetNode({ annotations })}
        />
      </Disclosure>

      <div className="flex flex-col gap-1.5 border-t border-outline-variant pt-2">
        <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
          Connections
        </span>
        <SelectField
          label="Connect to"
          value={selectedTarget}
          onValueChange={setTarget}
          options={otherNodes.map((entry) => ({
            value: entry.id,
            label: entry.label,
          }))}
          disabled={otherNodes.length === 0}
        />
        <Button
          variant="secondary"
          size="sm"
          className="self-start"
          disabled={selectedTarget === "" || otherNodes.length === 0}
          onClick={() => onConnect(selectedTarget)}
        >
          Add connection
        </Button>
      </div>

      <Button
        variant="ghost"
        size="sm"
        className="self-start text-error"
        onClick={onDeleteNode}
      >
        Delete component
      </Button>
    </>
  );
}

function EdgeInspector({
  edge,
  document,
  onSetEdge,
  onDeleteEdge,
}: {
  edge: GraphEdge;
  document: GraphDocument;
  onSetEdge: (patch: Partial<GraphEdge>) => void;
  onDeleteEdge: () => void;
}) {
  const source = document.nodes.find(
    (node) => node.id === edge.source_node_id,
  );
  const target = document.nodes.find(
    (node) => node.id === edge.target_node_id,
  );

  return (
    <>
      <div className="rounded-md border border-outline-variant bg-surface-container-low px-2.5 py-1.5">
        <p className="font-mono text-mono-sm text-on-surface">
          {(source?.label ?? edge.source_node_id) +
            " → " +
            (target?.label ?? edge.target_node_id)}
        </p>
        <p className="font-body text-body-sm text-on-surface-variant">
          Initiator or publisher to receiver.
        </p>
      </div>

      <TextField
        label="Label"
        value={edge.label ?? ""}
        onValueChange={(value) => onSetEdge({ label: value })}
        optional
      />

      <Disclosure summary="More details" optional>
        <ProtocolFields edge={edge} onSetEdge={onSetEdge} />
        <InteractionFields edge={edge} onSetEdge={onSetEdge} />
        <TextField
          label="Purpose"
          value={edge.purpose ?? ""}
          onValueChange={(value) => onSetEdge({ purpose: value })}
          optional
        />
        <AnnotationList
          label="Annotations"
          values={edge.annotations}
          onChange={(annotations) => onSetEdge({ annotations })}
        />
      </Disclosure>

      <Button
        variant="ghost"
        size="sm"
        className="self-start text-error"
        onClick={onDeleteEdge}
      >
        Delete connection
      </Button>
    </>
  );
}

export interface SelectionInspectorProps {
  document: GraphDocument;
  selection: CanvasSelection;
  onSetNode: (nodeId: string, patch: Partial<GraphNode>) => void;
  onSetEdge: (edgeId: string, patch: Partial<GraphEdge>) => void;
  onDeleteNode: (nodeId: string) => void;
  onDeleteEdge: (edgeId: string) => void;
  onConnect: (sourceId: string, targetId: string) => void;
  onClose: () => void;
}

export function SelectionInspector({
  document,
  selection,
  onSetNode,
  onSetEdge,
  onDeleteNode,
  onDeleteEdge,
  onConnect,
  onClose,
}: SelectionInspectorProps) {
  const node =
    selection.kind === "node"
      ? document.nodes.find((entry) => entry.id === selection.id)
      : undefined;
  const edge =
    selection.kind === "edge"
      ? document.edges.find((entry) => entry.id === selection.id)
      : undefined;

  if (node === undefined && edge === undefined) {
    return null;
  }

  return (
    <aside
      aria-label="Selection inspector"
      className="flex w-72 shrink-0 flex-col gap-2.5 overflow-y-auto border-l border-outline-variant bg-surface px-3 py-3"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-col gap-1">
          <Text as="h2" variant="title-sm" className="text-on-surface">
            Selection inspector
          </Text>
          <Badge tone="neutral">
            {node ? displayRole(node) : "Connection"}
          </Badge>
        </div>
        <Button
          variant="ghost"
          size="sm"
          iconOnly
          aria-label="Close selection inspector"
          title="Close selection inspector"
          onClick={onClose}
        >
          <CloseIcon />
        </Button>
      </div>

      {node ? (
        <NodeInspector
          node={node}
          document={document}
          onSetNode={(patch) => onSetNode(node.id, patch)}
          onDeleteNode={() => onDeleteNode(node.id)}
          onConnect={(targetId) => onConnect(node.id, targetId)}
        />
      ) : null}

      {edge ? (
        <EdgeInspector
          edge={edge}
          document={document}
          onSetEdge={(patch) => onSetEdge(edge.id, patch)}
          onDeleteEdge={() => onDeleteEdge(edge.id)}
        />
      ) : null}
    </aside>
  );
}
