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
  ICON_OPTIONS,
  PROTOCOL_OPTIONS,
  ROLE_OPTIONS,
  rolePaletteTone,
} from "../../lib/graph";
import type { SaveScheduleOptions } from "../../lib/useWorkbench";
import { AddButton, Button } from "../Button";
import { Text } from "../Text";
import { Combobox } from "../editor/Combobox";
import { Disclosure, TextAreaField, TextField } from "../editor/Fields";
import type { CanvasSelectionState } from "./adapter";
import { RoleGlyph } from "./RoleGlyph";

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

function TuneIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M4 7h9M17 7h3M4 17h3M11 17h9M13 4v6M7 14v6"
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
  onChange: (values: string[], options?: SaveScheduleOptions) => void;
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
          <TextAreaField
            label={`${label} ${index + 1}`}
            hideLabel
            rows={1}
            value={value}
            onValueChange={(next) =>
              onChange(
                values.map((entry, i) => (i === index ? next : entry)),
                { commit: false },
              )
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
      <button
        type="button"
        onClick={() => onChange([...values, ""])}
        className="inline-flex items-center gap-1 self-start font-label text-label-sm text-primary motion-state hover:underline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M12 5v14M5 12h14"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </svg>
        Add note
      </button>
    </div>
  );
}

const NO_PROTOCOL = "__none";

function ProtocolFields({
  edge,
  onSetEdge,
}: {
  edge: GraphEdge;
  onSetEdge: (patch: Partial<GraphEdge>, options?: SaveScheduleOptions) => void;
}) {
  const protocol = edge.protocol;
  const unknownProtocol =
    protocol !== null &&
    !PROTOCOL_OPTIONS.some((option) => option.value === protocol.kind)
      ? [{ value: protocol.kind, label: protocol.kind }]
      : [];
  const options = [
    { value: NO_PROTOCOL, label: "None" },
    ...PROTOCOL_OPTIONS,
    ...unknownProtocol,
  ];

  function changeKind(value: string): void {
    if (value === NO_PROTOCOL) {
      onSetEdge({ protocol: null });
      return;
    }
    const kind = value as ProtocolKind;
    const next: EdgeProtocol =
      kind === "custom"
        ? {
            kind,
            custom_name: protocol?.custom_name ?? edge.label ?? "Custom",
          }
        : { kind, custom_name: null };
    onSetEdge({ protocol: next });
  }

  return (
    <>
      <Combobox
        label="Protocol / transport"
        value={protocol?.kind ?? NO_PROTOCOL}
        onValueChange={changeKind}
        options={options.map((option) => ({
          value: option.value,
          label: option.label,
        }))}
      />
      {protocol?.kind === "custom" ? (
        <TextField
          label="Custom protocol"
          value={protocol.custom_name ?? ""}
          onValueChange={(value) =>
            onSetEdge(
              { protocol: { kind: "custom", custom_name: value } },
              { commit: false },
            )
          }
        />
      ) : null}
    </>
  );
}

const PATTERN_OPTIONS: Array<{
  value: InteractionPattern;
  label: string;
  hint: string;
}> = [
  { value: "synchronous", label: "Sync", hint: "──" },
  { value: "asynchronous", label: "Async", hint: "- -" },
  { value: "streaming", label: "Stream", hint: "··" },
  { value: "unspecified", label: "Auto", hint: "—" },
];

function InteractionFields({
  edge,
  onSetEdge,
}: {
  edge: GraphEdge;
  onSetEdge: (patch: Partial<GraphEdge>, options?: SaveScheduleOptions) => void;
}) {
  function change(pattern: InteractionPattern): void {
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
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between gap-2">
        <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
          Interaction pattern
        </span>
        <button
          type="button"
          onClick={() => change("custom")}
          className="font-mono text-mono-sm text-primary motion-state hover:underline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
        >
          {edge.interaction_pattern === "custom" ? "Custom" : "Custom…"}
        </button>
      </div>
      <div
        role="group"
        aria-label="Interaction pattern"
        className="grid grid-cols-4 rounded-lg border border-outline-variant bg-surface-container p-0.5 text-center font-mono text-mono-sm"
      >
        {PATTERN_OPTIONS.map((option) => {
          const selected = edge.interaction_pattern === option.value;
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={selected}
              onClick={() => change(option.value)}
              className={
                selected
                  ? "rounded-md bg-surface-container-lowest py-1 font-semibold text-primary shadow-sm"
                  : "py-1 text-on-surface-variant motion-state hover:text-on-surface"
              }
            >
              {option.label} {option.hint}
            </button>
          );
        })}
      </div>
      {edge.interaction_pattern === "custom" ? (
        <TextField
          label="Custom interaction"
          value={edge.custom_interaction_name ?? ""}
          onValueChange={(value) =>
            onSetEdge({ custom_interaction_name: value }, { commit: false })
          }
        />
      ) : null}
    </div>
  );
}

