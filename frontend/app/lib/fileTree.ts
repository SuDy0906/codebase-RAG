export type FileStats = { chunks: number; tokens: number };

export type TreeNode = {
  name: string;
  path: string;
  type: "folder" | "file";
  children?: TreeNode[];
  chunks?: number;
  tokens?: number;
};

function sortNodes(nodes: TreeNode[]): TreeNode[] {
  return nodes.sort((a, b) => {
    if (a.type !== b.type) return a.type === "folder" ? -1 : 1;
    return a.name.localeCompare(b.name, undefined, { sensitivity: "base" });
  });
}

export function buildFileTree(
  paths: string[],
  statsByFile?: Record<string, FileStats>
): TreeNode[] {
  const root: TreeNode[] = [];
  const folderMap = new Map<string, TreeNode>();

  const ensureFolder = (folderPath: string, name: string): TreeNode => {
    const existing = folderMap.get(folderPath);
    if (existing) return existing;
    const node: TreeNode = {
      name,
      path: folderPath,
      type: "folder",
      children: [],
    };
    folderMap.set(folderPath, node);
    if (folderPath.includes("/")) {
      const slash = folderPath.lastIndexOf("/");
      const parentPath = folderPath.slice(0, slash);
      const parent = ensureFolder(parentPath, parentPath.split("/").pop() || parentPath);
      parent.children = parent.children || [];
      parent.children.push(node);
    } else {
      root.push(node);
    }
    return node;
  };

  for (const filePath of paths) {
    const normalized = filePath.replace(/\\/g, "/");
    const parts = normalized.split("/");
    const fileName = parts.pop()!;
    let parentChildren = root;

    let built = "";
    for (const part of parts) {
      built = built ? `${built}/${part}` : part;
      const folder = folderMap.get(built) || ensureFolder(built, part);
      parentChildren = folder.children!;
    }

    const stats = statsByFile?.[normalized] ?? statsByFile?.[filePath];
    parentChildren.push({
      name: fileName,
      path: normalized,
      type: "file",
      chunks: stats?.chunks,
      tokens: stats?.tokens,
    });
  }

  const sortRecursive = (nodes: TreeNode[]): TreeNode[] => {
    for (const n of nodes) {
      if (n.children) n.children = sortRecursive(n.children);
    }
    return sortNodes(nodes);
  };

  return sortRecursive(root);
}

export function perFileFromTokenStats(
  perFile: { file_path: string; chunks: number; tokens: number }[]
): Record<string, FileStats> {
  const out: Record<string, FileStats> = {};
  for (const f of perFile) {
    out[f.file_path] = { chunks: f.chunks, tokens: f.tokens };
  }
  return out;
}
