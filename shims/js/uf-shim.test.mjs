// node --test shims/js/ : the shim against a fake `uf` on PATH.

import assert from "node:assert/strict";
import { chmodSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join } from "node:path";
import { test } from "node:test";

// every directory of this run lives under one root, removed when the process exits
const ROOT = mkdtempSync(join(tmpdir(), "uf-shim-"));
process.on("exit", () => rmSync(ROOT, { recursive: true, force: true }));

import { gate, inRange, withReport } from "./uf-shim.mjs";

// A fake uf is a node script with a shebang; Windows cannot spawn one without a shell.
const FAKE = process.platform === "win32" ? "a fake uf script needs a POSIX shebang" : false;

const DENY = JSON.stringify({ hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: "no approved change" } });
const ALLOW = JSON.stringify({ hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "allow" } });

function fakeUf({ hook = "", version = "uf 1.4.2", sleep = 0, exit = 0 } = {}) {
  const bin = mkdtempSync(join(ROOT, "bin-"));
  const file = join(bin, "uf");
  writeFileSync(file, `#!/usr/bin/env node
const args = process.argv.slice(2);
if (args[0] === "--version") { console.log(${JSON.stringify(version)}); process.exit(0); }
let input = "";
process.stdin.on("data", (c) => { input += c; });
process.stdin.on("end", () => {
  JSON.parse(input);
  setTimeout(() => { process.stdout.write(${JSON.stringify(hook)}); process.exit(${exit}); }, ${sleep});
});
`);
  chmodSync(file, 0o755);
  return { PATH: [bin, dirname(process.execPath)].join(delimiter) };
}

const noUf = () => ({ PATH: mkdtempSync(join(ROOT, "empty-")) });

function project(range) {
  const root = mkdtempSync(join(ROOT, "proj-"));
  mkdirSync(join(root, ".git"));
  mkdirSync(join(root, ".ultra_flow"));
  if (range) writeFileSync(join(root, ".ultra_flow", "config.toml"), `uf_version = "${range}"\n`);
  return root;
}

function plain() {
  const root = mkdtempSync(join(ROOT, "plain-"));
  mkdirSync(join(root, ".git"));
  return root;
}

const write = (cwd, env, runtime = "pi", timeoutMs) =>
  gate({ runtime, event: "PreToolUse", tool: "write", payload: { cwd, tool_name: "write" }, cwd, env, timeoutMs });

test("deny maps to the pi block", { skip: FAKE }, async () => {
  assert.deepEqual(await write(project(), fakeUf({ hook: DENY })), { block: true, reason: "no approved change" });
});

test("deny maps to an opencode throw", { skip: FAKE }, async () => {
  await assert.rejects(write(project(), fakeUf({ hook: DENY }), "opencode"), { message: "no approved change" });
});

test("a deny from uf blocks outside a uf project too: uf decided", { skip: FAKE }, async () => {
  assert.equal((await write(plain(), fakeUf({ hook: DENY }))).block, true);
});

test("allow and silence pass through, never as an allow", { skip: FAKE }, async () => {
  assert.equal(await write(project(), fakeUf({ hook: ALLOW })), undefined);
  assert.equal(await write(project(), fakeUf({ hook: "" })), undefined);
});

test("a timeout blocks writes in a uf project and passes outside", { skip: FAKE }, async () => {
  const env = fakeUf({ hook: DENY, sleep: 5000 });
  const blocked = await write(project(), env, "pi", 300);
  assert.equal(blocked.block, true);
  assert.match(blocked.reason, /timed out/);
  assert.equal(await write(plain(), env, "pi", 300), undefined);
});

test("a crashing uf blocks writes in a uf project", { skip: FAKE }, async () => {
  assert.match((await write(project(), fakeUf({ exit: 1 }))).reason, /uf hook failed \(exit code 1\)/);
});

test("a missing uf blocks writes in a uf project with the install command", async () => {
  const blocked = await write(project(">=1.4,<2"), noUf());
  assert.equal(blocked.block, true);
  assert.match(blocked.reason, /uv tool install "ultra-flow>=1\.4,<2"/);
});

test("a missing uf passes outside a uf project, on reads and with ULTRA_FLOW=off", async () => {
  assert.equal(await write(plain(), noUf()), undefined);
  const cwd = project();
  assert.equal(await gate({ runtime: "pi", event: "PreToolUse", tool: "read", payload: {}, cwd, env: noUf() }), undefined);
  assert.equal(await gate({ runtime: "pi", event: "SessionStart", payload: {}, cwd, env: noUf() }), undefined);
  assert.equal(await write(cwd, { ...noUf(), ULTRA_FLOW: "off" }), undefined);
});

test("a uf outside the pinned range blocks writes with the install command", { skip: FAKE }, async () => {
  const blocked = await write(project(">=1.4,<2"), fakeUf({ version: "uf 2.0.0" }));
  assert.match(blocked.reason, /uf 2\.0\.0 is outside.*uv tool install "ultra-flow>=1\.4,<2"/);
  assert.equal(await write(project(">=1.4,<2"), fakeUf({ version: "uf 1.4.2" })), undefined);
});

test("inRange reads ranges as uf's health.in_range does", () => {
  assert.equal(inRange("1.4.0", ">=1.4,<2"), true);
  assert.equal(inRange("1.3.9", ">=1.4,<2"), false);
  assert.equal(inRange("2.0", ">=1.4,<2"), false);
  assert.equal(inRange("1.4", ">=1.4.0"), false); // (1, 4) < (1, 4, 0), as in Python
});

test("the uf report reaches the content the model reads", () => {
  const parts = withReport({ output: "done", content: [{ type: "text", text: "done" }], metadata: { a: 1 } }, "uf scope");
  assert.deepEqual(parts.content, [{ type: "text", text: "done" }, { type: "text", text: "uf scope" }]);
  assert.equal(parts.output, "done\n\nuf scope");
  assert.deepEqual(parts.metadata, { a: 1 });
  assert.equal(withReport({ content: "done" }, "uf scope").content, "done\n\nuf scope");
  assert.deepEqual(withReport(undefined, "uf scope").content, [{ type: "text", text: "uf scope" }]);
});
