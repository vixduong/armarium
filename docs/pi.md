# Pi

`pi/` is a package for [pi](https://github.com/earendil-works/pi). Once installed, it gives every pi run the rules of this repo and three checks on tool calls. Pi runs none of the Claude Code hooks; the checks stand in for them.

| File | What it is |
|---|---|
| `pi/AGENTS.md` | the rules of `claude/common/CLAUDE.md`, written for pi's tools, the `pi-subagents` agents and pi's way of loading a skill |
| `pi/armarium-pi/index.ts` | the extension: it adds `AGENTS.md` to the prompt and runs the checks |
| `pi/package.json` | names the extension, so pi finds it in the package |
| `pi/settings.example.json` | the owner's pi `settings.json` minus per-machine state |
| `pi/test_armarium_pi.py` | the self-test, which `bin/check` runs; it needs node 22.18 or later and skips without node |

## Install

Install it once with `pi install /path/to/armarium/pi` on any OS, or put that path in `packages` in your `settings.json`, as the last entry in `settings.example.json` shows. Check with `pi list`: until the package is listed there, no pi run has any of the checks below. The repo's own `.pi/settings.json` does not count for `pi --print`, which ignores project files unless you pass `--approve`.

## What it loads

Pi loads `pi/armarium-pi/index.ts` from the repo, and before each run the extension adds `AGENTS.md` to the prompt, ahead of any project `AGENTS.md`, with its `~/.pi/agent/` paths pointed at `claude/common/`. So `CODING_STANDARDS.md` and `rules/` are read from the clone. Subagent runs and `--no-context-files` runs skip the rules, the same as a global `~/.pi/agent/AGENTS.md`. An edit to `AGENTS.md` applies from the next prompt. If an older install left `AGENTS.md`, `CODING_STANDARDS.md`, `RTK.md` or `rules/` in `~/.pi/agent`, remove them: nothing reads them, and a leftover `AGENTS.md` loads the rules twice.

`pi/AGENTS.md` and `claude/common/CLAUDE.md` change together: `bin/check` warns when a commit stages one without the other, and holds `AGENTS.md` to 5000 bytes. The record of each rule is in [rule-origins.md](rule-origins.md).

## Settings

`settings.example.json` is the owner's `settings.json` minus per-machine state. Merge the parts you want by hand and replace `/Users/YOU`. It sets:

- the provider `pi-claude-cli`, with `claude-sonnet-5-6` at thinking `high` as the default model;
- nine packages: ponytail, `pi-subagents`, `pi-web-access`, `pi-context-view`, `pi-cc-extensions`, `context-mode`, humanizer, `pi-claude-cli` and this repo's `pi/`;
- the model and thinking of each subagent under `subagents.agentOverrides`: `scout` and `researcher` on haiku at `medium`, `worker` on sonnet at `high`, `reviewer` on opus at `high`, `oracle` on fable at `medium`;
- `contextMode.excludeTools` with `subagent`, so context-mode leaves a subagent's result whole.

On a machine that runs pi, `bin/check` warns when `~/.pi/agent/settings.json` does not load this package, or when its `agentOverrides` or `contextMode` differ from the example.

## Checks

1. A destructive or credential command waits for your yes. The patterns cover `drop database`, `drop table`, `truncate table`, `kill`, `rm -r`, a force push, `git reset --hard`, `git clean -f`, `git checkout .`, `git restore .`, `git branch -D`, `git stash drop`, `git remote set-url`, `--no-verify`, a git credential helper and `gh auth token`. The check reads `bash` and the context-mode tools that run shell code (`ctx_execute`, `ctx_execute_file`, `ctx_batch`). A `bash` call made from a `codemode` script is checked the same way.
2. A `write` or `edit` into a `.git` directory waits for your yes as well.
3. Each `bash` command of a `reviewer` or `oracle` subagent goes to `claude/common/hooks/bash-ban-shell-writes`, the hook Claude Code runs, and is blocked when the hook blocks it: those two write no file from `bash` at all. This needs `python3` or `python` on PATH; without it the command runs unchecked. No other session's `bash` command is checked for file writes.

With no UI, as in `pi --print`, a command that needs a yes is blocked and the model has to ask in its reply. A question left unanswered for 60 seconds counts as a no.

## Limits

The command checks match patterns in the text. They catch the usual spellings, but miss a command hidden in a variable, `eval`, a script file or another language.

## Subagents

armarium-pi registers itself with pi-subagents as a required child extension, so every pi subagent loads it, whatever its agent settings say, and a subagent launch fails if it cannot. A subagent has no UI, so a matched command is always blocked there, even if the parent agent approves it. Agents that run an external CLI (`claude-code`, `codex-exec`, `cursor-agent`) or on another machine cannot load a pi extension, so pi-subagents refuses to launch them while armarium-pi is loaded. The other rules depend on the model alone.

## In the package, not loaded

- `pi/web-search.example.json` has one key, `fetchRouting.allowRemoteHostedProviders: true`. No file in the repo reads it or says where it goes. It stays as the owner's web search setting; the docs of the pi package that reads that key say where to put it.
