import { getBezierPath, Position } from "@xyflow/react";
import { describe, expect, it } from "vitest";

import {
  PARALLEL_EDGE_SPACING,
  edgePath,
  parallelLaneOffset,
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

describe("edge geometry", () => {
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
