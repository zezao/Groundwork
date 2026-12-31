import {
  Background,
  BackgroundVariant,
  Controls,
  ReactFlow,
  ReactFlowProvider,
  SelectionMode,
  applyEdgeChanges,
  applyNodeChanges,
  useStoreApi,
  type Connection,
  type EdgeTypes,
  type NodeTypes,
  type OnEdgesChange,
  type OnNodesChange,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";

import type { GraphDocument, GraphLayout, NodePosition } from "../../contracts";
import type { CanvasHighlight } from "../../lib/graph";
import {
  EMPTY_SELECTION,
  applySelectionTarget,
  keyboardSelectionTarget,
  preserveEdgeSelection,
  toFlowEdges,
  toFlowNodes,
  type CanvasFlowEdge,
  type CanvasNode,
  type CanvasSelectionState,
} from "./adapter";
import { FlowEdge } from "./FlowEdge";
import { NodeCard } from "./NodeCard";

const nodeTypes: NodeTypes = { groundwork: NodeCard };
const edgeTypes: EdgeTypes = { groundwork: FlowEdge };

export interface ArchitectureCanvasProps {
  document: GraphDocument;
  layout: GraphLayout;
  selection: CanvasSelectionState;
  highlight: CanvasHighlight;
  onSelectionChange: (selection: CanvasSelectionState) => void;
  onMoveNodes: (moves: Array<{ id: string; position: NodePosition }>) => void;
  onConnect: (sourceId: string, targetId: string) => void;
  onDeleteNodes: (nodeIds: string[]) => void;
  onDeleteEdges: (edgeIds: string[]) => void;
}

export function ArchitectureCanvas(props: ArchitectureCanvasProps) {
  return (
    <ReactFlowProvider>
      <CanvasInner {...props} />
    </ReactFlowProvider>
  );
}

function positionsFromNodes(nodes: CanvasNode[]): Record<string, NodePosition> {
  return Object.fromEntries(
    nodes.map((node) => [node.id, { x: node.position.x, y: node.position.y }]),
  );
}

function samePositions(
  left: Record<string, NodePosition>,
  right: Record<string, NodePosition>,
): boolean {
  const leftKeys = Object.keys(left);
  if (leftKeys.length !== Object.keys(right).length) {
    return false;
  }
  return leftKeys.every((id) => {
    const first = left[id];
    const second = right[id];
    return (
      first !== undefined &&
      second !== undefined &&
      first.x === second.x &&
      first.y === second.y
    );
  });
}

function CanvasInner({
  document,
  layout,
  selection,
  highlight,
  onSelectionChange,
  onMoveNodes,
  onConnect,
  onDeleteNodes,
  onDeleteEdges,
}: ArchitectureCanvasProps) {
  const store = useStoreApi();
  const derivedNodes = useMemo(
    () => toFlowNodes(document, layout, null, highlight, selection.nodes),
    [document, layout, selection.nodes, highlight],
  );
  const [flowNodes, setFlowNodes] = useState<CanvasNode[]>(derivedNodes);
  const [livePositions, setLivePositions] = useState(() =>
    positionsFromNodes(derivedNodes),
  );
  const liveLayout = useMemo<GraphLayout>(
    () => ({
      schema_version: layout.schema_version,
      positions: livePositions,
    }),
    [livePositions, layout.schema_version],
  );
  const derivedEdges = useMemo(
    () =>
      toFlowEdges(document, null, highlight, selection.edges, liveLayout),
    [document, liveLayout, selection.edges, highlight],
  );
  const [flowEdges, setFlowEdges] = useState<CanvasFlowEdge[]>(derivedEdges);
  /*
   * Tracks the last committed edge selection. React Flow emits selection
   * changes before the pointer is released, so refreshes that do not come
   * from a selection commit must preserve the live `selected` flags; a new
   * `selection.edges` commit replaces the edges wholesale.
   */
  const selectionEdgesRef = useRef(selection.edges);

  useEffect(() => {
    setFlowNodes(derivedNodes);
  }, [derivedNodes]);

  /*
   * Keep `livePositions` stable when only selection flags change, so a box
   * selection does not rebuild edges on every node React Flow marks selected.
   */
  useEffect(() => {
    const next = positionsFromNodes(flowNodes);
    setLivePositions((current) =>
      samePositions(current, next) ? current : next,
    );
  }, [flowNodes]);

  useEffect(() => {
    const selectionEdgesChanged = selectionEdgesRef.current !== selection.edges;
    selectionEdgesRef.current = selection.edges;
    setFlowEdges((current) =>
      selectionEdgesChanged
        ? derivedEdges
        : preserveEdgeSelection(derivedEdges, current),
    );
  }, [derivedEdges, selection.edges]);

  const handleNodesChange: OnNodesChange<CanvasNode> = useCallback(
    (changes) => {
      setFlowNodes((nodes) => applyNodeChanges(changes, nodes));
    },
    [],
  );

  const handleEdgesChange: OnEdgesChange<CanvasFlowEdge> = useCallback(
    (changes) => {
      setFlowEdges((edges) => applyEdgeChanges(changes, edges));
    },
    [],
  );

  /*
   * Selection is driven by explicit clicks rather than React Flow's
   * `onSelectionChange` callback. The callback fires while the controlled
   * `selected` props are syncing and would otherwise fight the inspector's
   * selection state. Ctrl/Cmd (or Meta) toggles one element in the set.
   */
  const handleNodeClick = useCallback(
    (event: MouseEvent, node: CanvasNode) => {
      onSelectionChange(
        applySelectionTarget(
          selection,
          { kind: "node", id: node.id },
          event.ctrlKey || event.metaKey,
        ),
      );
    },
    [onSelectionChange, selection],
  );

  const handleEdgeClick = useCallback(
    (event: MouseEvent, edge: CanvasFlowEdge) => {
      onSelectionChange(
        applySelectionTarget(
          selection,
          { kind: "edge", id: edge.id },
          event.ctrlKey || event.metaKey,
        ),
      );
    },
    [onSelectionChange, selection],
  );

  const handleSelectionEnd = useCallback(() => {
    const state = store.getState();
    onSelectionChange({
      nodes: state.nodes.filter((node) => node.selected).map((node) => node.id),
      edges: state.edges.filter((edge) => edge.selected).map((edge) => edge.id),
    });
    store.setState({ userSelectionRect: null, userSelectionActive: false });
  }, [store, onSelectionChange]);

  /*
   * React Flow makes node and edge wrappers focusable and toggles its own
   * selection flags on Enter/Space, but the Selection Inspector opens only
   * from application-level selection. Forward keyboard activation through
   * the same modifier-aware selection a click uses: plain activation selects
   * the focused element, Ctrl/Cmd+Enter toggles it in the current selection
   * (spec §4: expose accessible keyboard and selection behavior for core
   * operations). Run in the capture phase so a held key's repeats are
   * swallowed before React Flow's own wrapper handler sees them; a toggle
   * must fire once per press, not undo itself on repeat.
   */
  const handleKeyDownCapture = useCallback(
    (event: KeyboardEvent<HTMLDivElement>) => {
      const target = keyboardSelectionTarget(event);
      if (target === null) {
        return;
      }
      event.preventDefault();
      if (event.repeat) {
        event.stopPropagation();
        return;
      }
      onSelectionChange(
        applySelectionTarget(
          selection,
          target,
          event.ctrlKey || event.metaKey,
        ),
      );
    },
    [onSelectionChange, selection],
  );

  useEffect(() => {
    const clearStaleSelectionRect = () => {
      if (store.getState().userSelectionRect) {
        store.setState({ userSelectionRect: null, userSelectionActive: false });
      }
    };
    window.addEventListener("pointerup", clearStaleSelectionRect);
    window.addEventListener("pointercancel", clearStaleSelectionRect);
    return () => {
      window.removeEventListener("pointerup", clearStaleSelectionRect);
      window.removeEventListener("pointercancel", clearStaleSelectionRect);
    };
  }, [store]);

  const handleNodeDragStart = useCallback(
    (_: unknown, node: CanvasNode) => {
      if (!selection.nodes.includes(node.id)) {
        onSelectionChange(EMPTY_SELECTION);
      }
    },
    [onSelectionChange, selection.nodes],
  );

  const handleNodeDragStop = useCallback(
    (_: unknown, node: CanvasNode) => {
      const moved = store
        .getState()
        .nodes.filter((entry) => entry.selected || entry.id === node.id);
      onMoveNodes(
        moved.map((entry) => ({ id: entry.id, position: entry.position })),
      );
    },
    [store, onMoveNodes],
  );

  const handleConnect = useCallback(
    (connection: Connection) => {
      if (
        connection.source &&
        connection.target &&
        connection.source !== connection.target
      ) {
        onConnect(connection.source, connection.target);
      }
    },
    [onConnect],
  );

  return (
    <ReactFlow<CanvasNode, CanvasFlowEdge>
      nodes={flowNodes}
      edges={flowEdges}
      nodeTypes={nodeTypes}
      edgeTypes={edgeTypes}
      onNodesChange={handleNodesChange}
      onEdgesChange={handleEdgesChange}
      onKeyDownCapture={handleKeyDownCapture}
      onNodeClick={handleNodeClick}
      onEdgeClick={handleEdgeClick}
      onPaneClick={() => onSelectionChange(EMPTY_SELECTION)}
      onSelectionEnd={handleSelectionEnd}
      onNodeDragStart={handleNodeDragStart}
      onNodeDragStop={handleNodeDragStop}
      onConnect={handleConnect}
      onNodesDelete={(nodes) => onDeleteNodes(nodes.map((node) => node.id))}
      onEdgesDelete={(edges) => onDeleteEdges(edges.map((edge) => edge.id))}
      isValidConnection={(connection) =>
        Boolean(
          connection.source &&
            connection.target &&
            connection.source !== connection.target,
        )
      }
      fitView
      fitViewOptions={{ padding: 0.3 }}
      minZoom={0.25}
      maxZoom={1.75}
      deleteKeyCode={["Backspace", "Delete"]}
      /* Clicking selects; dragging a node moves it without opening the
       * Selection Inspector. Separate click from drag with a small threshold. */
      selectNodesOnDrag={false}
      nodeDragThreshold={4}
      nodeClickDistance={4}
      /* Two-finger trackpad scrolling pans; pinch or Ctrl/Cmd+scroll zooms.
       * Left-drag box-selects; the middle mouse button pans. */
      panOnScroll
      panOnDrag={[1]}
      selectionOnDrag
      selectionMode={SelectionMode.Partial}
      selectionKeyCode={null}
      multiSelectionKeyCode={["Control", "Meta"]}
      nodesDraggable
      nodesConnectable
      elementsSelectable
      className="gw-flow"
    >
      <Background
        variant={BackgroundVariant.Dots}
        gap={24}
        size={1}
        color="var(--gw-outline-variant)"
      />
      <Controls showInteractive={false} position="bottom-right" />
    </ReactFlow>
  );
}
