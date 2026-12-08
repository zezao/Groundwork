import type { GraphEdge, GraphNode, NodeRole } from "../../contracts";
import {
  createEdge,
  createNode,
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
import type { Workbench } from "../../lib/useWorkbench";
import { ArchitectureCanvas } from "./ArchitectureCanvas";
import type { CanvasSelectionState } from "./adapter";
import { CanvasGate } from "./CanvasGate";
import { EdgeLegend } from "./EdgeLegend";
import { RolePalette } from "./RolePalette";
import { SelectionInspector } from "./SelectionInspector";

export interface ArchitectureEditorProps {
  workbench: Workbench;
  selection: CanvasSelectionState;
  highlight: CanvasHighlight;
  onSelectionChange: (selection: CanvasSelectionState) => void;
}

export function ArchitectureEditor({
  workbench,
  selection,
  highlight,
  onSelectionChange,
}: ArchitectureEditorProps) {
  const { graph, updateGraph } = workbench;
  const nodes = graph.document.nodes;
  const edges = graph.document.edges;

  function addNode(
    role: NodeRole,
    custom?: { customRoleName: string; label: string },
  ): void {
    const node = createNode(graph.document, role, {
      customRoleName: custom?.customRoleName,
      label: custom?.label,
    });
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
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 px-3 pb-1 pt-2">
          <RolePalette onAdd={addNode} />
          <span className="rounded-full border border-outline-variant bg-surface-container-lowest px-3 py-1 font-mono text-mono-sm text-on-surface-variant">
            {nodes.length} {nodes.length === 1 ? "node" : "nodes"} ·{" "}
            {edges.length} {edges.length === 1 ? "edge" : "edges"}
          </span>
        </div>

        <div className="relative min-h-0 flex-1 overflow-hidden">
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

          <CanvasGate
            gate={workbench.session?.gates.phase_3}
            className="absolute bottom-3 left-3 z-10"
          />
        </div>

        <div className="flex shrink-0 items-center justify-between gap-2 px-3 pb-2 pt-1">
          <EdgeLegend />
        </div>
      </div>

      {selection.nodes.length + selection.edges.length > 0 ? (
        <SelectionInspector
          document={graph.document}
          selectedNodeIds={selection.nodes}
          selectedEdgeIds={selection.edges}
          onSetNode={(nodeId: string, patch: Partial<GraphNode>) =>
            updateGraph((state) => setNode(state, nodeId, patch))
          }
          onSetEdge={(edgeId: string, patch: Partial<GraphEdge>) =>
            updateGraph((state) => setEdge(state, edgeId, patch))
          }
          onDeleteNodes={deleteNodes}
          onDeleteEdges={deleteEdges}
          onDeleteSelected={deleteSelected}
          onConnect={connect}
          onClose={() => onSelectionChange({ nodes: [], edges: [] })}
        />
      ) : null}
    </div>
  );
}
