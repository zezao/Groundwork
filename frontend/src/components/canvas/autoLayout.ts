import type { GraphDocument, NodePosition } from "../../contracts";

export const AUTO_ARRANGE_ORIGIN_X = 160;
export const AUTO_ARRANGE_ORIGIN_Y = 120;
export const AUTO_ARRANGE_COLUMN_STEP = 320;
export const AUTO_ARRANGE_ROW_STEP = 160;

/** Number of left-to-right / right-to-left barycenter passes. */
const ORDERING_SWEEPS = 4;

export interface ArrangedPosition {
  id: string;
  position: NodePosition;
}

interface GraphEdgeIndices {
  source: number;
  target: number;
}

/**
 * Compute a tidy left-to-right position for every node in the document.
 *
 * Nodes are ranked into columns by longest path along connection direction
 * (initiator/publisher on the left, callee/consumer on the right). Cycles are
 * broken by ignoring DFS back edges for ranking and ordering only. Long edges
 * that skip columns get virtual placeholder slots so they reserve vertical
 * room instead of running through unrelated nodes. Nodes in each column are
 * ordered by a barycenter heuristic seeded from their current vertical order,
 * then columns are centered against the tallest column.
 *
 * The function is pure and deterministic for the same document, current
 * positions, and node/edge order. It returns one entry per real node in
 * document order and never mutates its inputs.
 */
