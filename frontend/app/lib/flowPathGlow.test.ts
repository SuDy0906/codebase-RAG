import assert from "node:assert/strict";
import test from "node:test";
import { glowEdgesForFlow, nodesOnFlowPath, flowStepPairs } from "./flowPathGlow";
import type { Flow } from "./flows";
import { edgeKey } from "./mindMapLayout";

const flow: Flow = {
  id: "f1",
  name: "Test",
  summary: "s",
  steps: [
    { order: 1, file_path: "src/api/handler.py", explanation: "a" },
    { order: 2, file_path: "src/core/service.py", explanation: "b" },
  ],
};

test("glowEdgesForFlow includes parent-child segments on each step path", () => {
  const edges = glowEdgesForFlow(flow);
  assert.ok(edges.has(edgeKey("src", "src/api")));
  assert.ok(edges.has(edgeKey("src/api", "src/api/handler.py")));
});

test("nodesOnFlowPath includes folders and files", () => {
  const nodes = nodesOnFlowPath(flow);
  assert.ok(nodes.has("src"));
  assert.ok(nodes.has("src/api/handler.py"));
});

test("flowStepPairs links consecutive steps", () => {
  const pairs = flowStepPairs(flow);
  assert.equal(pairs.length, 1);
  assert.equal(pairs[0]!.from, "src/api/handler.py");
  assert.equal(pairs[0]!.to, "src/core/service.py");
});
