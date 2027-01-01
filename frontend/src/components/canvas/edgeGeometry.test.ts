import { getBezierPath, Position } from "@xyflow/react";
import { describe, expect, it } from "vitest";

import {
  EDGE_LABEL_CHAR_WIDTH,
  EDGE_LABEL_HEIGHT,
  PARALLEL_EDGE_SPACING,
  edgePath,
  labelRect,
  parallelLaneOffset,
  placeEdgeLabels,
  type EdgeLabelRequest,
} from "./edgeGeometry";

const horizontalEdge = {
  sourceX: 176,
  sourceY: 174,
  sourcePosition: Position.Right,
  targetX: 440,
  targetY: 174,
  targetPosition: Position.Left,
};

const nearVerticalEdge = {
  sourceX: 176,
  sourceY: 100,
  sourcePosition: Position.Right,
  targetX: 186,
  targetY: 400,
  targetPosition: Position.Left,
};

const LABEL_HEIGHT = 16;
const MONO_CHAR_WIDTH = 7.2;

function controlPoints(path: string): {
  source: { x: number; y: number };
  target: { x: number; y: number };
} {
  const [source, target] = (path.split(" C")[1] ?? "").split(" ");
  const [sourceX, sourceY] = (source ?? "").split(",").map(Number);
  const [targetX, targetY] = (target ?? "").split(",").map(Number);
  return {
    source: { x: sourceX ?? Number.NaN, y: sourceY ?? Number.NaN },
    target: { x: targetX ?? Number.NaN, y: targetY ?? Number.NaN },
  };
}

function labelBox(
  label: string,
  geometry: { labelX: number; labelY: number },
): { left: number; right: number; top: number; bottom: number } {
  const width = label.length * MONO_CHAR_WIDTH;
  return {
    left: geometry.labelX - width / 2,
    right: geometry.labelX + width / 2,
    top: geometry.labelY - 14 - LABEL_HEIGHT / 2,
    bottom: geometry.labelY - 14 + LABEL_HEIGHT / 2,
  };
}

function boxesOverlap(
  a: { left: number; right: number; top: number; bottom: number },
  b: { left: number; right: number; top: number; bottom: number },
): boolean {
  return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
}

function pathMidpoint(path: string): { x: number; y: number } {
  const match =
    /^M(-?[\d.]+),(-?[\d.]+) C(-?[\d.]+),(-?[\d.]+) (-?[\d.]+),(-?[\d.]+) (-?[\d.]+),(-?[\d.]+)$/.exec(
      path,
    );
  if (match === null) {
    throw new Error(`unexpected path: ${path}`);
  }
  const [x0, y0, x1, y1, x2, y2, x3, y3] = match
    .slice(1)
    .map(Number) as [number, number, number, number, number, number, number, number];
  return {
    x: 0.125 * x0 + 0.375 * x1 + 0.375 * x2 + 0.125 * x3,
    y: 0.125 * y0 + 0.375 * y1 + 0.375 * y2 + 0.125 * y3,
  };
}

function distance(
  a: { x: number; y: number },
  b: { x: number; y: number },
): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

