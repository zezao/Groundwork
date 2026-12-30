import { Position } from "@xyflow/react";

export const PARALLEL_EDGE_SPACING = 44;
const PARALLEL_LABEL_SPACING = 32;
const DEFAULT_CURVATURE = 0.25;

export interface EdgePathInput {
  sourceX: number;
  sourceY: number;
  sourcePosition: Position;
  targetX: number;
  targetY: number;
  targetPosition: Position;
  laneOffset?: number;
  labelOffset?: number;
  normalizeLaneDirection?: boolean;
}

export interface EdgePathGeometry {
  path: string;
  labelX: number;
  labelY: number;
}

/**
 * Spread edges that share the same source and target into distinct lanes, so
 * their paths and labels stay readable instead of being drawn exactly on top of
 * each other.
 */
export function parallelLaneOffset(index: number, total: number): number {
  if (total <= 1) {
    return 0;
  }
  return (index - (total - 1) / 2) * PARALLEL_EDGE_SPACING;
}

function controlOffset(distance: number, curvature: number): number {
  if (distance >= 0) {
    return 0.5 * distance;
  }
  return curvature * 25 * Math.sqrt(-distance);
}

function controlPoint(
  position: Position,
  x1: number,
  y1: number,
  x2: number,
  y2: number,
): { x: number; y: number } {
  switch (position) {
    case Position.Left:
      return { x: x1 - controlOffset(x1 - x2, DEFAULT_CURVATURE), y: y1 };
    case Position.Right:
      return { x: x1 + controlOffset(x2 - x1, DEFAULT_CURVATURE), y: y1 };
    case Position.Top:
      return { x: x1, y: y1 - controlOffset(y1 - y2, DEFAULT_CURVATURE) };
    case Position.Bottom:
      return { x: x1, y: y1 + controlOffset(y2 - y1, DEFAULT_CURVATURE) };
  }
}

function keepControlOutsideHandle(
  point: { x: number; y: number },
  position: Position,
  handleX: number,
  handleY: number,
): { x: number; y: number } {
  switch (position) {
    case Position.Left:
      return { x: Math.min(point.x, handleX), y: point.y };
    case Position.Right:
      return { x: Math.max(point.x, handleX), y: point.y };
    case Position.Top:
      return { x: point.x, y: Math.min(point.y, handleY) };
    case Position.Bottom:
      return { x: point.x, y: Math.max(point.y, handleY) };
  }
}

export function edgePath({
  sourceX,
  sourceY,
  sourcePosition,
  targetX,
  targetY,
  targetPosition,
  laneOffset = 0,
  labelOffset,
  normalizeLaneDirection = false,
}: EdgePathInput): EdgePathGeometry {
  const labelLaneOffset = labelOffset ?? laneOffset;
  const sourceControl = controlPoint(
    sourcePosition,
    sourceX,
    sourceY,
    targetX,
    targetY,
  );
  const targetControl = controlPoint(
    targetPosition,
    targetX,
    targetY,
    sourceX,
    sourceY,
  );
  const baseLabelY =
    sourceY * 0.125 +
    sourceControl.y * 0.375 +
    targetControl.y * 0.375 +
    targetY * 0.125;

  const dx = targetX - sourceX;
  const dy = targetY - sourceY;
  const length = Math.hypot(dx, dy);
  let normalX = length === 0 ? 0 : -dy / length;
  let normalY = length === 0 ? 1 : dx / length;
  if (normalizeLaneDirection) {
    const flip =
      Math.abs(normalX) >= Math.abs(normalY) ? normalX < 0 : normalY < 0;
    if (flip) {
      normalX = -normalX;
      normalY = -normalY;
    }
  }
  const offsetX = normalX * laneOffset;
  const offsetY = normalY * laneOffset;

  const clampedSource = keepControlOutsideHandle(
    {
      x: sourceControl.x + offsetX,
      y: sourceControl.y + offsetY,
    },
    sourcePosition,
    sourceX,
    sourceY,
  );
  const clampedTarget = keepControlOutsideHandle(
    {
      x: targetControl.x + offsetX,
      y: targetControl.y + offsetY,
    },
    targetPosition,
    targetX,
    targetY,
  );
  const sourceControlX = clampedSource.x;
  const sourceControlY = clampedSource.y;
  const targetControlX = clampedTarget.x;
  const targetControlY = clampedTarget.y;

  const labelX =
    sourceX * 0.125 +
    sourceControlX * 0.375 +
    targetControlX * 0.375 +
    targetX * 0.125;
  /*
   * Stack parallel labels vertically by lane rank. Their height bounds then
   * stay disjoint regardless of edge angle or label width.
   */
  const labelY =
    baseLabelY +
    (labelLaneOffset / PARALLEL_EDGE_SPACING) * PARALLEL_LABEL_SPACING;

  return {
    path: `M${sourceX},${sourceY} C${sourceControlX},${sourceControlY} ${targetControlX},${targetControlY} ${targetX},${targetY}`,
    labelX,
    labelY,
  };
}
