import type { TreeNode } from "./fileTree";

export type LayoutNode = {
  id: string;
  tree: TreeNode;
  x: number;
  y: number;
  parentId: string | null;
};

export type LayoutEdge = {
  from: string;
  to: string;
};

export type MindMapLayout = {
  nodes: LayoutNode[];
  edges: LayoutEdge[];
  width: number;
  height: number;
};

const NODE_W = 132;
const NODE_H = 30;
const GAP_X = 72;
const GAP_Y = 10;

function edgeKey(from: string, to: string): string {
  return `${from}|${to}`;
}

/** Horizontal mind-map layout: root left, children to the right. */
export function layoutMindMap(roots: TreeNode[]): MindMapLayout {
  const nodes: LayoutNode[] = [];
  const edges: LayoutEdge[] = [];
  let nextY = GAP_Y;

  const placeSubtree = (tree: TreeNode, depth: number, parentId: string | null): number => {
    const id = tree.path || tree.name;
    if (tree.type === "file" || !tree.children?.length) {
      const y = nextY;
      nextY += NODE_H + GAP_Y;
      nodes.push({
        id,
        tree,
        x: depth * (NODE_W + GAP_X) + GAP_X,
        y,
        parentId,
      });
      if (parentId) edges.push({ from: parentId, to: id });
      return y;
    }

    const childYs: number[] = [];
    for (const child of tree.children) {
      childYs.push(placeSubtree(child, depth + 1, id));
    }
    const y =
      childYs.length === 1
        ? childYs[0]
        : (Math.min(...childYs) + Math.max(...childYs)) / 2;
    nodes.push({
      id,
      tree,
      x: depth * (NODE_W + GAP_X) + GAP_X,
      y,
      parentId,
    });
    if (parentId) edges.push({ from: parentId, to: id });
    return y;
  };

  for (const root of roots) {
    placeSubtree(root, 0, null);
  }

  const maxX = nodes.reduce((m, n) => Math.max(m, n.x + NODE_W), 0);
  const maxY = nodes.reduce((m, n) => Math.max(m, n.y + NODE_H), 0);

  return {
    nodes,
    edges,
    width: maxX + GAP_X,
    height: maxY + GAP_Y,
  };
}

export function nodeCenter(n: LayoutNode): { cx: number; cy: number } {
  return { cx: n.x + NODE_W / 2, cy: n.y + NODE_H / 2 };
}

export { NODE_W, NODE_H, edgeKey };

/** Bezier from parent right-center to child left-center (smooth mind-map curve). */
export function bezierPath(
  x1: number,
  y1: number,
  x2: number,
  y2: number
): string {
  const dx = Math.max(40, (x2 - x1) * 0.55);
  return `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
}