describe("edge geometry", () => {
  it("keeps midY on the drawn curve while labels stack by lane rank", () => {
    const { labelY, midY } = edgePath({
      ...horizontalEdge,
      laneOffset: -22,
      labelOffset: -44,
    });
    // Cubic midpoint with the lane's controls 22px above the endpoints.
    expect(midY).toBe(157.5);
    // The label anchor is measured from the un-offset curve and then stacked
    // by lane rank, so it can sit far from the drawn lane.
    expect(labelY).toBe(142);
  });

  it("matches labelY for a single unranked edge", () => {
    const { labelY, midY } = edgePath(horizontalEdge);
    expect(midY).toBe(labelY);
    expect(midY).toBe(horizontalEdge.sourceY);
  });

  it("matches React Flow's default bezier path when there is no lane offset", () => {
    const [expectedPath, expectedLabelX, expectedLabelY] = getBezierPath(
      horizontalEdge,
    );
    const geometry = edgePath(horizontalEdge);

    expect(geometry.path).toBe(expectedPath);
    expect(geometry.labelX).toBeCloseTo(expectedLabelX);
    expect(geometry.labelY).toBeCloseTo(expectedLabelY);
  });

  it("spreads parallel lanes and their labels apart", () => {
    const upper = edgePath({
      ...horizontalEdge,
      laneOffset: parallelLaneOffset(0, 2),
    });
    const lower = edgePath({
      ...horizontalEdge,
      laneOffset: parallelLaneOffset(1, 2),
    });

    expect(upper.path).not.toBe(lower.path);
    expect(upper.labelY).toBeLessThan(lower.labelY);
    expect(lower.labelY - upper.labelY).toBeGreaterThan(20);
  });

  it("keeps a lone edge centered and centers an odd parallel group", () => {
    expect(parallelLaneOffset(0, 1)).toBe(0);
    expect(parallelLaneOffset(1, 3)).toBe(0);
    expect(parallelLaneOffset(0, 3)).toBeLessThan(0);
    expect(parallelLaneOffset(2, 3)).toBeGreaterThan(0);
  });

  it("preserves handle-facing tangents and separates vertical labels", () => {
    const readLane = edgePath({
      ...nearVerticalEdge,
      laneOffset: parallelLaneOffset(0, 2),
    });
    const writeLane = edgePath({
      ...nearVerticalEdge,
      laneOffset: parallelLaneOffset(1, 2),
    });

    for (const geometry of [readLane, writeLane]) {
      const controls = controlPoints(geometry.path);
      expect(controls.source.x).toBeGreaterThanOrEqual(nearVerticalEdge.sourceX);
      expect(controls.target.x).toBeLessThanOrEqual(nearVerticalEdge.targetX);
    }

    const readBox = labelBox("Read link", readLane);
    const writeBox = labelBox("Write link", writeLane);
    expect(boxesOverlap(readBox, writeBox)).toBe(false);
  });

  it("stacks labels by labelOffset independently of mirrored path lanes", () => {
    const upper = edgePath({
      ...horizontalEdge,
      laneOffset: -PARALLEL_EDGE_SPACING / 2,
      labelOffset: -PARALLEL_EDGE_SPACING / 2,
    });
    const lower = edgePath({
      ...horizontalEdge,
      laneOffset: -PARALLEL_EDGE_SPACING / 2,
      labelOffset: PARALLEL_EDGE_SPACING / 2,
    });

    expect(upper.path).toBe(lower.path);
    expect(lower.labelY - upper.labelY).toBeGreaterThan(20);
  });

  it("keeps opposite-direction lanes stable when a handle moves one pixel", () => {
    const length = Math.hypot(440, 263);
    const laneNormal = { x: -263 / length, y: 440 / length };
    const forward = {
      sourceX: 176,
      sourceY: 100,
      sourcePosition: Position.Right,
      targetX: 440,
      targetY: 363,
      targetPosition: Position.Left,
      laneOffset: -PARALLEL_EDGE_SPACING / 2,
      labelOffset: -PARALLEL_EDGE_SPACING / 2,
      laneNormal,
    };
    const reverse = {
      sourceX: 616,
      sourceY: 363,
      sourcePosition: Position.Right,
      targetX: 0,
      targetY: 100,
      targetPosition: Position.Left,
      laneOffset: PARALLEL_EDGE_SPACING / 2,
      labelOffset: PARALLEL_EDGE_SPACING / 2,
      laneNormal,
    };

    const forwardGeometry = edgePath(forward);
    const reverseGeometry = edgePath(reverse);
    const before = distance(
      pathMidpoint(forwardGeometry.path),
      pathMidpoint(reverseGeometry.path),
    );
    const after = distance(
      pathMidpoint(edgePath({ ...forward, targetY: 364 }).path),
      pathMidpoint(edgePath({ ...reverse, sourceY: 364 }).path),
    );

    expect(before).toBeGreaterThan(30);
    expect(after).toBeGreaterThan(30);
    expect(Math.abs(after - before)).toBeLessThan(2);

    const forwardLabel = {
      x: forwardGeometry.labelX,
      y: forwardGeometry.labelY - 14,
    };
    const reverseLabel = {
      x: reverseGeometry.labelX,
      y: reverseGeometry.labelY - 14,
    };
    expect(
      distance(forwardLabel, pathMidpoint(forwardGeometry.path)),
    ).toBeLessThan(distance(forwardLabel, pathMidpoint(reverseGeometry.path)));
    expect(
      distance(reverseLabel, pathMidpoint(reverseGeometry.path)),
    ).toBeLessThan(distance(reverseLabel, pathMidpoint(forwardGeometry.path)));
  });

  it("keeps diagonal parallel labels within disjoint bounds", () => {
    const edge = {
      sourceX: 176,
      sourceY: 400,
      sourcePosition: Position.Right,
      targetX: 466,
      targetY: 100,
      targetPosition: Position.Left,
    };
    const readLane = edgePath({
      ...edge,
      laneOffset: parallelLaneOffset(0, 2),
    });
    const writeLane = edgePath({
      ...edge,
      laneOffset: parallelLaneOffset(1, 2),
    });

    const readBox = labelBox("Read link", readLane);
    const writeBox = labelBox("Write link", writeLane);
    expect(boxesOverlap(readBox, writeBox)).toBe(false);
  });
});

