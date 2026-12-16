// Wraps a context-mode hook: Code Mode calls (tool_use_id "repl_...") feed a script, not the model, so
// the hook must not deny a big Read or fold its output into a search pointer. Usage: node ctx-repl-pass.mjs <hook.mjs> [args...]
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";

const [hook, ...args] = process.argv.slice(2);
const stdin = readFileSync(0, "utf8");
let call = {};
try { call = JSON.parse(stdin) ?? {}; } catch {}
// Off unless ARMARIUM_CTX_REPL_PASS=1: until an A/B run has measured it, every call goes to the hook unchanged.
const isRepl = process.env.ARMARIUM_CTX_REPL_PASS === "1" && typeof call.tool_use_id === "string" && call.tool_use_id.startsWith("repl_");
const event = call.hook_event_name;

if (isRepl && event === "PreToolUse" && call.tool_name === "Read") process.exit(0);

const r = spawnSync(process.execPath, [hook, ...args], { input: stdin, encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
if (isRepl && (event === "PostToolUse" || event === "PostToolUseFailure")) process.exit(0); // indexed, output left alone
process.stdout.write(r.stdout ?? "");
process.stderr.write(r.stderr ?? "");
process.exitCode = r.status ?? 1; // not process.exit: it can cut a large write to a pipe
