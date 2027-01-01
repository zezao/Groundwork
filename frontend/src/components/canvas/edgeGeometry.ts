import { Position } from "@xyflow/react";

export const PARALLEL_EDGE_SPACING = 44;
const PARALLEL_LABEL_SPACING = 32;
const DEFAULT_CURVATURE = 0.25;

export interface LaneNormal {
  x: number;
  y: number;
}

export interface EdgePathInput {
  sourceX: number;
  sourceY: number;
  sourcePosition: Position;
  targetX: number;
  targetY: number;
  targetPosition: Position;
  laneOffset?: number;
  labelOffset?: number;
  laneNormal?: LaneNormal;
}

export interface EdgePathGeometry {
  path: string;
  /**
   * Horizontal anchor for the edge label. This is also the X of the drawn
   * curve's midpoint, because the label shares the curve's control points;
   * only the vertical anchor is re-ranked below.
   */
  labelX: number;
  /**
   * Vertical label anchor. Parallel edges stack their labels by lane rank
   * (see PARALLEL_LABEL_SPACING), which moves this away from the drawn
   * curve whenever an edge shares a node pair with others.
   */
  labelY: number;
  /**
   * Y of the drawn curve's midpoint, computed from the same clamped control
   * points the path uses. Use for anything anchored to the actual edge
   * rather than to its label lane, such as hover details on an unlabeled
   * edge.
   */
  midY: number;
}

export interface Point {
  x: number;
  y: number;
}

export interface NodeObstacle {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface EdgeLabelRequest extends EdgePathInput {
  id: string;
  label: string;
}

export interface LabelRect {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

export const EDGE_LABEL_HEIGHT = 20;
export const EDGE_LABEL_CHAR_WIDTH = 7.2;
export const EDGE_LABEL_PADDING_X = 12;

const LABEL_CHIP_OFFSET_Y = 14;
const LABEL_GAP = 4;
const NODE_LABEL_CLEARANCE = 8;
const LABEL_PERPENDICULAR_OFFSETS = [
  0, -24, 24, -48, 48, -72, 72, -96, 96,
];
const MAX_LABEL_ALONG_OFFSET = 0.45;

/** Box of a rendered edge label chip, centered on its anchor. */
export function labelRect(label: string, anchor: Point): LabelRect {
  const width =
    label.length * EDGE_LABEL_CHAR_WIDTH + EDGE_LABEL_PADDING_X;
  const height = EDGE_LABEL_HEIGHT;
  return {
    left: anchor.x - width / 2,
    right: anchor.x + width / 2,
    top: anchor.y - height / 2,
    bottom: anchor.y + height / 2,
  };
}

function expandRect(rect: LabelRect, amount: number): LabelRect {
  return {
    left: rect.left - amount,
    right: rect.right + amount,
    top: rect.top - amount,
    bottom: rect.bottom + amount,
  };
}

function overlapArea(a: LabelRect, b: LabelRect): number {
  const width = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const height = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return width > 0 && height > 0 ? width * height : 0;
}

function obstacleRect(obstacle: NodeObstacle): LabelRect {
  return expandRect(
    {
      left: obstacle.x,
      right: obstacle.x + obstacle.width,
      top: obstacle.y,
      bottom: obstacle.y + obstacle.height,
    },
    NODE_LABEL_CLEARANCE,
  );
}

function compareStrings(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

interface LabelCandidate extends Point {
  order: number;
  displacement: number;
}

/**
 * Places each labeled edge's chip near its midpoint, moving along and across
 * the edge only when the default anchor would overlap a node card or a
 * previously placed label. Placement is purely visual and deterministic for
 * the same edge order and geometry.
 */
export function placeEdgeLabels(
  requests: EdgeLabelRequest[],
  obstacles: NodeObstacle[],
): Map<string, Point> {
  const nodeBoxes = obstacles.map(obstacleRect);
  const placed: LabelRect[] = [];
  const anchors = new Map<string, Point>();
  const ordered = [...requests].sort((a, b) => compareStrings(a.id, b.id));

  for (const request of ordered) {
    const label = request.label;
    if (label.trim().length === 0) {
      continue;
    }
    const geometry = edgePath(request);
    const base = {
      x: geometry.labelX,
      y: geometry.labelY - LABEL_CHIP_OFFSET_Y,
    };
    const dx = request.targetX - request.sourceX;
    const dy = request.targetY - request.sourceY;
    const length = Math.hypot(dx, dy);
    const unitX = length === 0 ? 1 : dx / length;
    const unitY = length === 0 ? 0 : dy / length;
    const normalX = -unitY;
    const normalY = unitX;
    const step = Math.min(72, Math.max(10, length * 0.14));
    const maxAlong = length * MAX_LABEL_ALONG_OFFSET;
    const alongValues = [0, step, -step, 2 * step, -2 * step, 3 * step, -3 * step]
      .filter((along) => along === 0 || Math.abs(along) <= maxAlong);

    const candidates: LabelCandidate[] = [];
    for (const along of alongValues) {
      for (const perpendicular of LABEL_PERPENDICULAR_OFFSETS) {
        candidates.push({
          x:
            base.x +
            unitX * along +
            normalX * perpendicular,
          y:
            base.y +
            unitY * along +
            normalY * perpendicular,
          displacement: Math.hypot(along, perpendicular),
          order: candidates.length,
        });
      }
    }
    candidates.sort(
      (a, b) => a.displacement - b.displacement || a.order - b.order,
    );

    let chosen = candidates[0] as LabelCandidate;
    let chosenPenalty = Number.POSITIVE_INFINITY;
    for (const candidate of candidates) {
      const rect = expandRect(labelRect(label, candidate), LABEL_GAP);
      let penalty = 0;
      for (const nodeBox of nodeBoxes) {
        penalty += overlapArea(rect, nodeBox) * 8;
      }
      for (const previous of placed) {
        penalty += overlapArea(rect, previous) * 4;
      }
      if (penalty === 0) {
        chosen = candidate;
        chosenPenalty = 0;
        break;
      }
      if (penalty < chosenPenalty) {
        chosen = candidate;
        chosenPenalty = penalty;
      }
    }
    placed.push(expandRect(labelRect(label, chosen), LABEL_GAP));
    anchors.set(request.id, { x: chosen.x, y: chosen.y });
  }

  return anchors;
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
  laneNormal,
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
  const normalX = laneNormal?.x ?? (length === 0 ? 0 : -dy / length);
  const normalY = laneNormal?.y ?? (length === 0 ? 1 : dx / length);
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
  /*
   * True midpoint of the drawn curve, from the same clamped control points
   * the path uses (baseLabelY uses the unclamped controls and the label rank
   * on top, so it drifts from the line for parallel or vertical edges).
   */
  const midY =
    sourceY * 0.125 +
    sourceControlY * 0.375 +
    targetControlY * 0.375 +
    targetY * 0.125;

  return {
    path: `M${sourceX},${sourceY} C${sourceControlX},${sourceControlY} ${targetControlX},${targetControlY} ${targetX},${targetY}`,
    labelX,
    labelY,
    midY,
  };
}
