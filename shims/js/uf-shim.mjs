// The hook shim for plugin-based runtimes: it runs `uf hook <runtime> <event>` and turns a deny into the runtime's
// native block. No npm dependencies: adapters copy this file next to their plugin. The contract is in README.md.

import { spawn } from "node:child_process";
import { existsSync, readFileSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";

export const TIMEOUT_MS = 10000;

// Per runtime: the native tool names that write files, and how a block is expressed.
const piBlock = (reason) => ({ block: true, reason });
export const RUNTIMES = {
  // tool.execute.before: a thrown error rejects the call before the tool runs.
  opencode: { writes: new Set(["write", "edit", "patch", "apply_patch"]), block: (reason) => { throw new Error(reason); } },
  // pi.on("tool_call"): returning { block: true, reason } blocks the call; reason is the tool error the model sees.
  pi: { writes: new Set(["write", "edit"]), block: piBlock },
  "oh-my-pi": { writes: new Set(["write", "edit"]), block: piBlock },
};

const OFF = "set ULTRA_FLOW=off to pass everything on your own responsibility";

/** Run `uf hook` for one event and return the runtime's native block, or undefined to let the call through. */
export async function gate({ runtime, event, payload, tool, cwd = process.cwd(), env = process.env, timeoutMs = TIMEOUT_MS }) {
  const mapping = RUNTIMES[runtime];
  if (!mapping) throw new Error(`uf-shim: no mapping for runtime ${runtime}`);
  const write = tool !== undefined && mapping.writes.has(tool);
  const root = write && env.ULTRA_FLOW !== "off" ? findProject(cwd) : null;
  if (root) {
    const range = ufVersion(root);
    const problem = range && (await outOfRange(range, cwd, env, timeoutMs));
    if (problem) return mapping.block(problem);
  }
  const result = await callUf(runtime, event, payload, { cwd, env, timeoutMs });
  if (result.error) {
    if (!root) return undefined; // reads, other events and non-uf projects never depend on uf
    const install = installCommand(ufVersion(root));
    return mapping.block(result.missing
      ? `uf is not installed, so ultra_flow blocks product writes in this project. Install it: ${install}; or ${OFF}.`
      : `uf hook failed (${result.error}), so ultra_flow blocks product writes. Run uf doctor; or ${OFF}.`);
  }
  const reason = denyReason(result.output);
  return reason === undefined ? undefined : mapping.block(reason);
}

/** Spawn uf (no shell) with the event JSON on stdin: { output } on success, { error, missing } on failure. */
export function callUf(runtime, event, payload, { cwd = process.cwd(), env = process.env, timeoutMs = TIMEOUT_MS } = {}) {
  return run(["hook", runtime, event], JSON.stringify(payload ?? {}), { cwd, env, timeoutMs }).then((r) => {
    if (r.error) return r;
    if (!r.stdout.trim()) return { output: null };
    try {
      return { output: JSON.parse(r.stdout) };
    } catch {
      return { error: "unreadable output" };
    }
  });
}

/** The deny reason in uf's output (the Claude Code compatible shape), or undefined: allow is never passed on. */
export function denyReason(output) {
  const spec = output?.hookSpecificOutput;
  return spec?.permissionDecision === "deny" ? String(spec.permissionDecisionReason ?? "denied by ultra_flow") : undefined;
}

function run(args, stdin, { cwd, env, timeoutMs }) {
  return new Promise((done) => {
    let child;
    try {
      child = spawn("uf", args, { cwd, env, windowsHide: true });
    } catch (err) {
      return done({ error: err.message, missing: err.code === "ENOENT" });
    }
    let stdout = "";
    const timer = setTimeout(() => {
      child.kill("SIGKILL");
      done({ error: `timed out after ${timeoutMs / 1000} s` });
    }, timeoutMs);
    child.stdout.on("data", (chunk) => { stdout += chunk; });
    child.stdin.on("error", () => {}); // uf may exit before reading stdin; the exit code decides
    child.on("error", (err) => {
      clearTimeout(timer);
      done({ error: err.message, missing: err.code === "ENOENT" });
    });
    child.on("close", (code) => {
      clearTimeout(timer);
      done(code === 0 ? { stdout } : { error: `exit code ${code}` });
    });
    child.stdin.end(stdin);
  });
}

/** The uf project root above cwd, as uf finds it: `.ultra_flow/` wins, a plain `.git/` without it ends the search. */
export function findProject(cwd) {
  // ponytail: a linked worktree uses its own committed .ultra_flow/, not the main checkout's state as uf does
  for (let d = resolve(cwd); ; d = dirname(d)) {
    if (isDir(join(d, ".ultra_flow"))) return d;
    if (isDir(join(d, ".git")) || dirname(d) === d) return null;
  }
}

function isDir(path) {
  try {
    return statSync(path).isDirectory();
  } catch {
    return false;
  }
}

function ufVersion(root) {
  const file = join(root, ".ultra_flow", "config.toml");
  // ponytail: a regex for one top-level string key, not a TOML parser
  const found = existsSync(file) && /^\s*uf_version\s*=\s*["']([^"']+)["']/m.exec(readFileSync(file, "utf8"));
  return found ? found[1] : null;
}

function installCommand(range) {
  return range ? `uv tool install "ultra-flow${range}"` : "uv tool install ultra-flow";
}

const versions = new Map(); // one `uf --version` per PATH: plugins live for the whole session

async function outOfRange(range, cwd, env, timeoutMs) {
  const key = env.PATH ?? env.Path ?? "";
  if (!versions.has(key)) {
    const r = await run(["--version"], "", { cwd, env, timeoutMs });
    versions.set(key, r.error ? null : (/\d+(?:\.\d+)+/.exec(r.stdout) ?? [null])[0]);
  }
  const version = versions.get(key);
  if (version === null) return null; // missing or broken uf: the hook call below reports it
  if (inRange(version, range)) return null;
  return `uf ${version} is outside this project's uf_version "${range}", so ultra_flow blocks product writes. `
    + `Install a matching one: ${installCommand(range)}; or ${OFF}.`;
}

const OPS = { "==": (c) => c === 0, "!=": (c) => c !== 0, "<=": (c) => c <= 0, ">=": (c) => c >= 0, "<": (c) => c < 0, ">": (c) => c > 0, "~=": (c) => c >= 0 };

/** The same reading of a version range as uf's health.in_range: numeric release parts only, ~= as >=. */
export function inRange(version, range) {
  const parts = (v) => (v.match(/\d+/g) ?? []).slice(0, 3).map(Number);
  const cmp = (a, b) => {
    for (let i = 0; i < Math.max(a.length, b.length); i++) if ((a[i] ?? -1) !== (b[i] ?? -1)) return (a[i] ?? -1) - (b[i] ?? -1);
    return 0;
  };
  return range.split(",").every((p) => {
    const [, op, bound] = /^\s*(==|!=|<=|>=|~=|<|>)\s*(\S+)/.exec(p) ?? [];
    return op ? OPS[op](cmp(parts(version), parts(bound))) : false;
  });
}

/** Append the uf report to an OpenCode tool result: the model reads `content` (text or parts), `output` is kept in step. */
export function withReport(result, text) {
  const content = typeof result?.content === "string" ? `${result.content}\n\n${text}`
    : [...(Array.isArray(result?.content) ? result.content : []), { type: "text", text }];
  const output = typeof result?.output === "string" ? { output: `${result.output}\n\n${text}` } : {};
  return { ...(result ?? {}), ...output, content };
}