function IconPicker({
  node,
  onSetNode,
}: {
  node: GraphNode;
  onSetNode: (patch: Partial<GraphNode>, options?: SaveScheduleOptions) => void;
}) {
  const current = node.icon_key ?? "";
  return (
    <div className="flex flex-col gap-1">
      <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
        Icon
      </span>
      <div className="grid grid-cols-6 gap-1">
        {ICON_OPTIONS.map((option) => {
          const selected = option.value === current;
          return (
            <button
              key={option.value || "default"}
              type="button"
              title={option.label}
              aria-label={`Icon: ${option.label}`}
              aria-pressed={selected}
              onClick={() =>
                onSetNode({ icon_key: option.value === "" ? null : option.value })
              }
              className={
                selected
                  ? "flex h-8 items-center justify-center rounded-md border border-primary bg-primary text-on-primary"
                  : "flex h-8 items-center justify-center rounded-md border border-outline-variant bg-surface-container-low text-on-surface-variant motion-state hover:border-primary hover:text-on-surface"
              }
            >
              <RoleGlyph
                role={node.role}
                iconKey={option.value || null}
                size={16}
              />
            </button>
          );
        })}
      </div>
    </div>
  );
}

function ConnectionRow({
  edge,
  direction,
  otherLabel,
  onSelect,
  onDelete,
}: {
  edge: GraphEdge;
  direction: "outgoing" | "incoming";
  otherLabel: string;
  onSelect: () => void;
  onDelete: () => void;
}) {
  const label = edge.label?.trim();
  const directionText = direction === "outgoing" ? "to" : "from";
  const description = `${direction} connection ${directionText} ${otherLabel}${
    label ? `, ${label}` : ""
  }`;
  return (
    <li className="flex items-stretch overflow-hidden rounded-md border border-outline-variant bg-surface-container-low">
      <button
        type="button"
        onClick={onSelect}
        aria-label={`Open ${description}`}
        title="Open this connection in the inspector"
        className="flex min-w-0 flex-1 items-center gap-1.5 rounded-l-md px-2 py-1.5 text-left motion-state hover:bg-surface-container focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-primary"
      >
        <span
          className="shrink-0 font-mono text-mono-sm text-primary"
          aria-hidden="true"
        >
          {direction === "outgoing" ? "→" : "←"}
        </span>
        <span className="flex min-w-0 flex-col">
          <span className="truncate font-body text-body-sm text-on-surface">
            {otherLabel}
          </span>
          <span
            className={
              label
                ? "truncate font-body text-body-sm text-on-surface-variant"
                : "truncate font-body text-body-sm italic text-on-surface-variant"
            }
          >
            {label || "Unlabeled"}
          </span>
        </span>
      </button>
      <button
        type="button"
        onClick={onDelete}
        aria-label={`Delete ${description}`}
        title="Delete connection"
        className="flex shrink-0 items-center rounded-r-md px-1.5 text-on-surface-variant motion-state hover:bg-surface-container hover:text-error focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-primary"
      >
        <TrashIcon />
      </button>
    </li>
  );
}

function ConnectionGroup({
  label,
  direction,
  edgeEntries,
  onSelectEdge,
  onDeleteEdge,
}: {
  label: string;
  direction: "outgoing" | "incoming";
  edgeEntries: Array<{ edge: GraphEdge; otherLabel: string }>;
  onSelectEdge: (edgeId: string) => void;
  onDeleteEdge: (edgeId: string) => void;
}) {
  if (edgeEntries.length === 0) {
    return null;
  }
  return (
    <div className="flex flex-col gap-1">
      <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
        {label}
        <span className="ml-1 tabular-nums text-on-surface-variant/80">
          {edgeEntries.length}
        </span>
      </span>
      <ul className="flex flex-col gap-1">
        {edgeEntries.map(({ edge, otherLabel }) => (
          <ConnectionRow
            key={edge.id}
            edge={edge}
            direction={direction}
            otherLabel={otherLabel}
            onSelect={() => onSelectEdge(edge.id)}
            onDelete={() => onDeleteEdge(edge.id)}
          />
        ))}
      </ul>
    </div>
  );
}

