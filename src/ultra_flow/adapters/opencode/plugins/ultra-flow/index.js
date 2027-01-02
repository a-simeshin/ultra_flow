import { Plugin } from "@opencode/plugin";
import { dirname, resolve } from "node:path";
import { callUf, findProject, gate, withReport } from "./uf-shim.mjs";

const tools = new Set(["write", "edit", "skill", "shell"]);
const after = new Set(["write", "edit", "subagent"]);
export default Plugin.define({
  id: "ultra-flow",
  async setup(ctx) {
    const cwd = ctx.location.directory;
    const context = new Map();
    const payload = (hook_event_name, event) => ({ ...event, cwd, hook_event_name });

    await ctx.session.hook("prompt", async (event) => {
      const id = event.sessionID;
      const parts = [];
      async function collect(name, data, timeoutMs) {
        const result = await callUf("opencode", name, payload(name, data), { cwd, timeoutMs });
        const text = result.output?.hookSpecificOutput?.additionalContext;
        if (text) parts.push(text);
      }
      if (!context.has(id)) await collect("SessionStart", { sessionID: id }, 10000);
      await collect("UserPromptSubmit", event, 10000);
      context.set(id, parts);
    });
    await ctx.session.hook("context", (event) => {
      for (const text of context.get(event.sessionID) ?? []) event.system.push({ type: "text", text });
    });
    await ctx.tool.hook("execute.before", async (event) => {
      if (!tools.has(event.tool)) return;
      const path = event.input?.path;
      await gate({ runtime: "opencode", event: "PreToolUse", tool: event.tool,
        payload: payload("PreToolUse", event), timeoutMs: 10000,
        cwd: typeof path === "string" ? findProject(dirname(resolve(cwd, path))) ?? cwd : cwd });
    });
    // After a write or a subagent: uf formats the file or reports the subagent's artifact; it never blocks.
    await ctx.tool.hook("execute.after", async (event) => {
      if (!after.has(event.tool) || event.status !== "completed") return;
      const data = { tool: event.tool, input: event.input ?? {}, sessionID: event.sessionID };
      const result = await callUf("opencode", "PostToolUse", payload("PostToolUse", data), { cwd, timeoutMs: 30000 });
      const text = result.output?.hookSpecificOutput?.additionalContext;
      if (text) event.result = withReport(event.result, text);
    });
  },
});

