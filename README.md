# Armarium

My Claude Code setup in one repo: a global `CLAUDE.md`, `settings.json`, hooks, subagents, rules and the notes that go with them. Copy what you like, and tell me what is wrong with the rest.

*Armarium* is Latin for a chest where tools and records are kept. This one holds a rule set and a toolbox.

## What the rules do

`CLAUDE.md` is eight short paragraphs and two lists.

- **Done, for code**: the gate is green after the last edit, a new behaviour or a fix has a test seen failing in its own step first, a bug is fixed where it starts, and docs and callers follow the change.
- **Compatibility**: a renamed key or name keeps working, its test is written first, and the user is told how to go back.
- **Git**, **Review**, **Ask first**, **Delegate**, **Prose** and **Blocked**: `git status` around a commit, one `reviewer` pass on a big or risky diff, a question before anything that cannot be undone, when to hand work to an agent, plain prose, and a stop on a missing key, tool or service.
- **Tools** and **Context** say where search, the code graph, agents and the UI, scene and video gates are, and which file overrides which.

Hooks enforce the rules a model tends to skip. `agent-no-downgrade`, `write-fold-guard` and `bash-ban-shell-writes` (for `reviewer` and `oracle` only) block a tool call, and six more run at session start. `flow-skill-check` and `reviewer-gate` were removed in L0; `bash-ban-raw-tools`, and `run-cli-hook`, which ran `rtk` on each Bash call, are not wired since L0. [docs/hooks.md](docs/hooks.md) says what each one does, and [docs/rule-origins.md](docs/rule-origins.md) records the incident behind each rule.

## What is inside

```
claude/common/    shared by every OS: CLAUDE.md, CODING_STANDARDS.md, agent-tuning.md,
                  agents/, hooks/, playbooks/, rules/, skills/
claude/unix/      macOS and Linux: bash hooks, status line, settings.example.json
claude/windows/   Python ports of those hooks, status line, installer
pi/               the same rule set for the pi coding agent, as a pi package
bin/              check (the repo gate) and hook-diff
docs/             the detail this page leaves out
```

`claude/common/` plus one OS folder mirror `~/.claude`.

| Read | For |
|---|---|
| [docs/hooks.md](docs/hooks.md) | what each hook blocks or does, and its self-test |
| [docs/requirements.md](docs/requirements.md) | the tools, plugins and skills the files call, and where to get them |
| [docs/tools.md](docs/tools.md) | the `claude-md-audit` skill, `bin/check`, `bin/hook-diff` and the sync scripts |
| [docs/pi.md](docs/pi.md) | installing the pi package and what it checks |
| [claude/windows/README.md](claude/windows/README.md) | the Windows install and its known gaps |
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

Settings are opt-in. `settings.example.json` sets `defaultMode` to `auto` and turns on `skipDangerousModePermissionPrompt` and `skipAutoPermissionPrompt`, so Claude Code stops asking before many actions. It also pins my model choices (`haiku` as default, `claude-opus-5-6` as advisor) and turns on the ponytail plugin at level `ultra` (env key `PONYTAIL_DEFAULT_MODE`), with context-mode off; [docs/requirements.md](docs/requirements.md) says how to change either. Copy into your own `settings.json` only the blocks you want, at least the `hooks` block if you want the hooks to run.

Windows and pi have their own steps: [claude/windows/README.md](claude/windows/README.md) and [docs/pi.md](docs/pi.md).

Before you commit here, run `git config core.hooksPath .githooks` once, so `bin/check` runs on each commit.

## Upgrading from an install made before L0

No step copies `settings.example.json` over your `settings.json`, so edit the live file by hand against `claude/unix/settings.example.json`:

1. `hooks.Stop`: delete the block. `flow-skill-check` and `reviewer-gate` are gone from the repo; on a symlink install their links dangle and fail with exit 127 at the end of every turn.
2. `hooks.PreToolUse`, matcher `Bash`: keep only `bash-ban-shell-writes`; drop `bash-ban-raw-tools` and the `run-cli-hook rtk hook claude` entry.
3. `env.PONYTAIL_DEFAULT_MODE`: `"ultra"`.
4. `enabledPlugins`: `"context-mode@context-mode": false`, in the same edit as step 2.
5. `availableModels`, `modelSettings` and `advisorModel`: as in the example.
6. `permissions.deny`: copy the array from the example.
7. Remove the links in `~/.claude/hooks` to the five files the repo no longer has: `flow-skill-check`, `reviewer-gate`, `route.py`, `test_flow_skill_check.py` and `test_reviewer_gate.py`. `armarium-links` names such links at session start.

## Read before you copy
- `CLAUDE.md` points at `~/.claude/agent-tuning.md`, `~/.claude/CODING_STANDARDS.md` and `~/.claude/rules/`, which the install copies from `claude/common/`.
- `claude-md-audit` writes its reports to `/Users/Shared/claude-evals/` and adds rows to `~/projects/armarium/docs/rule-origins.md`. Change both paths in its step 7. Its prices in `session_audit.py` date from November 2026.
- I run macOS and zsh. CI runs the self-tests on Linux and Windows; I have not used the setup there.

## Feedback

Issues and pull requests are welcome. I most want opinions on three things: whether each paragraph of `CLAUDE.md` earns its place, the size and risk line of the Review paragraph, and the model and effort tiers in `agent-tuning.md`.

## License

MIT for the files in this repo. The plugins and skills in the tables belong to their authors and carry their own licenses.