export function autoArrangePositions(
  document: GraphDocument,
  currentPositions: Record<string, NodePosition> = {},
): ArrangedPosition[] {
  const nodeCount = document.nodes.length;
  if (nodeCount === 0) {
    return [];
  }

  const indexById = new Map<string, number>();
  document.nodes.forEach((node, index) => {
    indexById.set(node.id, index);
  });

  // Deduplicate parallel edges and drop self-loops: they do not change rank.
  const outgoing: number[][] = Array.from({ length: nodeCount }, () => []);
  const seenPairs = new Set<number>();
  for (const edge of document.edges) {
    const source = indexById.get(edge.source_node_id);
    const target = indexById.get(edge.target_node_id);
    if (source === undefined || target === undefined || source === target) {
      continue;
    }
    const pairKey = source * nodeCount + target;
    if (seenPairs.has(pairKey)) {
      continue;
    }
    seenPairs.add(pairKey);
    (outgoing[source] as number[]).push(target);
  }

  // Ignore DFS back edges so ranking and ordering operate on a DAG.
  const visitState = new Uint8Array(nodeCount);
  const backEdgeKeys = new Set<number>();
  const visit = (node: number): void => {
    visitState[node] = 1;
    for (const next of outgoing[node] as number[]) {
      if (visitState[next] === 1) {
        backEdgeKeys.add(node * nodeCount + next);
      } else if (visitState[next] === 0) {
        visit(next);
      }
    }
    visitState[node] = 2;
  };
  for (let node = 0; node < nodeCount; node += 1) {
    if (visitState[node] === 0) {
      visit(node);
    }
  }

  const dagEdges: GraphEdgeIndices[] = [];
  const dagOutgoing: number[][] = Array.from({ length: nodeCount }, () => []);
  const dagIncoming: number[][] = Array.from({ length: nodeCount }, () => []);
  for (let source = 0; source < nodeCount; source += 1) {
    for (const target of outgoing[source] as number[]) {
      if (backEdgeKeys.has(source * nodeCount + target)) {
        continue;
      }
      dagEdges.push({ source, target });
      (dagOutgoing[source] as number[]).push(target);
      (dagIncoming[target] as number[]).push(source);
    }
  }

  // Longest-path ranking via Kahn's topological traversal.
  const rank = new Array<number>(nodeCount).fill(0);
  const indegree = new Array<number>(nodeCount).fill(0);
  for (let node = 0; node < nodeCount; node += 1) {
    indegree[node] = (dagIncoming[node] as number[]).length;
  }
  const queue: number[] = [];
  for (let node = 0; node < nodeCount; node += 1) {
    if (indegree[node] === 0) {
      queue.push(node);
    }
  }
  let head = 0;
  while (head < queue.length) {
    const node = queue[head] as number;
    head += 1;
    const nextRank = (rank[node] as number) + 1;
    for (const next of dagOutgoing[node] as number[]) {
      if (nextRank > (rank[next] as number)) {
        rank[next] = nextRank;
      }
      const remaining = (indegree[next] as number) - 1;
      indegree[next] = remaining;
      if (remaining === 0) {
        queue.push(next);
      }
    }
  }

  const maxRank = rank.reduce((max, value) => Math.max(max, value), 0);
  const columns: number[][] = Array.from({ length: maxRank + 1 }, () => []);
  for (let node = 0; node < nodeCount; node += 1) {
    (columns[rank[node] as number] as number[]).push(node);
  }

  const currentY = (node: number): number => {
    const id = document.nodes[node]?.id;
    if (id === undefined) {
      return 0;
    }
    const position = currentPositions[id];
    return position !== undefined && Number.isFinite(position.y)
      ? position.y
      : 0;
  };
  for (const column of columns) {
    column.sort((a, b) => currentY(a) - currentY(b) || a - b);
  }

  /*
   * Split every edge that spans more than one column into single-column hops
   * through virtual items. Virtual items occupy rows like nodes during
   * ordering and positioning, leaving gaps where long edges travel, but they
   * are not returned in the result.
   */
  const layerOf = new Array<number>(nodeCount);
  for (let node = 0; node < nodeCount; node += 1) {
    layerOf[node] = rank[node] as number;
  }
  const adjacentOut: number[][] = Array.from({ length: nodeCount }, () => []);
  const adjacentIn: number[][] = Array.from({ length: nodeCount }, () => []);
  let itemCount = nodeCount;
  const addHop = (source: number, target: number): void => {
    (adjacentOut[source] as number[]).push(target);
    (adjacentIn[target] as number[]).push(source);
  };
  const addVirtualItem = (layer: number): number => {
    const item = itemCount;
    itemCount += 1;
    layerOf.push(layer);
    adjacentOut.push([]);
    adjacentIn.push([]);
    (columns[layer] as number[]).push(item);
    return item;
  };
  for (const edge of dagEdges) {
    const sourceLayer = rank[edge.source] as number;
    const targetLayer = rank[edge.target] as number;
    let previous = edge.source;
    for (let layer = sourceLayer + 1; layer < targetLayer; layer += 1) {
      const virtual = addVirtualItem(layer);
      addHop(previous, virtual);
      previous = virtual;
    }
    addHop(previous, edge.target);
  }

  const indexInColumn = new Array<number>(itemCount).fill(0);
  const refreshIndices = (column: number[]): void => {
    column.forEach((item, index) => {
      indexInColumn[item] = index;
    });
  };
  columns.forEach(refreshIndices);

  const barycenter = (item: number, neighbors: number[][]): number | null => {
    const adjacent = neighbors[item] as number[];
    if (adjacent.length === 0) {
      return null;
    }
    let total = 0;
    for (const neighbor of adjacent) {
      const neighborColumn = columns[layerOf[neighbor] as number] as number[];
      const position = indexInColumn[neighbor] as number;
      total +=
        neighborColumn.length <= 1
          ? 0.5
          : position / (neighborColumn.length - 1);
    }
    return total / adjacent.length;
  };

  const sortColumn = (column: number[], neighbors: number[][]): void => {
    const keys = new Map<number, number>();
    column.forEach((item, index) => {
      const center = barycenter(item, neighbors);
      keys.set(
        item,
        center ??
          (column.length <= 1 ? 0.5 : index / (column.length - 1)),
      );
    });
    column.sort(
      (a, b) =>
        (keys.get(a) as number) - (keys.get(b) as number) ||
        (indexInColumn[a] as number) - (indexInColumn[b] as number),
    );
    refreshIndices(column);
  };

  for (let sweep = 0; sweep < ORDERING_SWEEPS; sweep += 1) {
    for (let column = 1; column < columns.length; column += 1) {
      sortColumn(columns[column] as number[], adjacentIn);
    }
    for (let column = columns.length - 2; column >= 0; column -= 1) {
      sortColumn(columns[column] as number[], adjacentOut);
    }
  }

  const maxColumnSize = columns.reduce(
    (max, column) => Math.max(max, column.length),
    0,
  );
  const tallestHeight = (maxColumnSize - 1) * AUTO_ARRANGE_ROW_STEP;
  return document.nodes.map((node, nodeIndex) => {
    const columnIndex = layerOf[nodeIndex] as number;
    const column = columns[columnIndex] as number[];
    const rowIndex = indexInColumn[nodeIndex] as number;
    const columnHeight = (column.length - 1) * AUTO_ARRANGE_ROW_STEP;
    const top = AUTO_ARRANGE_ORIGIN_Y + (tallestHeight - columnHeight) / 2;
    return {
      id: node.id,
      position: {
        x: AUTO_ARRANGE_ORIGIN_X + columnIndex * AUTO_ARRANGE_COLUMN_STEP,
        y: top + rowIndex * AUTO_ARRANGE_ROW_STEP,
      },
    };
  });
}
