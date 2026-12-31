import {
  BaseEdge,
  EdgeLabelRenderer,
  type EdgeProps,
} from "@xyflow/react";

import {
  edgeDashArray,
  edgeStrokeColor,
  type CanvasFlowEdge,
} from "./adapter";
import { edgePath } from "./edgeGeometry";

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
  const pattern = edge.interaction_pattern;
  const color = edgeStrokeColor(Boolean(selected), highlighted, pattern);
  const { path, labelX, labelY } = edgePath({
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    laneOffset: data?.parallelOffset ?? 0,
    labelOffset: data?.labelOffset ?? 0,
    laneNormal: data?.laneNormal ?? undefined,
  });

  const labelClasses =
    selected === true
      ? "rounded-full border border-primary bg-primary px-2 py-0.5 text-on-primary shadow-sm"
      : highlighted
        ? "rounded-sm bg-surface-container-low px-1.5 py-0.5 text-info"
        : "rounded-sm bg-surface-container-low px-1.5 py-0.5 text-on-surface-variant";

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
            className={`pointer-events-none absolute whitespace-nowrap font-mono text-mono-sm ${labelClasses}`}
            style={{
              transform: `translate(-50%, -50%) translate(${labelX}px, ${
                labelY - 14
              }px)`,
              color: selected ? undefined : color,
            }}
          >
            {edge.label}
          </div>
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}
