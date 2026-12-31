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
import { PresenceGlyph } from "./PresenceGlyph";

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
  const annotationCount = edge.annotations.filter(
    (annotation) => annotation.trim().length > 0,
  ).length;
  const hasPurpose = (edge.purpose ?? "").trim().length > 0;
  const presenceLabel = [
    hasPurpose ? "Has purpose" : null,
    annotationCount > 0
      ? `${annotationCount} ${annotationCount === 1 ? "annotation" : "annotations"}`
      : null,
  ]
    .filter((part): part is string => part !== null)
    .join(", ");
  const hasPresence = presenceLabel.length > 0;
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
      {edge.label || hasPresence ? (
        <EdgeLabelRenderer>
          <div
            className={`pointer-events-none absolute flex items-center gap-1 whitespace-nowrap font-mono text-mono-sm ${labelClasses}`}
            style={{
              transform: `translate(-50%, -50%) translate(${labelX}px, ${
                labelY - 14
              }px)`,
              color: selected ? undefined : color,
            }}
          >
            {edge.label ? <span>{edge.label}</span> : null}
            {hasPresence ? (
              <span
                className="inline-flex items-center gap-0.5"
                title={presenceLabel}
                aria-label={presenceLabel}
              >
                {hasPurpose ? <PresenceGlyph kind="purpose" size={12} /> : null}
                {annotationCount > 0 ? (
                  <>
                    <PresenceGlyph kind="note" size={12} />
                    {annotationCount}
                  </>
                ) : null}
              </span>
            ) : null}
          </div>
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}
