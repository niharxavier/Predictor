// Run from frontend with node tests/chat-smoke.cjs. Uses a fresh browser profile.
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { execFileSync, spawnSync } = require("node:child_process");
const assert = require("node:assert/strict");
const ts = require("typescript");

if (process.argv.includes("--verify-detection")) {
  const result = spawnSync(process.execPath, [__filename, "--mutate-auth"], {
    encoding: "utf8", timeout: 60000, windowsHide: true,
  });
  assert.equal(result.status, 1, "Smoke test must reject a missing auth header");
  assert.match(result.stderr, /AssertionError/);
  assert.match(result.stderr, /data-result="failed"/);
  console.log("PASS smoke test rejects missing auth header");
  process.exit(0);
}

const chrome = process.env.CHROME_BIN || (process.platform === "win32"
  ? "C:/Program Files/Google/Chrome/Application/chrome.exe" : "google-chrome");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "predictor-ui-"));
const libs = ["react/umd/react.production.min.js", "react-dom/umd/react-dom.production.min.js",
  "clsx/dist/clsx.min.js", "lucide-react/dist/umd/lucide-react.min.js"];
const modules = ["components/ui/NeonCard", "components/ui/NeonButton", "lib/api", "components/ChatInterface"];
const bundle = modules.map(name => {
  let code = fs.readFileSync(name + (name === "lib/api" ? ".ts" : ".tsx"), "utf8");
  if (name === "lib/api" && process.argv.includes("--mutate-auth")) {
    assert.ok(code.includes('headers["Authorization"]'), "Mutation target changed");
    code = code.replace('headers["Authorization"]', 'headers["X-Missing-Authorization"]');
  }
  const js = ts.transpileModule(code, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020,
    jsx: ts.JsxEmit.React, esModuleInterop: true
  }}).outputText;
  return '(function(exports){' + js + '\n})(deps["@/' + name + '"] = {});';
}).join("\n");

function exercise(failure) {
  const events = [];
  const answer = failure ? "Job stopped" : "Deadline Friday";
  window.fetch = async (url, options) => {
    const route = new URL(url).pathname;
    events.push([options.method || "GET", route, options.headers.Authorization]);
    if (options.method === "POST") {
      if (JSON.parse(options.body).query !== "Can I wait?") throw Error("Wrong query");
      return Response.json({ simulation_id: "demo", message: "Started", estimated_time_seconds: 5 });
    }
    if (route.endsWith("/status")) {
      document.body.dataset.loading = String(document.querySelector("input").disabled &&
        document.body.innerText.includes("Running simulation"));
      return Response.json({
        status: failure ? "failed" : "completed", message: failure ? answer : ""
      });
    }
    return Response.json({ report: { summary: answer } });
  };
  if (!failure) sessionStorage.setItem("predictor-demo-question", "Should I move?");
  ReactDOM.createRoot(document.querySelector("main")).render(
    React.createElement(deps["@/components/ChatInterface"].default)
  );
  setTimeout(() => {
    const input = document.querySelector("input");
    if (input.value !== (failure ? "" : "Should I move?") ||
        sessionStorage.getItem("predictor-demo-question") !== null || events.length) {
      throw Error("Expected a one-use draft with no automatic submission");
    }
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(input, "Can I wait?");
    input.dispatchEvent(new Event("input", { bubbles: true }));
    setTimeout(() => document.querySelector("button").click(), 50);
  }, 200);
  setTimeout(() => {
    const expected = [["POST", "/api/predict"], ["GET", "/api/predict/demo/status"]];
    if (!failure) expected.push(["GET", "/api/predict/demo/results"]);
    const actual = document.body.innerText;
    const correct = actual.includes(answer) && actual.includes("Can I wait?") &&
      !document.querySelector("input").disabled && !actual.includes("Running simulation") &&
      actual.includes("Simulation complete!") === !failure &&
      JSON.stringify(events) === JSON.stringify(expected.map(row => [...row, "Bearer synthetic"]));
    document.body.dataset.result = correct ? "pass" : "failed";
  }, 8000);
}

try {
  const scripts = libs.map(lib => fs.readFileSync(path.join("node_modules", lib), "utf8") +
    "\n;window.react=window.React;").join("\n");
  for (const failure of [false, true]) {
    const file = path.join(tmp, failure ? "failure.html" : "success.html");
    fs.writeFileSync(file, '<main></main><script src="app.js"></script>');
    fs.writeFileSync(path.join(tmp, "app.js"), scripts + `
      const process = {env: {NEXT_PUBLIC_API_URL:"https://test.invalid"}};
      const deps = {react: React, clsx, "lucide-react": LucideReact,
        "./supabase": {supabase: {auth: {getSession: async () =>
          ({data: {session: {access_token: "synthetic"}}})}}}};
      const require = key => deps[key];
      ${bundle}
      (${exercise})(${failure});`);
    const html = execFileSync(chrome, ["--headless", "--disable-background-networking",
      "--host-resolver-rules=MAP * ~NOTFOUND",
      "--user-data-dir=" + path.join(tmp, String(failure)), "--virtual-time-budget=9500",
      "--dump-dom", pathToFileURL(file).href], { encoding: "utf8", timeout: 30000, windowsHide: true });
    assert.match(html, /data-loading="true"/);
    assert.match(html, /data-result="pass"/);
    console.log("PASS", failure ? "failed job" : "completed job");
  }
} finally {
  fs.rmSync(tmp, {recursive: true, force: true, maxRetries: 4});
}
