import { getBezierPath, Position } from "@xyflow/react";
import { describe, expect, it } from "vitest";

import { edgePath, parallelLaneOffset } from "./edgeGeometry";

const horizontalEdge = {
  sourceX: 176,
  sourceY: 174,
  sourcePosition: Position.Right,
  targetX: 440,
  targetY: 174,
  targetPosition: Position.Left,
};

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
});
