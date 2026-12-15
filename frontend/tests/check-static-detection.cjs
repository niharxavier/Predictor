// Verify that the real validation command rejects an intentional type error.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { randomUUID } = require("node:crypto");

const mode = process.argv[2];
assert.ok(["typecheck", "build"].includes(mode), "Choose typecheck or build");
const probe = path.resolve(`ci-type-error-${randomUUID()}.ts`);
fs.writeFileSync(probe, 'export const deliberateTypeError: string = 42;\n', { flag: "wx" });
try {
  const args = mode === "build"
    ? ["node_modules/next/dist/bin/next", "build"]
    : ["node_modules/typescript/bin/tsc", "--noEmit", "--incremental", "false"];
  const result = spawnSync(process.execPath, args, {
    encoding: "utf8", timeout: 240000, windowsHide: true,
  });
  const output = result.stdout + result.stderr;
  // tsc uses 2 for diagnostics; Next.js wraps compilation failures with 1.
  assert.equal(result.status, mode === "typecheck" ? 2 : 1, output);
  assert.ok(output.includes(path.basename(probe)), output);
  assert.ok(output.includes("Type 'number' is not assignable to type 'string'"), output);
  console.log(`PASS ${mode} rejects a TypeScript regression`);
} finally {
  fs.unlinkSync(probe);
}
