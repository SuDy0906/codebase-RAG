import assert from "node:assert/strict";
import test from "node:test";
import { flowHighlightMap, folderPathsForFlow, type Flow } from "./flows";

const sampleFlow: Flow = {
  id: "ingest",
  name: "Ingest",
  summary: "Index pipeline",
  category: "ingestion",
  confidence: 0.9,
  mermaid: "flowchart LR\n  Step1 --> Step2",
  steps: [
    {
      order: 1,
      file_path: "backend/app/api/ingest.py",
      explanation: "API entry",
      code_snippet: "def ingest(): pass",
    },
    {
      order: 2,
      file_path: "backend/app/ingestion/indexer.py",
      explanation: "Build index",
      step_type: "function",
    },
  ],
};

test("flowHighlightMap maps file paths to step metadata", () => {
  const map = flowHighlightMap(sampleFlow);
  assert.equal(map.size, 2);
  assert.equal(map.get("backend/app/api/ingest.py")?.order, 1);
  assert.equal(map.get("backend/app/ingestion/indexer.py")?.explanation, "Build index");
});

test("folderPathsForFlow returns parent folders", () => {
  const folders = folderPathsForFlow(sampleFlow);
  assert.ok(folders.includes("backend"));
  assert.ok(folders.includes("backend/app"));
  assert.ok(folders.includes("backend/app/api"));
});
