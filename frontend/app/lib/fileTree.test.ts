import assert from "node:assert/strict";
import test from "node:test";
import { buildFileTree } from "./fileTree";

test("buildFileTree nests paths and attaches stats", () => {
  const tree = buildFileTree(
    ["extension/inject.js", "backend/main.py", "README.md"],
    {
      "extension/inject.js": { chunks: 2, tokens: 100 },
      "backend/main.py": { chunks: 1, tokens: 50 },
    }
  );

  const names = tree.map((n) => n.name).sort();
  assert.deepEqual(names, ["README.md", "backend", "extension"]);

  const ext = tree.find((n) => n.name === "extension");
  assert.equal(ext?.type, "folder");
  const inject = ext?.children?.find((n) => n.name === "inject.js");
  assert.equal(inject?.type, "file");
  assert.equal(inject?.path, "extension/inject.js");
  assert.equal(inject?.chunks, 2);
});

test("buildFileTree sorts folders before files", () => {
  const tree = buildFileTree(["z.txt", "a/b.txt"]);
  assert.equal(tree[0].type, "folder");
  assert.equal(tree[0].name, "a");
});
