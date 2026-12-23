# Skills and scripts

The repo ships four skills and two sets of scripts. The skills and `claude/common/bin/` install into `~/.claude` with the rest of `claude/common/`. `bin/` at the repo root stays in the clone and serves the repo itself.

## Skills

All four are in `claude/common/skills/`. Three have `disable-model-invocation: true`, so only you start one, with its slash command. The fourth, `config-finding`, is one the model calls itself.

### claude-md-audit

`/claude-md-audit <session-id>` reads a session's transcript and judges how the config steered it: `CLAUDE.md` and the rules, skills, agents, hooks, plugins and settings it pulls in. Run it from a new session, not from the one you audit. It answers four questions, each with its own checks:

- Done: did the session meet the Done, Review and Ask first paragraphs of `CLAUDE.md`, and does its final reply tell the truth? The checks are whether each test went red before its code, whether the gate ran green after the last edit, whether a big or risky diff got its `reviewer` pass and any commit range was reviewed twice, whether the session asked before each destructive command, and whether the evidence covers every claim of done.
- Cost and context: what did each request carry, and who spent the money? The checks name the three most expensive agents, price each model escalation in USD against what it found, and count folds, denials and Poll-only requests in Code Mode.
- Plugins and hooks: did each rewrite, fold or block help the agent that received it?
- Config health: which instructions conflict, went unused, or are already an open issue?

Each failed check is filed by layer: CLAUDE.md, rule, skill, agent, hook, plugin or repo. The layer decides where the fix goes, and you pick which fixes to apply. A fix has to pass [SCOPE.md](../SCOPE.md) first: under a stop rule only a safety fix is proposed, and the rest are comments on the stop rule's tracker issue.

`scripts/session_audit.py <session-id>` prints the facts the checks read: per agent the cost in USD, context size and folds received, and for the main thread the skill and agent calls, instruction files loaded, hook blocks, destructive commands with their turn, and tool errors. `--turns` adds a row per prompt, `--skills` a row per skill and `--errors` each failed call with its command. Its prices are per million tokens, dated 2026-11, with the 5.6 models dated 2026-12-22; update `PRICES` when they change. `scripts/wait_quiet.py` waits until a running session and all its subagents go quiet.

The skill is written for the owner's machine. Before you run it, change these in its `SKILL.md`:

- the report path, `/Users/Shared/claude-evals/session-<id8>/report.md` (steps 6 and 7);
- `~/projects/armarium`, where it reads `git log` and adds rows to `docs/rule-origins.md` (steps 3, 6 and 7);
- the issue repo, `vixduong/armarium-audits`, which is private (step 6 and the Open issues check).

It also calls the skills `writing-for-agents`, `retro` and `humanizer`; [requirements.md](requirements.md) says where each comes from. Each fix an audit led to has a row in [rule-origins.md](rule-origins.md), and the rows of its first run are under "Changed after watching one real session".

### config-finding

The model calls this skill when the config itself fails in a session: a pointer to a file that does not exist, a hook or skill that fails, an instruction that steered the work wrong. It finishes your task first, reads the facts with `session_audit.py "$CLAUDE_CODE_SESSION_ID" --errors`, reads the open issues and the stop rule's tracker for one that covers the fault, and then asks you whether to file it. It files nothing without your yes, and it proposes no fix beyond one sentence: [SCOPE.md](../SCOPE.md) decides what may enter. Like `claude-md-audit` it names the owner's paths and the private issue repo, so change those before you use it.

### eval-kit

`/eval-kit [kit] [smoke|batch|measure]` runs one A/B kit from `~/projects/armarium-audits/evals/<kit>/` and judges it by the kit's `PLAN.md`: gate, smoke run, batch, measure, verdict. The default kit is `context-mode-v1`. The kits live in the private repo `vixduong/armarium-audits`, so the skill is of use only with access to it.

### video-ref

