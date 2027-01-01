const assert = require("node:assert/strict");
const fs = require("node:fs");
const ts = require("typescript");
const test = require("node:test");

function load(api) {
  const js = ts.transpileModule(fs.readFileSync("lib/staging.ts", "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
  }).outputText;
  const exports = {};
  new Function("exports", "require", js)(exports, name => {
    assert.equal(name, "./api");
    return api;
  });
  return exports.runSimulation;
}

for (const mode of ["success", "failed", "pending", "empty", "wrong job", "no history"]) {
  test("staging simulation: " + mode, async () => {
    let query, creates = 0;
    const job = { simulation_id: "id", status: "completed" };
    const run = load({
      createPrediction: async request => {
        creates++;
        assert.deepEqual(request.context_filters, []);
        assert.equal(request.simulation_rounds, 1);
        query = request.query;
        return { simulation_id: "id" };
      },
      getPredictionStatus: async () => mode === "failed" ? { ...job, status: "failed" } : job,
      getPredictionResults: async () => ({
        query, simulation_id: mode === "wrong job" ? "other" : "id",
        status: mode === "pending" ? "running" : "completed",
        report: mode === "empty" ? {} : { content: "ok" },
      }),
      listSimulations: async () => ({ simulations: mode === "no history" ? [] : [job] }),
    });
    if (mode === "success") await run(() => {});
    else await assert.rejects(run(() => {}));
    assert.equal(creates, 1);
  });
}
