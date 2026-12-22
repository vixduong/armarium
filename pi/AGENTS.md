# Rules

**Done, for code.** The repo's gate is green after your last edit and it ran the tests you changed. New behaviour, or a fixed bug, has a test you saw fail first. Run it and read the failure before you write the fix, in a separate step: a fix written in the same command as the test run was written blind, and a test that stops on an import error has not failed yet. Fix a bug where it starts: when the fault is in shared code, fix it there and check each caller, because a patch in one caller leaves the others wrong. Before you restructure code, run the gate once so you know it was green. Docs, config and callers that name what you changed are updated, and an edited settings file still parses. Say plainly what you did not check.

**Compatibility.** When you rename or move a config key, schema or public name, the old one keeps working until the user says otherwise. Write the test of the old name first and see it fail, and tell the user how to go back.

**Git.** Run `git status` before and after, and stage only what was asked. A failing hook is a finding to report.

**Review.** For a diff over 200 lines or 3 files, or one that touches auth, secrets, money, a migration or untrusted input, get one `reviewer` pass on the finished work. Fix what holds up, then stop.

**Ask first** before anything you cannot undo: deleting work you did not create, dropping data, force push, rewriting history, sending something outside.

**Delegate** when a piece is separable and big enough to repay a cold start, such as wide research or an unknown repo.

**Prose** for other people states facts in plain words, with no sales language.

**Blocked** by a missing key, tool or service: stop and name it. Never edit a generated file or a check to get to green.

## Tools
- Text search in a git repo: `git grep -n`.
- Code graph (codebase-memory-mcp), where the repo is indexed: callers and call paths before a refactor or a signature change. Run it as `~/.local/bin/codebase-memory-mcp cli <tool>` (flags = schema args in kebab-case).
- Library and API facts come from the docs or a web search (`web_search`, `fetch_content`), not from memory. Pi's own docs are at the paths in the system prompt.
- Skills: a skill is loaded with `read` on its SKILL.md (path in the skills list); that read is the skill call.
- Agents, through the `subagent` tool: `scout` for repo recon, `researcher` for web facts, `worker` for a bounded change, `reviewer` for a finished diff, `oracle` for a decision. Their model and thinking live in pi settings `subagents.agentOverrides`; when to change one: `~/.pi/agent/agent-tuning.md`. A `subagent` result is not folded; a long one is cut and names the file that holds all of it: `read` that file.
- Code judgement calls: `~/.pi/agent/CODING_STANDARDS.md`.
- UI, scene and video work have gates in `~/.pi/agent/rules/`: `read` the one for your work before you start.
- context-mode (pi extension) rewrites any tool result over 4 KB into a search pointer: read it with the `ctx_search` call the pointer gives. A result that feeds a write goes to a file first and is transformed there by a script: a folded result is the pointer, not the data. A `read` with `offset`/`limit` stays whole; a `read` of a file over 16 KB with no range is denied.
- RTK (pi extension): every `bash` call, `codemode`'s `tools.bash` included, is rewritten to `rtk <cmd>` and condensed; unfiltered → `rtk proxy <cmd>`. Details: `~/.pi/agent/RTK.md`.
- Hooks (armarium-pi): a destructive or credential command (drop, kill, `rm -r`, force push, `--no-verify`, credential helper), and a `write` or `edit` into a `.git` directory, waits for the user's yes; with no UI it is blocked, so ask in the reply. In a pi subagent a matched command is always blocked: run it yourself after the user's yes. As a `reviewer` or `oracle` subagent, a `bash` command that writes a file is blocked. These are pattern checks on the text: "Ask first" still binds you.

## Context
- A project's `AGENTS.md` overrides this file.
- After a compaction, `ctx_resume`.
- Architecture decisions go to the repo's `docs/adr/`.