function NodeInspector({
  node,
  document,
  onSetNode,
  onDeleteEdge,
  onSelectEdge,
  onConnect,
}: {
  node: GraphNode;
  document: GraphDocument;
  onSetNode: (patch: Partial<GraphNode>, options?: SaveScheduleOptions) => void;
  onDeleteEdge: (edgeId: string) => void;
  onSelectEdge: (edgeId: string) => void;
  onConnect: (targetId: string) => void;
}) {
  const otherNodes = document.nodes.filter((entry) => entry.id !== node.id);
  const [target, setTarget] = useState("");
  const selectedTarget = otherNodes.some((entry) => entry.id === target)
    ? target
    : (otherNodes[0]?.id ?? "");
  const labelById = new Map(document.nodes.map((entry) => [entry.id, entry.label]));
  const outgoing = document.edges
    .filter((entry) => entry.source_node_id === node.id)
    .map((edge) => ({
      edge,
      otherLabel: labelById.get(edge.target_node_id) ?? edge.target_node_id,
    }));
  const incoming = document.edges
    .filter((entry) => entry.target_node_id === node.id)
    .map((edge) => ({
      edge,
      otherLabel: labelById.get(edge.source_node_id) ?? edge.source_node_id,
    }));

  function changeRole(value: string): void {
    const role = value as NodeRole;
    if (role === "custom") {
      onSetNode({
        role,
        custom_role_name: node.custom_role_name ?? node.label ?? "Custom",
      });
      return;
    }
    onSetNode({ role, custom_role_name: null });
  }

  return (
    <>
      <Combobox
        label="Role"
        value={node.role}
        onValueChange={changeRole}
        searchable
        options={ROLE_OPTIONS.map((option) => ({
          value: option.value,
          label: option.label,
          content: (
            <>
              <RoleGlyph
                role={option.value}
                size={14}
                className={rolePaletteTone(option.value)}
              />
              <span>{option.label}</span>
            </>
          ),
        }))}
      />
      {node.role === "custom" ? (
        <TextField
          label="Custom role"
          value={node.custom_role_name ?? ""}
          onValueChange={(value) =>
            onSetNode({ custom_role_name: value }, { commit: false })
          }
        />
      ) : null}
      <TextField
        label="Label"
        value={node.label}
        onValueChange={(value) => onSetNode({ label: value }, { commit: false })}
      />

      <Disclosure summary="More details" optional defaultOpen>
        <TextField
          label="Technology"
          value={node.technology ?? ""}
          onValueChange={(value) =>
            onSetNode({ technology: value }, { commit: false })
          }
          optional
          placeholder="e.g. Kafka, PostgreSQL"
        />
        <TextField
          label="Subtitle / capacity"
          value={node.subtitle ?? ""}
          onValueChange={(value) =>
            onSetNode({ subtitle: value }, { commit: false })
          }
          optional
          placeholder="e.g. 3 brokers · RF=3"
        />
        <IconPicker node={node} onSetNode={onSetNode} />
        <AnnotationList
          label="Annotations"
          values={node.annotations}
          onChange={(annotations, options) =>
            onSetNode({ annotations }, options)
          }
        />
      </Disclosure>

      <div className="mt-1 flex flex-col gap-2 border-t border-outline-variant pt-3">
        <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
          Connections
        </span>
        <Combobox
          label="Connect to"
          value={selectedTarget}
          onValueChange={setTarget}
          options={otherNodes.map((entry) => ({
            value: entry.id,
            label: entry.label,
          }))}
          disabled={otherNodes.length === 0}
        />
        <AddButton
          size="sm"
          className="self-start"
          disabled={selectedTarget === "" || otherNodes.length === 0}
          onClick={() => onConnect(selectedTarget)}
        >
          Add connection
        </AddButton>

        <div className="mt-1 flex flex-col gap-2 border-t border-outline-variant/60 pt-2">
          {outgoing.length + incoming.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-variant">
              No connections yet.
            </p>
          ) : (
            <div className="flex max-h-56 flex-col gap-2 overflow-y-auto pr-1">
              <ConnectionGroup
                label="Outgoing"
                direction="outgoing"
                edgeEntries={outgoing}
                onSelectEdge={onSelectEdge}
                onDeleteEdge={onDeleteEdge}
              />
              <ConnectionGroup
                label="Incoming"
                direction="incoming"
                edgeEntries={incoming}
                onSelectEdge={onSelectEdge}
                onDeleteEdge={onDeleteEdge}
              />
            </div>
          )}
        </div>
      </div>
    </>
  );
}

