# Armarium

My Claude Code setup in one repo: a global `CLAUDE.md`, a `settings.json` example, hooks, subagents, rules and the notes that go with them. Copy what you like, and tell me what is wrong with the rest.

*Armarium* is Latin for a chest where tools and records are kept. This one holds a rule set and a toolbox.

## What the rules do

`CLAUDE.md` is eight short paragraphs and two lists, 2,552 bytes.

- **Done, for code**: the gate is green after the last edit, a new behaviour or a fix has a test seen failing in its own step first, a bug is fixed where it starts, and docs and callers follow the change.
- **Compatibility**: a renamed key or name keeps working, its test is written first, and the user is told how to go back.
- **Git**, **Review**, **Ask first**, **Delegate**, **Prose** and **Blocked**: `git status` around a commit, one `reviewer` pass on a big or risky diff, a question before anything that cannot be undone, when to hand work to an agent, plain prose, and a stop on a missing key, tool or service.
- **Tools** and **Context** say where search, the code graph, agents and the UI, scene and video gates are, and which file overrides which.

Three hooks can block a tool call:

- `agent-no-downgrade` blocks a subagent call on a weaker model than the agent's own, or a `reviewer` or `oracle` call at lower effort than the session's.
- `write-fold-guard` refuses a write whose text is a truncated-output pointer where the file's content should be.
- `bash-ban-shell-writes` keeps the read-only `reviewer` and `oracle` agents from writing files through the shell.

Six more run at session start: `armarium-links`, `memory-repo-symlink`, `skill-model-invocable`, `skill-patch`, `cbm-session-reminder` and `codemode_ponytail_band.py`. [docs/hooks.md](docs/hooks.md) says what each one does.

The five subagents are `explorer` and `researcher` (haiku), `worker` (sonnet), `reviewer` (opus) and `oracle` (fable). `agent-tuning.md` has their effort levels and says when to change a model. Three rule files load by path, for UI, scene and video work.

## What it costs and what it buys

Until December 2026 `CLAUDE.md` was 13,802 bytes: a routing table, a `Flow:` line before every task, an exit checklist, and two Stop hooks that enforced them. I measured that version against shorter ones and kept the shortest that lost nothing I could measure. The docs here call that cut L0.

Ten small coding scenarios on Opus, three runs per cell:

| | Cost | Wall time |
|---|---|---|
| This version against the one before | 0.41x | 0.4x |
| This version against a session with no config | 2.52x | 2.6x |
| The one before against a session with no config | 6.1x | 6.8x |

All three passed every outcome check, 87 of 87. The extra cost over no config pays for process. In the two bug-fix scenarios a session with this config saw its new test fail before it wrote the fix in 6 of 6 runs, and a session with no config in 0 of 6.

The plugins had a round of their own, five scenarios with six to nine runs per cell. Ponytail at level `ultra` cost 0.8x and took 0.7x the time of the same rules without it, so it is on. Context-mode and a higher effort level showed no gain, so context-mode is off and effort stays `medium`.

These numbers come from one model, small tasks on fixtures and three runs per cell, so only a large effect shows. The kits are in a private repo. [docs/rule-origins.md](docs/rule-origins.md) has the numbers paragraph by paragraph and the incident behind each rule. I am leaving the rules alone for 14 days of real work on my two machines before I judge them again.

## What is inside

```
claude/common/    shared by every OS: CLAUDE.md, CODING_STANDARDS.md, agent-tuning.md,
                  agents/, bin/, hooks/, rules/, skills/
claude/unix/      macOS and Linux: bash hooks, status line, settings.example.json
claude/windows/   Python ports of those hooks, status line, installer, settings.example.json
claude/cloud/     setup.sh, the install for cloud sessions at claude.ai/code
pi/               the same rule set for the pi coding agent, as a pi package
bin/              check (the repo gate), hook-diff, hook-bench, skill-reach, wsl-check
docs/             the detail this page leaves out
```

`claude/common/` plus one OS folder mirror `~/.claude`.

| Read | For |
|---|---|
| [docs/hooks.md](docs/hooks.md) | what each hook blocks or does, and its self-test |
| [docs/requirements.md](docs/requirements.md) | the tools, plugins and skills the files call, and where to get them |
| [docs/tools.md](docs/tools.md) | the skills and scripts that ship here, and the repo gate |
| [docs/pi.md](docs/pi.md) | installing the pi package and what it checks |
| [claude/windows/README.md](claude/windows/README.md) | the Windows install and its known gaps |
| [docs/cloud.md](docs/cloud.md) | the install for cloud sessions, and what was checked there |
| [docs/rule-origins.md](docs/rule-origins.md) | the incident and evidence behind each rule |

## Install

Back up `~/.claude` first.

```bash
git clone https://github.com/vixduong/armarium.git
cd armarium
cp -Ri claude/common/. claude/unix/. ~/.claude/
```

