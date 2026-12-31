import {
  BaseEdge,
  EdgeLabelRenderer,
  type EdgeProps,
} from "@xyflow/react";
import { useState } from "react";

import {
  edgeDashArray,
  edgeStrokeColor,
  type CanvasFlowEdge,
} from "./adapter";
import { edgePath } from "./edgeGeometry";
import {
  HoverDetailsPopover,
  type HoverDetailSection,
} from "./HoverDetailsPopover";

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
  const [detailsOpen, setDetailsOpen] = useState(false);
  const edge = data?.edge;
  if (edge === undefined) {
    return null;
  }
  const highlighted = data?.highlighted === true;
  const pattern = edge.interaction_pattern;
  const color = edgeStrokeColor(Boolean(selected), highlighted, pattern);
  const purpose = (edge.purpose ?? "").trim();
  const annotations = edge.annotations
    .map((annotation) => annotation.trim())
    .filter((annotation) => annotation.length > 0);
  const sections: HoverDetailSection[] = [];
  if (purpose.length > 0) {
    sections.push({ label: "Purpose", entries: [purpose] });
  }
  if (annotations.length > 0) {
    sections.push({ label: "Notes", entries: annotations });
  }
  const hasDetails = sections.length > 0;
  const { path, labelX, labelY, midY } = edgePath({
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
  /*
   * Details sit below the label chip when the edge has one; unlabeled edges
   * anchor at the drawn curve's midpoint instead of the label lane, which is
   * re-ranked for parallel edges and can sit far from the actual line.
   */
  const detailsAnchorY = edge.label ? labelY : midY;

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
        interactionWidth={0}
        style={{
          stroke: color,
          strokeWidth: selected || highlighted ? 2.4 : 1.8,
          strokeDasharray: edgeDashArray(pattern),
          strokeLinecap: pattern === "streaming" ? "round" : undefined,
        }}
      />
      {/*
       * Widened hit area for hover details and edge selection. Replaces the
       * BaseEdge interaction path so one path owns pointer events; clicks
       * bubble to React Flow's edge wrapper and still select the edge.
       */}
      <path
        d={path}
        data-testid={`gw-edge-hit-${id}`}
        fill="none"
        stroke="transparent"
        strokeWidth={20}
        strokeLinecap="round"
        pointerEvents="stroke"
        onMouseEnter={() => {
          if (hasDetails) {
            setDetailsOpen(true);
          }
        }}
        onMouseLeave={() => setDetailsOpen(false)}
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
      {detailsOpen && hasDetails ? (
        <EdgeLabelRenderer>
          <HoverDetailsPopover
            sections={sections}
            className="w-64"
            style={{
              transform: `translate(-50%, 0) translate(${labelX}px, ${
                detailsAnchorY + 4
              }px)`,
            }}
          />
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}
