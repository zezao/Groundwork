import {
  Background,
  BackgroundVariant,
  Controls,
  ReactFlow,
  applyEdgeChanges,
  applyNodeChanges,
  type Connection,
  type EdgeTypes,
  type NodeTypes,
  type OnEdgesChange,
  type OnNodesChange,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import { useCallback, useEffect, useMemo, useState } from "react";

import type { GraphDocument, GraphLayout, NodePosition } from "../../contracts";
import type { CanvasHighlight } from "../../lib/graph";
import {
  toFlowEdges,
  toFlowNodes,
  type CanvasFlowEdge,
  type CanvasNode,
  type CanvasSelection,
} from "./adapter";
import { FlowEdge } from "./FlowEdge";
import { NodeCard } from "./NodeCard";

const nodeTypes: NodeTypes = { groundwork: NodeCard };
const edgeTypes: EdgeTypes = { groundwork: FlowEdge };

export interface ArchitectureCanvasProps {
  document: GraphDocument;
  layout: GraphLayout;
  selection: CanvasSelection | null;
  highlight: CanvasHighlight;
  onSelect: (selection: CanvasSelection | null) => void;
  onMoveNode: (nodeId: string, position: NodePosition) => void;
  onConnect: (sourceId: string, targetId: string) => void;
  onDeleteNodes: (nodeIds: string[]) => void;
  onDeleteEdges: (edgeIds: string[]) => void;
}

export function ArchitectureCanvas({
  document,
  layout,
  selection,
  highlight,
  onSelect,
  onMoveNode,
  onConnect,
  onDeleteNodes,
  onDeleteEdges,
}: ArchitectureCanvasProps) {
  const derivedNodes = useMemo(
    () => toFlowNodes(document, layout, selection, highlight),
    [document, layout, selection, highlight],
  );
  const derivedEdges = useMemo(
    () => toFlowEdges(document, selection, highlight),
    [document, selection, highlight],
  );
  const [flowNodes, setFlowNodes] = useState<CanvasNode[]>(derivedNodes);
  const [flowEdges, setFlowEdges] = useState<CanvasFlowEdge[]>(derivedEdges);

  useEffect(() => {
    setFlowNodes(derivedNodes);
  }, [derivedNodes]);

  useEffect(() => {
    setFlowEdges(derivedEdges);
  }, [derivedEdges]);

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
      onNodeDragStop={(_, node) => onMoveNode(node.id, node.position)}
      onConnect={handleConnect}
      onNodesDelete={(nodes) => onDeleteNodes(nodes.map((node) => node.id))}
      onEdgesDelete={(edges) => onDeleteEdges(edges.map((edge) => edge.id))}
      onNodeClick={(_, node) => onSelect({ kind: "node", id: node.id })}
      onEdgeClick={(_, edge) => onSelect({ kind: "edge", id: edge.id })}
      onPaneClick={() => onSelect(null)}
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
      <Controls showInteractive={false} position="top-right" />
    </ReactFlow>
  );
}
