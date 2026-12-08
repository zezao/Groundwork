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

  const labelClasses =
    selected === true
      ? "border-primary bg-primary text-on-primary"
      : highlighted
        ? "border-info bg-info-container text-on-info-container"
        : "border-outline-variant bg-surface-container-lowest text-on-surface-variant";

  return (
    <>
      {selected ? (
        <path
          d={path}
          fill="none"
          stroke="var(--gw-inverse-primary)"
          strokeWidth={8}
          strokeLinecap="round"
          opacity={0.55}
          aria-hidden="true"
        />
      ) : null}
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
            className={`pointer-events-none absolute rounded-full border px-2 py-0.5 font-mono text-mono-sm shadow-sm ${labelClasses}`}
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
