# Cloud sessions

A cloud session at claude.ai/code runs in a VM that reads nothing from the `~/.claude` of your machine. `claude/cloud/setup.sh` installs this repo into the VM's own `~/.claude` (`/root/.claude`), so a cloud session starts with the same `CLAUDE.md`, agents, rules, skills and blocking hooks as a local one.

## Install

Each cloud session runs in an environment, and an environment has a setup script that runs as root before Claude Code starts. Open the environment selector under the message box at claude.ai/code, edit your environment, and paste this into **Setup script**:

```bash
#!/bin/bash
# armarium: user-level Claude Code config for every cloud session; log in /opt/armarium-setup.log
rm -rf /opt/armarium
{ git clone --depth 1 https://github.com/vixduong/armarium.git /opt/armarium && bash /opt/armarium/claude/cloud/setup.sh; } >/opt/armarium-setup.log 2>&1
exit 0
```

You can also ask Claude in a cloud session to replace the environment's setup script with this text; it shows a card, and the change is saved when you accept it.

The default network level, **Limited** with package managers allowed, is enough: it reaches github.com, and the VM already has `jq` and `python3`.

The script then runs for every session that uses the environment, whatever repository the session has. A project's cloud threads use your default environment until you pick another in **Project settings > Environment**.

## What it installs

- `claude/common/` and `claude/unix/`, copied into `~/.claude` as in the Install section of the [README](../README.md).
- A `~/.claude/settings.json` with three things from `claude/unix/settings.example.json`: the three `PreToolUse` hooks, `env.PONYTAIL_DEFAULT_MODE` and `skillOverrides`. Its other keys are kept.
- Each plugin the example turns on (`ponytail` and `humanizer`), with `claude plugin marketplace add` and `claude plugin install`. Each rebuild installs the version its marketplace has that day: nothing pins one, and the example's `autoUpdate: false` is not carried over.
- The 30 skills in the `SKILLS` list of `claude/common/bin/update-skills.py`, which the script runs once. Then it runs, once, the two `SessionStart` hooks of the example that fix up installed skills: `skill-model-invocable review-animations` and `skill-patch` ([hooks.md](hooks.md)).
- `~/.claude/.ponytail-band` with `off`, the flag `/ponytail band off` writes: ponytail's band above the prompt stays hidden. The band mod itself stays registered, which matters only where Code Mode is on (the Code Mode row of [rule-origins.md](rule-origins.md)), and the script does not turn Code Mode on.
- The flag file `~/.claude/.ponytail-statusline-nudged`. Without it ponytail tells each new session to offer its statusline badge, because every cloud VM looks like a first run.

It leaves out the rest of the example, which is written for a local machine: the permission mode and `deny` rules, the model choices, the status line, and the other four `SessionStart` hooks. The programs in [requirements.md](requirements.md) are not installed either, apart from those the VM already has.

## When a change reaches the cloud

The setup script runs when the environment is first built. The result is kept as a snapshot and reused, and it is rebuilt when the setup script changes or after about two days. So a commit on `main` reaches new cloud sessions within about two days. To get it sooner, change the setup script, for example its comment line.

## Checked on 2026-12-24

Checked in new sessions on an Anthropic-hosted `Default` environment, each started on this repository. The commands ran inline in the environment's setup script; this file holds the same commands.

| What | Result |
|---|---|
| `/root/.claude/CLAUDE.md` | in the session's starting context, beside the repository's `CLAUDE.md` |
| The five agents | listed as subagent types |
| `agent-no-downgrade` | blocked an `Agent` call for `reviewer` with model `haiku` |
| `config-finding` | listed as a skill |
| `ponytail` 5.4.0, `humanizer` 5.0.2 | installed and enabled; the session started with `PONYTAIL MODE ACTIVE — level: ultra`, and the skills of both plugins were listed |
| `git clone` of a public repository the session does not have | allowed |
| `~/.claude/.ponytail-band` | reads `off` |
| `update-skills.py`, run by hand in a session | exit 0 after 11 s, 30 skills installed |
| ponytail's statusline offer | absent from the session's starting context |

Not checked:

- a session started on another repository, and a thread in a project;
- `bash-ban-shell-writes` and `write-fold-guard`, which are in `settings.json` but did not fire;
- the repo's three skills with `disable-model-invocation: true`, which are on disk and which only a slash command starts;
- a call that runs one of the five agents to its end;
- a pinned plugin version, and a `claude plugin` or `npx` call that hangs: the script sets no timeout, and `update-skills.py` waits up to 300 s for each of its five sources;
- the skill steps as part of a setup script: the skills listed in a new session, `skillOverrides` applied, `review-animations` callable.

## Remove

Clear the environment's setup script. Sessions that start after the next rebuild have an empty `~/.claude` again.

## Sources

- [Cloud environments](https://code.claude.com/docs/en/cloud-environments.md): what carries over from a local setup, setup scripts, environment caching, the GitHub proxy.
- [Projects](https://code.claude.com/docs/en/claude-projects.md): the environment a project's threads use.
- [Install plugins](https://code.claude.com/docs/en/plugins/install.md): `claude plugin install` from a script. That page names claude.ai/customize/plugins as the way to add a plugin for cloud sessions; the install from the setup script is what was checked here.