function EdgeInspector({
  edge,
  onSetEdge,
}: {
  edge: GraphEdge;
  onSetEdge: (patch: Partial<GraphEdge>, options?: SaveScheduleOptions) => void;
}) {
  return (
    <>
      <TextField
        label="Edge label"
        value={edge.label ?? ""}
        onValueChange={(value) => onSetEdge({ label: value }, { commit: false })}
        optional
        placeholder="e.g. Publish message"
      />

      <InteractionFields edge={edge} onSetEdge={onSetEdge} />

      <Disclosure summary="More details" optional defaultOpen>
        <ProtocolFields edge={edge} onSetEdge={onSetEdge} />
        <TextAreaField
          label="Purpose"
          value={edge.purpose ?? ""}
          onValueChange={(value) =>
            onSetEdge({ purpose: value }, { commit: false })
          }
          optional
          rows={2}
        />
        <AnnotationList
          label="Annotations"
          values={edge.annotations}
          onChange={(annotations, options) =>
            onSetEdge({ annotations }, options)
          }
        />
      </Disclosure>
    </>
  );
}

function BulkInspector({
  selection,
  onDeleteSelected,
  onClose,
}: {
  selection: CanvasSelectionState;
  onDeleteSelected: () => void;
  onClose: () => void;
}) {
  const nodeCount = selection.nodes.length;
  const edgeCount = selection.edges.length;
  const total = nodeCount + edgeCount;

  return (
    <>
      <div className="flex flex-col gap-2 rounded-md border border-outline-variant bg-surface-container-low p-3">
        <Text variant="title-sm" className="text-on-surface">
          {total} selected
        </Text>
        <p className="font-body text-body-sm text-on-surface-variant">
          {nodeCount} {nodeCount === 1 ? "component" : "components"} and{" "}
          {edgeCount} {edgeCount === 1 ? "connection" : "connections"}.
        </p>
        <p className="font-body text-body-sm text-on-surface-variant">
          Drag any selected component to move the whole group, or press
          Delete/Backspace to remove the selection.
        </p>
      </div>
      <Button variant="secondary" size="sm" onClick={onClose}>
        Clear selection
      </Button>
      <div className="flex items-center justify-between gap-2 border-t border-outline-variant pt-2">
        <Button
          variant="ghost"
          size="sm"
          className="text-error"
          onClick={onDeleteSelected}
        >
          Delete {total} selected
        </Button>
      </div>
    </>
  );
}

export interface SelectionInspectorProps {
  document: GraphDocument;
  selectedNodeIds: string[];
  selectedEdgeIds: string[];
  onSetNode: (
    nodeId: string,
    patch: Partial<GraphNode>,
    options?: SaveScheduleOptions,
  ) => void;
  onSetEdge: (
    edgeId: string,
    patch: Partial<GraphEdge>,
    options?: SaveScheduleOptions,
  ) => void;
  onDeleteNodes: (nodeIds: string[]) => void;
  onDeleteEdges: (edgeIds: string[]) => void;
  onDeleteSelected: () => void;
  onConnect: (sourceId: string, targetId: string) => void;
  onSelectEdge: (edgeId: string) => void;
  onClose: () => void;
}

