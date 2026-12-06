import type {
  GraphEdge,
  GraphNode,
  NodePosition,
  NodeRole,
} from "../../contracts";
import {
  createEdge,
  createNode,
  insertEdge,
  insertNode,
  moveNode,
  nextPosition,
  removeEdges,
  removeNodes,
  setEdge,
  setNode,
  type CanvasHighlight,
} from "../../lib/graph";
import type { Workbench } from "../../lib/useWorkbench";
import { ArchitectureCanvas } from "./ArchitectureCanvas";
import type { CanvasSelection } from "./adapter";
import { CanvasGate } from "./CanvasGate";
import { EdgeLegend } from "./EdgeLegend";
import { RolePalette } from "./RolePalette";
import { SelectionInspector } from "./SelectionInspector";

export interface ArchitectureEditorProps {
  workbench: Workbench;
  selection: CanvasSelection | null;
  highlight: CanvasHighlight;
  onSelectionChange: (selection: CanvasSelection | null) => void;
}

export function ArchitectureEditor({
  workbench,
  selection,
  highlight,
  onSelectionChange,
}: ArchitectureEditorProps) {
  const { graph, updateGraph } = workbench;

  function addNode(
    role: NodeRole,
    custom?: { customRoleName: string; label: string },
  ): void {
    const node = createNode(graph.document, role, {
      customRoleName: custom?.customRoleName,
      label: custom?.label,
    });
    updateGraph((state) => insertNode(state, node, nextPosition(state)));
    onSelectionChange({ kind: "node", id: node.id });
  }

  function connect(sourceId: string, targetId: string): void {
    const edge = createEdge(graph.document, sourceId, targetId);
    updateGraph((state) => insertEdge(state, edge));
    onSelectionChange({ kind: "edge", id: edge.id });
  }

  function deleteNodes(nodeIds: string[]): void {
    updateGraph((state) => removeNodes(state, nodeIds));
    if (selection?.kind === "node" && nodeIds.includes(selection.id)) {
      onSelectionChange(null);
    }
  }

  function deleteEdges(edgeIds: string[]): void {
    updateGraph((state) => removeEdges(state, edgeIds));
    if (selection?.kind === "edge" && edgeIds.includes(selection.id)) {
      onSelectionChange(null);
    }
  }

  return (
    <div className="flex min-h-0 flex-1">
      <div className="relative min-w-0 flex-1">
        <ArchitectureCanvas
          document={graph.document}
          layout={graph.layout}
          selection={selection}
          highlight={highlight}
          onSelect={onSelectionChange}
          onMoveNode={(nodeId: string, position: NodePosition) =>
            updateGraph((state) => moveNode(state, nodeId, position))
          }
          onConnect={connect}
          onDeleteNodes={deleteNodes}
          onDeleteEdges={deleteEdges}
        />

        {graph.document.nodes.length === 0 ? (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center p-8">
            <p className="max-w-xs rounded-lg border border-dashed border-outline bg-surface-container-lowest/90 px-4 py-3 text-center font-body text-body-sm text-on-surface-variant">
              Add a component from the palette, then connect two components to
              satisfy the architecture gate.
            </p>
          </div>
        ) : null}

        <RolePalette className="absolute left-3 top-3 z-10" onAdd={addNode} />
        <CanvasGate
          gate={workbench.session?.gates.phase_3}
          className="absolute bottom-3 left-3 z-10"
        />
        <EdgeLegend className="absolute bottom-3 right-3 z-10" />
      </div>

      {selection ? (
        <SelectionInspector
          document={graph.document}
          selection={selection}
          onSetNode={(nodeId: string, patch: Partial<GraphNode>) =>
            updateGraph((state) => setNode(state, nodeId, patch))
          }
          onSetEdge={(edgeId: string, patch: Partial<GraphEdge>) =>
            updateGraph((state) => setEdge(state, edgeId, patch))
          }
          onDeleteNode={(nodeId: string) => deleteNodes([nodeId])}
          onDeleteEdge={(edgeId: string) => deleteEdges([edgeId])}
          onConnect={connect}
          onClose={() => onSelectionChange(null)}
        />
      ) : null}
    </div>
  );
}
