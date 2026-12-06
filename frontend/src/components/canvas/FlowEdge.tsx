import {
  BaseEdge,
  EdgeLabelRenderer,
  getBezierPath,
  type EdgeProps,
} from "@xyflow/react";

import {
  edgeDashArray,
  edgeStrokeColor,
  type CanvasFlowEdge,
} from "./adapter";

export function FlowEdge({
  id,
  data,
  selected,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  markerEnd,
}: EdgeProps<CanvasFlowEdge>) {
  const edge = data?.edge;
  if (edge === undefined) {
    return null;
  }
  const highlighted = data?.highlighted === true;
  const color = edgeStrokeColor(Boolean(selected), highlighted);
  const pattern = edge.interaction_pattern;
  const [path, labelX, labelY] = getBezierPath({
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
  });

  return (
    <>
      <BaseEdge
        id={id}
        path={path}
        markerEnd={markerEnd}
        style={{
          stroke: color,
          strokeWidth: selected || highlighted ? 2.4 : 1.8,
          strokeDasharray: edgeDashArray(pattern),
          strokeLinecap: pattern === "streaming" ? "round" : undefined,
        }}
      />
      {edge.label ? (
        <EdgeLabelRenderer>
          <div
            className="pointer-events-none absolute rounded-full border border-outline-variant bg-surface-container-lowest px-1.5 py-0.5 font-mono text-mono-sm text-on-surface-variant"
            style={{
              transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`,
            }}
          >
            {edge.label}
          </div>
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}