describe("label placement", () => {
  const request = (
    id: string,
    label: string,
    overrides: Partial<EdgeLabelRequest> = {},
  ): EdgeLabelRequest => ({
    id,
    label,
    ...horizontalEdge,
    ...overrides,
  });

  function placedBox(label: string, anchor: { x: number; y: number }) {
    const rect = labelRect(label, anchor);
    return {
      ...rect,
      width: rect.right - rect.left,
      height: rect.bottom - rect.top,
    };
  }

  it("keeps the default anchor when nothing is in the way", () => {
    const geometry = edgePath(horizontalEdge);
    const placements = placeEdgeLabels([request("edge_1", "Read link")], []);
    expect(placements.get("edge_1")).toEqual({
      x: geometry.labelX,
      y: geometry.labelY - 14,
    });
  });

  it("separates labels whose default anchors collide", () => {
    const placements = placeEdgeLabels(
      [request("edge_2", "Write link"), request("edge_1", "Read link")],
      [],
    );
    const first = placements.get("edge_1");
    const second = placements.get("edge_2");
    expect(first).toBeDefined();
    expect(second).toBeDefined();
    const firstBox = placedBox("Read link", first as { x: number; y: number });
    const secondBox = placedBox("Write link", second as { x: number; y: number });
    expect(firstBox.left < secondBox.right && secondBox.left < firstBox.right && firstBox.top < secondBox.bottom && secondBox.top < firstBox.bottom).toBe(false);
  });

  it("moves a label out of a node card covering its default anchor", () => {
    const obstacle = { x: 250, y: 100, width: 120, height: 90 };
    const placements = placeEdgeLabels(
      [request("edge_1", "Read link")],
      [obstacle],
    );
    const anchor = placements.get("edge_1");
    expect(anchor).toBeDefined();
    const box = placedBox("Read link", anchor as { x: number; y: number });
    const overlapsNode =
      box.left < obstacle.x + obstacle.width &&
      obstacle.x < box.right &&
      box.top < obstacle.y + obstacle.height &&
      obstacle.y < box.bottom;
    expect(overlapsNode).toBe(false);
    const defaultGeometry = edgePath(horizontalEdge);
    expect(anchor).not.toEqual({
      x: defaultGeometry.labelX,
      y: defaultGeometry.labelY - 14,
    });
  });

  it("is deterministic regardless of request order", () => {
    const requests = [
      request("edge_2", "Write link"),
      request("edge_1", "Read link"),
    ];
    const forward = placeEdgeLabels(requests, []);
    const reversed = placeEdgeLabels([...requests].reverse(), []);
    expect([...forward.entries()]).toEqual([...reversed.entries()]);
    expect(forward.get("edge_1")).not.toEqual(forward.get("edge_2"));
  });

  it("uses realistic monospace label bounds", () => {
    expect(EDGE_LABEL_CHAR_WIDTH).toBeGreaterThan(0);
    expect(EDGE_LABEL_HEIGHT).toBeGreaterThan(0);
    const rect = labelRect("Read link", { x: 10, y: 20 });
    expect(rect.right - rect.left).toBeGreaterThanOrEqual(
      "Read link".length * EDGE_LABEL_CHAR_WIDTH,
    );
  });
});
