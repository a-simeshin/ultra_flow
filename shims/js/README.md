# uf-shim.mjs: the hook shim for plugin-based runtimes

Runtimes whose hooks are JavaScript plugins (OpenCode, pi, oh-my-pi, dsh) do not run shell hook commands. Their
adapter plugin calls `gate()` from `uf-shim.mjs`, which runs `uf hook <runtime> <event>` and turns a deny into the
runtime's native block. The file has no npm dependencies: an adapter copies it next to its plugin.

## Call

```js
import { gate } from "./uf-shim.mjs";

const block = await gate({ runtime: "pi", event: "PreToolUse", tool: event.toolName, payload, cwd, timeoutMs: 10000 });
```

| Argument | Meaning |
|---|---|
| `runtime` | the key in `RUNTIMES` and the first argument of `uf hook` |
| `event` | the hook event name passed to `uf hook` |
| `payload` | the event JSON written to uf's stdin; its shape is the runtime dialect's input |
| `tool` | the native tool name on a tool call; omitted for other events |
| `cwd` | the session directory; uf and the project lookup start there |
| `timeoutMs` | the hook's own timeout, 10 seconds by default |

`gate()` returns whatever the runtime's `block` function returns (or throws), or `undefined` to let the call
through. `callUf()` returns uf's parsed output for events that need more than a block, such as added context.

## What uf prints

uf prints nothing or the Claude Code compatible hook output that the runtime dialect renders. A deny is
`hookSpecificOutput.permissionDecision: "deny"` with its reason in `permissionDecisionReason`. Anything else,
including `allow`, passes the call through unchanged: the shim never turns a verdict into an allow.

## The per-runtime mapping

`RUNTIMES[runtime]` has two fields:

| Field | Meaning |
|---|---|
| `writes` | native tool names that write files; only these fail closed when uf cannot answer |
| `block(reason)` | builds the native block from the deny reason |

| Runtime | Plugin hook | Block |
|---|---|---|
| `opencode` | `tool.execute.before` | throws an `Error(reason)`; a thrown error rejects the call before the tool runs |
| `pi` | `pi.on("tool_call")` | returns `{ block: true, reason }`; the reason is the tool error the model sees |
| `oh-my-pi` | `pi.on("tool_call")` | returns `{ block: true, reason }`, as pi |

A new runtime adds one entry in its adapter issue (dsh has none yet).

## When uf cannot answer

In an ultra_flow project (a `.ultra_flow/` directory above `cwd`, found as uf finds it), a write is blocked with the
reason and the next command when:

- `uf` is not on PATH: the reason gives the install command for the project's pinned range, for example
  `uv tool install "ultra-flow>=1.4,<2"`;
- `uf --version` is outside `uf_version` in `.ultra_flow/config.toml`, with the same install command; the version is
  probed once per PATH for the plugin's lifetime;
- `uf hook` times out, exits with an error or prints unreadable output.

Reads, other events and projects without `.ultra_flow/` pass. `ULTRA_FLOW=off` in the environment passes everything;
when uf runs, it records the ungated edit itself.

## Tests

```bash
node --test "shims/js/*.test.mjs"
```

The tests put a fake `uf` on PATH. A quoted glob works from Node 21; a bare directory argument is expanded only by
newer Node releases. On Windows the fake uf tests are skipped: a script with a shebang cannot be spawned without a
shell there.