`/video-ref <link|file>` turns a video link, a local video or a web page (`--page`) into reference material in `video-refs/<title>/`: frames per scene, a contact sheet, subtitles as text, and style notes that cite the frames. It needs `ffmpeg`, `ffprobe` and, for a link, `yt-dlp` (`gallery-dl` with `--images`). `--page` uses headless Chrome on macOS and Linux. `rules/scene.md` suggests it when you give a reference.

## Scripts that install

`claude/common/bin/` lands in `~/.claude/bin/`.

- `snapshot.py [path...]` prints the SHA of a commit that holds the work tree, or only the named paths, on top of `HEAD`. A subagent can then run `git diff HEAD <sha>` on uncommitted work, and later edits leave that range fixed. Untracked files are included, ignored ones are not, and the real index is never touched.
- `update-plugins.py [--no-update] [--plugins-dir DIR]` updates the Claude plugins, then gives context-mode's tool-event hooks a timeout of at least 30 s in place of the 5 s it ships. Each update replaces the plugin directory, so the script patches the hooks file again every time. Last, it deletes old cached plugin versions that no install uses.
- `update-skills.py` installs or updates the 30 skills in its `SKILLS` list, from five sources, with `npx skills@latest`, and then checks the lock file got each of them. It exits 1 if an add failed or a skill is missing.

## Scripts for the repo

- `bin/check` is the repo gate: it runs every self-test and the config checks listed at the top of the file. `.githooks/pre-commit` runs it, and `.github/workflows/check.yml` runs `bin/check --repo-only` on Linux, macOS and Windows. One of the self-tests, `bin/test_deny_rules.py`, checks that the `permissions.deny` rules of both settings examples stop the git commands that throw away work.
- `bin/hook-diff` prints the commands of `bin/hook-corpus.jsonl` that a hook in the work tree judges differently from `HEAD`. Run it after you edit a gate and before a review. The default hook is `bash-ban-shell-writes`; `-` reads the rows from stdin.
- `bin/hook-bench SETTINGS...` times one event's hooks as Claude Code runs them, all started together, and prints the median, min and max per settings file. It runs the commands the file names, so give it only settings you would let Claude Code run.
- `bin/skill-reach` finds a skill that a settings file hides with `skillOverrides` (`off` or `user-invocable-only`) while a `.md` file still tells the model to call it. It only reads, prints one line per call site, and exits 1 when it finds one.
- `bin/wsl-check` runs the unix gate from Windows: it copies the work tree into a clone inside a WSL distro and runs `bin/check --repo-only` there. The distro needs `jq`.
- `bin/verify_windows_install.py [settings.json]` checks a Windows machine after `install.ps1 -Apply` and the settings merge. Run it by hand; `bin/check` skips it because it reads `~/.claude`.

## `/doctor prompt-audit`

`/doctor prompt-audit` is a Claude Code command that reads the instructions a session loads (CLAUDE.md files, rules, agents, skills) and proposes edits without applying them. To run it from a script on Windows, use `MSYS_NO_PATHCONV=1 claude -p "/doctor prompt-audit"` at the repo root. Without the variable, Git Bash rewrites the leading `/` into a path and the command arrives as plain text. `-p` prints only the last reply, so read the report from the session's transcript in `~/.claude/projects/<slug>/`, where it is the longest assistant message. On 2026-12-09 (Claude Code 2.1.340) a `-p` session on Windows had PowerShell and no Bash tool, so the audit flagged every agent that lists `Bash`.

## In the repo, not used by its own files

Two scripts in `claude/common/bin/` act on files this repo does not ship.

- `sync-runner-tools.mjs` rewrites the `tools:` line of an agent file from the tool lists of its MCP servers, because a subagent needs every `mcp__` tool named. Its one target is `e2e-flutter-runner.md`, which is not in `agents/`, and none of the five agents here lists an `mcp__` tool. It stays for a reader whose own agents do: edit `TARGETS` in the file.
- `sync-copilot.mjs` links `~/.claude/commands/*.md` into the VS Code prompts folders on macOS as `*.prompt.md`, so they show as slash commands in VS Code chat. The repo ships no `commands/`, so it has work only on a machine with its own commands.
