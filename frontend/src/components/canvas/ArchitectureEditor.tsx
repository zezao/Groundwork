import type { ReactNode } from "react";

import type { GraphEdge, GraphNode, NodeRole } from "../../contracts";
import {
  createEdge,
  createNode,
  gateMessage,
  type ComponentOptions,
  insertEdge,
  insertNode,
  moveNodes,
  nextPosition,
  removeEdges,
  removeNodes,
  setEdge,
  setNode,
  type CanvasHighlight,
} from "../../lib/graph";
import type { Workbench, SaveScheduleOptions } from "../../lib/useWorkbench";
import { ArchitectureCanvas } from "./ArchitectureCanvas";
import type { CanvasSelectionState } from "./adapter";
import { EdgeLegend } from "./EdgeLegend";
import { RolePalette } from "./RolePalette";
import { SelectionInspector } from "./SelectionInspector";

export interface ArchitectureEditorProps {
  workbench: Workbench;
  selection: CanvasSelectionState;
  highlight: CanvasHighlight;
  onSelectionChange: (selection: CanvasSelectionState) => void;
  header?: ReactNode;
}

export function ArchitectureEditor({
  workbench,
  selection,
  highlight,
  onSelectionChange,
  header,
}: ArchitectureEditorProps) {
  const { graph, updateGraph } = workbench;
  const nodes = graph.document.nodes;
  const phase3Gate = workbench.session?.gates.phase_3;
  /*
   * Once the first component exists the empty-canvas hint is gone, so the
   * unmet architecture gate stays readable as real text (not a tooltip) for
   * keyboard and screen reader users until the gate passes (§4).
   */
  const gateIssues =
    phase3Gate !== undefined && !phase3Gate.passed && nodes.length > 0
      ? phase3Gate.issues
      : null;

  function addNode(role: NodeRole, options?: ComponentOptions): void {
    const node = createNode(graph.document, role, options);
    updateGraph((state) => insertNode(state, node, nextPosition(state)));
    onSelectionChange({ nodes: [node.id], edges: [] });
  }

  function connect(sourceId: string, targetId: string): void {
    const edge = createEdge(graph.document, sourceId, targetId);
    updateGraph((state) => insertEdge(state, edge));
    onSelectionChange({ nodes: [], edges: [edge.id] });
  }

  function deleteNodes(nodeIds: string[]): void {
    const removed = new Set(nodeIds);
    updateGraph((state) => removeNodes(state, nodeIds));
    onSelectionChange({
      nodes: selection.nodes.filter((id) => !removed.has(id)),
      edges: selection.edges.filter((edgeId) => {
        const edge = graph.document.edges.find(
          (entry) => entry.id === edgeId,
        );
        return (
          edge !== undefined &&
          !removed.has(edge.source_node_id) &&
          !removed.has(edge.target_node_id)
        );
      }),
    });
  }

  function deleteEdges(edgeIds: string[]): void {
    updateGraph((state) => removeEdges(state, edgeIds));
    onSelectionChange({
      nodes: selection.nodes,
      edges: selection.edges.filter((id) => !edgeIds.includes(id)),
    });
  }

  function deleteSelected(): void {
    updateGraph((state) =>
      removeEdges(
        removeNodes(state, selection.nodes),
        selection.edges,
      ),
    );
    onSelectionChange({ nodes: [], edges: [] });
  }

  return (
    <div className="flex min-h-0 min-w-0 flex-1 overflow-hidden">
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        {header}
        <div className="@container flex shrink-0 justify-center px-3 pb-1 pt-2">
          <RolePalette onAdd={addNode} />
        </div>

        <div className="@container relative min-h-0 flex-1 overflow-hidden">
          <ArchitectureCanvas
            document={graph.document}
            layout={graph.layout}
            selection={selection}
            highlight={highlight}
            onSelectionChange={onSelectionChange}
            onMoveNodes={(moves) =>
              updateGraph((state) => moveNodes(state, moves))
            }
            onConnect={connect}
            onDeleteNodes={deleteNodes}
            onDeleteEdges={deleteEdges}
          />

          {nodes.length === 0 ? (
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center p-8">
              <p className="max-w-xs rounded-lg border border-dashed border-outline bg-surface-container-lowest/90 px-4 py-3 text-center font-body text-body-sm text-on-surface-variant">
                Add a component from the palette, then connect two components to
                satisfy the architecture gate.
              </p>
            </div>
          ) : null}

          {/*
           * Bottom-left overlay stack. It never intercepts pointer input, and
           * the legend collapses below the @md container width so it cannot
           * cover the bottom-right zoom controls at the 1280x720 minimum with
           * the drawer and inspector open.
           */}
          <div className="pointer-events-none absolute bottom-3 left-3 z-10 flex max-w-[calc(100%-1.5rem)] flex-col items-start gap-2">
            {gateIssues !== null ? (
              <div
                role="status"
                className="rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-1.5 shadow-sm"
              >
                <p className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
                  Architecture gate
                </p>
                <ul className="mt-0.5 flex list-disc flex-col gap-0.5 pl-4 font-body text-body-sm text-on-surface-variant">
                  {gateIssues.map((issue, index) => (
                    <li key={`${issue.code}-${index}`}>
                      {gateMessage(issue.code, issue.message)}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            <EdgeLegend className="hidden @md:block" />
          </div>
        </div>
      </div>

      {selection.nodes.length + selection.edges.length > 0 ? (
        <SelectionInspector
          document={graph.document}
          selectedNodeIds={selection.nodes}
          selectedEdgeIds={selection.edges}
          onSetNode={(
            nodeId: string,
            patch: Partial<GraphNode>,
            options?: SaveScheduleOptions,
          ) => updateGraph((state) => setNode(state, nodeId, patch), options)}
          onSetEdge={(
            edgeId: string,
            patch: Partial<GraphEdge>,
            options?: SaveScheduleOptions,
          ) => updateGraph((state) => setEdge(state, edgeId, patch), options)}
          onDeleteNodes={deleteNodes}
          onDeleteEdges={deleteEdges}
          onDeleteSelected={deleteSelected}
          onConnect={connect}
          onSelectEdge={(edgeId) => onSelectionChange({ nodes: [], edges: [edgeId] })}
          onClose={() => onSelectionChange({ nodes: [], edges: [] })}
        />
      ) : null}
    </div>
  );
}