`-i` asks before each overwrite. The copy leaves your `settings.json` alone: the repo ships only `settings.example.json`, so nothing changes your permissions until you choose to. Then install the [requirements](docs/requirements.md).

To follow the repo instead of copying it, link each file and enable the `armarium-links` hook, which links files added later. The loop skips a file that already exists in `~/.claude`, so move yours aside first if you want the repo's version:

```bash
git ls-files claude/common claude/unix | grep -v settings.example.json | while read f; do d=~/.claude/${f#claude/*/}; mkdir -p "$(dirname "$d")"; [ -e "$d" ] || ln -s "$PWD/$f" "$d"; done
```

Windows, pi and cloud sessions have their own steps: [claude/windows/README.md](claude/windows/README.md), [docs/pi.md](docs/pi.md) and [docs/cloud.md](docs/cloud.md).

Before you commit here, run `git config core.hooksPath .githooks` once, so `bin/check` runs on each commit.

### Settings

Settings are opt-in. Copy into your own `settings.json` only the blocks you want from `settings.example.json`, at least the `hooks` block if you want the hooks to run. Read these before you copy them:

- `permissions.defaultMode` is `auto`, and `skipDangerousModePermissionPrompt` and `skipAutoPermissionPrompt` are on, so Claude Code stops asking before many actions.
- `permissions.deny` has 84 rules: reads of `.env`, `~/.ssh` and `~/.aws`, and the git commands that throw work away (any with `--hard`, `clean`, `checkout --` and `checkout .`, `restore`, `stash drop` and `stash clear`, and `checkout` or `switch` with `-f`, `--force` or `--discard-changes`).
- The model choices are mine: `haiku` as the default model, effort `medium`. There is no `advisorModel`: Claude Code turns the advisor off on 2027-01-05 for subscription and Console accounts. Delete the key from your `settings.json` if you have it.
- Ponytail is on at level `ultra` (env key `PONYTAIL_DEFAULT_MODE`) and context-mode is off. [docs/requirements.md](docs/requirements.md) says how to change either.

## Upgrading from an install made before L0

First pull the repo, and on a copy install run the `cp` line of Install again. No step copies `settings.example.json` over your `settings.json`, so then edit the live file by hand against `claude/unix/settings.example.json`:

1. `hooks.Stop`: delete the block. `flow-skill-check` and `reviewer-gate` are gone from the repo; on a symlink install their links dangle and fail with exit 127 at the end of every turn, and on a copy install the old copies keep running.
2. `hooks.PreToolUse`, matcher `Bash`: keep only `bash-ban-shell-writes`; drop `bash-ban-raw-tools` and the `run-cli-hook rtk hook claude` entry.
3. `env.PONYTAIL_DEFAULT_MODE`: `"ultra"`.
4. `enabledPlugins`: `"context-mode@context-mode": false`, in the same edit as step 2.
5. `availableModels` and `modelSettings`: as in the example. Delete `advisorModel`: the example no longer has it.
6. `permissions.deny`: copy the array from the example.
7. Remove from `~/.claude/hooks` the five files the repo no longer has: `flow-skill-check`, `reviewer-gate`, `route.py`, `test_flow_skill_check.py` and `test_reviewer_gate.py`. On a symlink install they are dangling links, which `armarium-links` names at session start; on a copy install they are stale copies.

## Read before you copy

- `CLAUDE.md` points at `~/.claude/agent-tuning.md`, `~/.claude/CODING_STANDARDS.md` and `~/.claude/rules/`, which the install copies from `claude/common/`.
- `memory-repo-symlink` moves a project's memory folder into its repo and links it back. Read its entry in [docs/hooks.md](docs/hooks.md) before you enable it.
- `claude/common/playbooks/` and `RTK.md` are the process notes of the version before L0. Nothing loads them now.
- `claude-md-audit` writes its reports to `/Users/Shared/claude-evals/` and adds rows to `~/projects/armarium/docs/rule-origins.md`. [docs/tools.md](docs/tools.md) lists the paths to change in its `SKILL.md`. Its prices in `session_audit.py` date from November 2026, and those of the 5.6 models from 2026-12-22.
- `config-finding` is a skill the model calls itself when the config fails in a session. It offers to file an issue in my private repo `vixduong/armarium-audits`: change the repo in its `SKILL.md`, or remove the skill.
- I run macOS and zsh, and Windows 11 on a second machine. CI runs the self-tests on Linux, macOS and Windows; I have not used the setup on Linux, apart from cloud sessions ([docs/cloud.md](docs/cloud.md)).

## Feedback

Issues and pull requests are welcome. I most want opinions on three things: whether each paragraph of `CLAUDE.md` earns its place, the size and risk line of the Review paragraph, and the model and effort tiers in `agent-tuning.md`.

## License

MIT for the files in this repo. The plugins and skills in the tables belong to their authors and carry their own licenses.