export function SelectionInspector({
  document,
  selectedNodeIds,
  selectedEdgeIds,
  onSetNode,
  onSetEdge,
  onDeleteNodes,
  onDeleteEdges,
  onDeleteSelected,
  onConnect,
  onSelectEdge,
  onClose,
}: SelectionInspectorProps) {
  const singleNode =
    selectedNodeIds.length === 1 && selectedEdgeIds.length === 0
      ? document.nodes.find((entry) => entry.id === selectedNodeIds[0])
      : undefined;
  const singleEdge =
    selectedEdgeIds.length === 1 && selectedNodeIds.length === 0
      ? document.edges.find((entry) => entry.id === selectedEdgeIds[0])
      : undefined;
  const total = selectedNodeIds.length + selectedEdgeIds.length;

  if (total === 0) {
    return null;
  }

  const kindLabel =
    singleNode !== undefined
      ? "NODE"
      : singleEdge !== undefined
        ? "EDGE"
        : `${total} SELECTED`;
  const edgeSource =
    singleEdge !== undefined
      ? document.nodes.find((entry) => entry.id === singleEdge.source_node_id)
      : undefined;
  const edgeTarget =
    singleEdge !== undefined
      ? document.nodes.find((entry) => entry.id === singleEdge.target_node_id)
      : undefined;
  const summary =
    singleNode !== undefined
      ? `${displayRole(singleNode)} · ${singleNode.label}`
      : singleEdge !== undefined
        ? `${edgeSource?.label ?? singleEdge.source_node_id} → ${
            edgeTarget?.label ?? singleEdge.target_node_id
          }`
        : `${total} selected`;

  return (
    <aside
      aria-label="Selection inspector"
      className="flex w-80 shrink-0 flex-col overflow-hidden border-l border-outline-variant bg-surface-container-lowest"
    >
      <div className="flex shrink-0 flex-col gap-1.5 border-b border-outline-variant bg-surface-container-low px-4 py-2">
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-1.5">
            <span className="text-primary" aria-hidden="true">
              <TuneIcon />
            </span>
            <Text as="h2" variant="label-md" className="truncate text-on-surface">
              Selection inspector
            </Text>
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
        <div className="flex items-center justify-between gap-1.5 rounded-lg border border-outline-variant bg-surface-container-lowest px-2 py-1">
          <div className="flex min-w-0 items-center gap-1.5 font-mono text-mono-sm text-on-surface">
            <span
              className={
                singleEdge !== undefined
                  ? "shrink-0 rounded-sm bg-info-container px-1.5 py-0.5 font-mono text-mono-xs font-medium text-on-info-container"
                  : "shrink-0 rounded-sm bg-primary/10 px-1.5 py-0.5 font-mono text-mono-xs font-medium text-primary"
              }
            >
              {kindLabel}
            </span>
            <span className="truncate">{summary}</span>
          </div>
          {singleEdge !== undefined ? (
            <button
              type="button"
              onClick={() =>
                onSetEdge(singleEdge.id, {
                  source_node_id: singleEdge.target_node_id,
                  target_node_id: singleEdge.source_node_id,
                })
              }
              className="shrink-0 rounded border border-outline-variant bg-surface-container-low px-1.5 py-0.5 font-mono text-mono-xs text-primary motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
            >
              ⇄ Flip
            </button>
          ) : null}
        </div>
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 py-3">
        {singleNode !== undefined ? (
          <NodeInspector
            node={singleNode}
            document={document}
            onSetNode={(patch, options) =>
              onSetNode(singleNode.id, patch, options)
            }
            onDeleteEdge={(edgeId) => onDeleteEdges([edgeId])}
            onSelectEdge={onSelectEdge}
            onConnect={(targetId) => onConnect(singleNode.id, targetId)}
          />
        ) : null}

        {singleEdge !== undefined ? (
          <EdgeInspector
            edge={singleEdge}
            onSetEdge={(patch, options) =>
              onSetEdge(singleEdge.id, patch, options)
            }
          />
        ) : null}

        {singleNode === undefined && singleEdge === undefined ? (
          <BulkInspector
            selection={{ nodes: selectedNodeIds, edges: selectedEdgeIds }}
            onDeleteSelected={onDeleteSelected}
            onClose={onClose}
          />
        ) : null}
      </div>

      {singleNode !== undefined ? (
        <div className="flex shrink-0 items-center justify-between gap-2 border-t border-outline-variant bg-surface-container-low px-4 py-2">
          <button
            type="button"
            onClick={() => onDeleteNodes([singleNode.id])}
            className="font-label text-label-sm text-error motion-state hover:underline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
          >
            Delete component
          </button>
          <span className="truncate font-mono text-mono-sm text-on-surface-variant">
            id: {singleNode.id}
          </span>
        </div>
      ) : singleEdge !== undefined ? (
        <div className="flex shrink-0 items-center justify-between gap-2 border-t border-outline-variant bg-surface-container-low px-4 py-2">
          <button
            type="button"
            onClick={() => onDeleteEdges([singleEdge.id])}
            className="font-label text-label-sm text-error motion-state hover:underline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
          >
            Delete edge
          </button>
          <span className="truncate font-mono text-mono-sm text-on-surface-variant">
            id: {singleEdge.id}
          </span>
        </div>
      ) : null}
    </aside>
  );
}
