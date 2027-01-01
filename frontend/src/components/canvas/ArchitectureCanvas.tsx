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

import { useCallback, useEffect, useMemo, useRef, useState, type FocusEvent, type KeyboardEvent, type MouseEvent } from "react";

import type { GraphDocument, GraphLayout, NodePosition } from "../../contracts";
import type { CanvasHighlight } from "../../lib/graph";
import {
  EMPTY_SELECTION,
  applySelectionTarget,
  canvasElementTarget,
  computePortLayout,
  keyboardSelectionTarget,
  preserveEdgeSelection,
  preserveNodeMeasurements,
  sourceHandleId,
  targetHandleId,
  toFlowEdges,
  toFlowNodes,
  type CanvasFlowEdge,
  type CanvasNode,
  type CanvasSelectionState,
  type CanvasSelectionTarget,
  type NodeSizeMap,
} from "./adapter";
import {
  CanvasSpotlightContext,
  resolveSpotlight,
} from "./canvasSpotlight";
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

function sameNodeSizes(left: NodeSizeMap, right: NodeSizeMap): boolean {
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
      first.width === second.width &&
      first.height === second.height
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
  const [nodeSizes, setNodeSizes] = useState<NodeSizeMap>({});
  const [hovered, setHovered] = useState<CanvasSelectionTarget | null>(null);
  const [focused, setFocused] = useState<CanvasSelectionTarget | null>(null);
  const pointerDownRef = useRef(false);
  /*
   * Port handles stay keyed to the committed layout while a node is dragged:
   * React Flow moves the handle DOM with the node, so edges follow the drag
   * without switching to handles that are not rendered yet. The new layout
   * re-slots ports once the drag commits.
   */
  const portLayout = useMemo(
    () => computePortLayout(document, layout, nodeSizes),
    [document, layout, nodeSizes],
  );
  const derivedNodes = useMemo(
    () =>
      toFlowNodes(document, layout, null, highlight, selection.nodes, {
        nodeSizes,
        portLayout,
      }),
    [document, layout, selection.nodes, highlight, nodeSizes, portLayout],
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
      toFlowEdges(
        document,
        null,
        highlight,
        selection.edges,
        liveLayout,
        { nodeSizes, portLayout },
      ),
    [document, liveLayout, selection.edges, highlight, nodeSizes, portLayout],
  );
  const [flowEdges, setFlowEdges] = useState<CanvasFlowEdge[]>(derivedEdges);
  /*
   * Tracks the last committed edge selection. React Flow emits selection
   * changes before the pointer is released, so refreshes that do not come
   * from a selection commit must preserve the live `selected` flags; a new
   * `selection.edges` commit replaces the edges wholesale.
   */
  const selectionEdgesRef = useRef(selection.edges);
  const selectionFocus = useMemo<CanvasSelectionTarget | null>(() => {
    if (selection.nodes.length + selection.edges.length !== 1) {
      return null;
    }
    if (selection.nodes.length === 1) {
      return { kind: "node", id: selection.nodes[0] as string };
    }
    return { kind: "edge", id: selection.edges[0] as string };
  }, [selection.nodes, selection.edges]);
  const spotlight = useMemo(
    () =>
      resolveSpotlight(document, {
        hovered,
        focused,
        selection: selectionFocus,
      }),
    [document, hovered, focused, selectionFocus],
  );

  useEffect(() => {
    const readNodeSizes = () => {
      const lookup = store.getState().nodeLookup;
      const next: NodeSizeMap = {};
      for (const node of document.nodes) {
        const measured = lookup.get(node.id)?.measured;
        const width = measured?.width;
        const height = measured?.height;
        if (
          typeof width === "number" &&
          width > 0 &&
          typeof height === "number" &&
          height > 0
        ) {
          next[node.id] = { width, height };
        }
      }
      setNodeSizes((current) =>
        sameNodeSizes(current, next) ? current : next,
      );
    };
    readNodeSizes();
    return store.subscribe(readNodeSizes);
  }, [store, document.nodes]);

  useEffect(() => {
    setFlowNodes((current) =>
      preserveNodeMeasurements(derivedNodes, current),
    );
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
      if (event.key === "Escape") {
        setHovered(null);
        setFocused(null);
        if (selection.nodes.length > 0 || selection.edges.length > 0) {
          onSelectionChange(EMPTY_SELECTION);
        }
        event.stopPropagation();
        return;
      }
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

  const handleFocusCapture = useCallback(
    (event: FocusEvent<HTMLDivElement>) => {
      if (pointerDownRef.current) {
        return;
      }
      const element = event.target;
      if (
        !(element instanceof Element) ||
        !element.matches(":focus-visible")
      ) {
        return;
      }
      const target = canvasElementTarget(element);
      if (target !== null) {
        setFocused(target);
      }
    },
    [],
  );

  const handleBlurCapture = useCallback(
    (event: FocusEvent<HTMLDivElement>) => {
      const target = canvasElementTarget(event.target);
      if (target === null) {
        return;
      }
      setFocused((current) =>
        current !== null &&
        current.kind === target.kind &&
        current.id === target.id
          ? null
          : current,
      );
    },
    [],
  );

  useEffect(() => {
    const clearStaleSelectionRect = () => {
      pointerDownRef.current = false;
      if (store.getState().userSelectionRect) {
        store.setState({ userSelectionRect: null, userSelectionActive: false });
      }
    };
    window.addEventListener("pointerup", clearStaleSelectionRect);
    window.addEventListener("pointercancel", clearStaleSelectionRect);
    window.addEventListener("mouseup", clearStaleSelectionRect);
    window.addEventListener("touchend", clearStaleSelectionRect);
    window.addEventListener("touchcancel", clearStaleSelectionRect);
    window.addEventListener("blur", clearStaleSelectionRect);
    return () => {
      window.removeEventListener("pointerup", clearStaleSelectionRect);
      window.removeEventListener("pointercancel", clearStaleSelectionRect);
      window.removeEventListener("mouseup", clearStaleSelectionRect);
      window.removeEventListener("touchend", clearStaleSelectionRect);
      window.removeEventListener("touchcancel", clearStaleSelectionRect);
      window.removeEventListener("blur", clearStaleSelectionRect);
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

  const connectNodes = useCallback(
    (sourceId: string, targetId: string) => {
      if (sourceId !== "" && targetId !== "" && sourceId !== targetId) {
        onConnect(sourceId, targetId);
      }
    },
    [onConnect],
  );

  const handleConnect = useCallback(
    (connection: Connection) => {
      if (connection.source && connection.target) {
        connectNodes(connection.source, connection.target);
      }
    },
    [connectNodes],
  );

  return (
    <CanvasSpotlightContext.Provider value={spotlight}>
      <ReactFlow<CanvasNode, CanvasFlowEdge>
        nodes={flowNodes}
        edges={flowEdges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onNodesChange={handleNodesChange}
        onEdgesChange={handleEdgesChange}
        onKeyDownCapture={handleKeyDownCapture}
        onFocusCapture={handleFocusCapture}
        onBlurCapture={handleBlurCapture}
        onMouseDownCapture={() => {
          pointerDownRef.current = true;
          setFocused(null);
        }}
        onNodeClick={handleNodeClick}
        onEdgeClick={handleEdgeClick}
        onNodeMouseEnter={(_event, node) =>
          setHovered({ kind: "node", id: node.id })
        }
        onNodeMouseLeave={(_event, node) =>
          setHovered((current) =>
            current !== null &&
            current.kind === "node" &&
            current.id === node.id
              ? null
              : current,
          )
        }
        onEdgeMouseEnter={(_event, edge) =>
          setHovered({ kind: "edge", id: edge.id })
        }
        onEdgeMouseLeave={(_event, edge) =>
          setHovered((current) =>
            current !== null &&
            current.kind === "edge" &&
            current.id === edge.id
              ? null
              : current,
          )
        }
        onPaneClick={() => {
          setFocused(null);
          setHovered(null);
          onSelectionChange(EMPTY_SELECTION);
        }}
        onSelectionEnd={handleSelectionEnd}
        onNodeDragStart={handleNodeDragStart}
        onNodeDragStop={handleNodeDragStop}
        onConnect={handleConnect}
        onConnectEnd={(_event, state) => {
          if (state.isValid === true) {
            return;
          }
          const fromNode = state.fromNode;
          const toNode = state.toNode;
          const fromHandle = state.fromHandle;
          const toHandle = state.toHandle;
          if (
            fromNode === null ||
            toNode === null ||
            fromHandle === null ||
            toHandle === null ||
            fromNode.id === toNode.id
          ) {
            return;
          }
          const oppositeHandleTypes =
            (fromHandle.type === "source" && toHandle.type === "target") ||
            (fromHandle.type === "target" && toHandle.type === "source");
          const toVisibleHandle =
            toHandle.id === targetHandleId("left") ||
            toHandle.id === sourceHandleId("right");
          /*
           * Reject same-type drops when React Flow actually found a visible
           * handle. A hidden routing port on the destination node can be
           * either type, so for those the drag origin alone decides direction.
           */
          if (toVisibleHandle && !oppositeHandleTypes) {
            return;
          }
          /*
           * Hidden routing ports can be the nearest handle within React
           * Flow's connection radius, which rejects the drop because they are
           * not connectable. Fall back to the node under the pointer and
           * preserve the source/target direction from the drag origin.
           */
          if (fromHandle.type === "target") {
            connectNodes(toNode.id, fromNode.id);
          } else {
            connectNodes(fromNode.id, toNode.id);
          }
        }}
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
    </CanvasSpotlightContext.Provider>
  );
}
