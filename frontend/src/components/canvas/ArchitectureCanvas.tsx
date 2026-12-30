import {
  Background,
  BackgroundVariant,
  Controls,
  Panel,
  ReactFlow,
  ReactFlowProvider,
  SelectionMode,
  applyEdgeChanges,
  applyNodeChanges,
  useReactFlow,
  useStoreApi,
  type Connection,
  type EdgeTypes,
  type NodeTypes,
  type OnEdgesChange,
  type OnNodesChange,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type MouseEvent,
} from "react";

import type { GraphDocument, GraphLayout, NodePosition } from "../../contracts";
import type { CanvasHighlight } from "../../lib/graph";
import { Button } from "../Button";
import {
  EMPTY_SELECTION,
  toFlowEdges,
  toFlowNodes,
  type CanvasFlowEdge,
  type CanvasNode,
  type CanvasSelectionState,
} from "./adapter";
import { autoArrangePositions } from "./autoLayout";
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
  const { fitView } = useReactFlow<CanvasNode, CanvasFlowEdge>();
  const pendingFitRef = useRef(false);
  const derivedNodes = useMemo(
    () => toFlowNodes(document, layout, null, highlight, selection.nodes),
    [document, layout, selection.nodes, highlight],
  );
  const derivedEdges = useMemo(
    () => toFlowEdges(document, null, highlight, selection.edges),
    [document, selection.edges, highlight],
  );
  const [flowNodes, setFlowNodes] = useState<CanvasNode[]>(derivedNodes);
  const [flowEdges, setFlowEdges] = useState<CanvasFlowEdge[]>(derivedEdges);

  useEffect(() => {
    setFlowNodes(derivedNodes);
  }, [derivedNodes]);

  useEffect(() => {
    setFlowEdges(derivedEdges);
  }, [derivedEdges]);

  useEffect(() => {
    if (!pendingFitRef.current || flowNodes !== derivedNodes) {
      return;
    }
    pendingFitRef.current = false;
    if (flowNodes.length > 0) {
      void fitView({ padding: 0.3 });
    }
  }, [derivedNodes, fitView, flowNodes]);

  const handleAutoArrange = useCallback(() => {
    const moves = autoArrangePositions(document, layout.positions);
    if (moves.length === 0) {
      return;
    }
    const changed = moves.some(({ id, position }) => {
      const current = layout.positions[id];
      return (
        current === undefined ||
        current.x !== position.x ||
        current.y !== position.y
      );
    });
    if (!changed) {
      void fitView({ padding: 0.3 });
      return;
    }
    pendingFitRef.current = true;
    onMoveNodes(moves);
  }, [document, fitView, layout.positions, onMoveNodes]);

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
      if (event.ctrlKey || event.metaKey) {
        const alreadySelected = selection.nodes.includes(node.id);
        onSelectionChange({
          nodes: alreadySelected
            ? selection.nodes.filter((id) => id !== node.id)
            : [...selection.nodes, node.id],
          edges: selection.edges,
        });
        return;
      }
      onSelectionChange({ nodes: [node.id], edges: [] });
    },
    [onSelectionChange, selection.nodes, selection.edges],
  );

  const handleEdgeClick = useCallback(
    (event: MouseEvent, edge: CanvasFlowEdge) => {
      if (event.ctrlKey || event.metaKey) {
        const alreadySelected = selection.edges.includes(edge.id);
        onSelectionChange({
          nodes: selection.nodes,
          edges: alreadySelected
            ? selection.edges.filter((id) => id !== edge.id)
            : [...selection.edges, edge.id],
        });
        return;
      }
      onSelectionChange({ nodes: [], edges: [edge.id] });
    },
    [onSelectionChange, selection.nodes, selection.edges],
  );

  const handleSelectionEnd = useCallback(() => {
    const state = store.getState();
    onSelectionChange({
      nodes: state.nodes.filter((node) => node.selected).map((node) => node.id),
      edges: state.edges.filter((edge) => edge.selected).map((edge) => edge.id),
    });
    store.setState({ userSelectionRect: null, userSelectionActive: false });
  }, [store, onSelectionChange]);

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
      <Panel position="top-right">
        <div className="flex items-center rounded-xl border border-outline-variant bg-surface-container-lowest p-1 shadow-sm">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleAutoArrange}
            disabled={document.nodes.length === 0}
            title="Align components left to right by connection flow"
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <rect
                x="3"
                y="4"
                width="6"
                height="6"
                rx="1.5"
                stroke="currentColor"
                strokeWidth="1.8"
              />
              <rect
                x="15"
                y="3"
                width="6"
                height="7"
                rx="1.5"
                stroke="currentColor"
                strokeWidth="1.8"
              />
              <rect
                x="15"
                y="14"
                width="6"
                height="7"
                rx="1.5"
                stroke="currentColor"
                strokeWidth="1.8"
              />
              <path
                d="M9 7h6M9 7l4 10"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
            </svg>
            Auto-arrange
          </Button>
        </div>
      </Panel>
      <Controls showInteractive={false} position="bottom-right" />
    </ReactFlow>
  );
}
