# Hooks

`claude/unix/settings.example.json` calls nine hooks. Three check a tool call before it runs, and six run when a session starts. A hook runs only once its entry is in your own `settings.json`. The files are in `claude/common/hooks/` (Python, shared with Windows) and `claude/unix/hooks/` (bash). The Windows settings and ports are in [claude/windows/README.md](../claude/windows/README.md).

| Event | Matcher | Hook | Timeout |
|---|---|---|---|
| PreToolUse | `Agent` | `agent-no-downgrade` | 15 s |
| PreToolUse | `Bash` | `bash-ban-shell-writes` | 15 s |
| PreToolUse | `Write\|Edit\|MultiEdit` | `write-fold-guard` | 15 s |
| SessionStart | none | `armarium-links` | 10 s |
| SessionStart | none | `memory-repo-symlink` | 10 s |
| SessionStart | none | `skill-model-invocable review-animations` | 10 s |
| SessionStart | none | `skill-patch` | 10 s |
| SessionStart | none | `cbm-session-reminder` | 10 s |
| SessionStart | none | `codemode_ponytail_band.py` | 5 s |

The example has no hook for any other event. A PreToolUse hook blocks a call with exit code 2. Any other failure lets the call through: bad input, a crash, a timeout, or a hook that cannot start.

## Before a tool call

- `agent-no-downgrade` blocks an `Agent` call whose `model` is below that agent's frontmatter model, except the drops listed in `agent-tuning.md`. An agent with no file in `~/.claude/agents` passes. It also blocks a `reviewer` or `oracle` call whose `effort` is below the calling session's when that session runs on opus or fable above medium, and the message names the `effort` to pass. The session's model and effort come from the transcript's last assistant entry that is not `<synthetic>`; a transcript or an effort value it cannot read lets the call through. `bin/check` fails when the hook's list of allowed drops differs from the "Drop when" column of `agent-tuning.md`.
- `bash-ban-shell-writes` gates the `reviewer` and `oracle` subagents only (the hook input's `agent_type`); every other caller, the main session included, passes at once. For those two it blocks file writes from Bash: a heredoc into a file, `echo`/`printf`/`cat > file`, `sed -i`, `perl -i`, `tee`, a python script fed on stdin, log redirects (`make check > log 2>&1`, `2> err`), `mkdir`, `rm`, `mv`, `cp`, `touch` and their kin, git subcommands that write, and `find` with an action. It lets through a heredoc into a command, fd copies such as `2>&1`, and `/dev/null`. It reads the command the way the shell does: quotes, `$( )`, a subshell, a wrapper such as `sudo` or `xargs`, and the text handed to `bash -c` or piped into `sh`. On Windows, where its matcher is `Bash|PowerShell`, it also blocks the PowerShell forms: a redirect into a file, `Set-Content`, `Add-Content`, `Out-File`, `Tee-Object`, `New-Item -Value`, `[IO.File]::Write*`, and a python script piped in; `> $null` and `2>&1` pass. It is a pattern check on the command text, so a variable, a glob, a script file or another language gets past it.
- `write-fold-guard` refuses a `Write`, `Edit` or `MultiEdit` whose text is under 4000 characters and is a fold pointer: context-mode's `ctx_search` or stored-output notice, or rtk's hidden-lines summary. In Code Mode `file().text()` can return such a pointer instead of the file, and writing an edited copy back wipes the file.

## At session start

- `armarium-links` acts when `~/.claude/CLAUDE.md` is a symlink into a clone of this repo. It links every file the repo tracks under `claude/common/` and `claude/unix/` that `~/.claude` lacks. It reports files there that are copies, without replacing them, and links into the repo whose file is gone, which settings may still call. A copy install is left alone, so the Windows settings do not call it (`install.ps1` copies).
- `memory-repo-symlink` acts inside a git repo; outside one it does nothing. It moves `~/.claude/projects/<slug>/memory` into `<repo>/.claude/memory` and symlinks it back, so read it before you enable it. In a linked worktree it uses the main checkout. A file whose name the repo already has stays where it is, and the link waits until you have merged it by hand. Add `**/.claude/memory/` to your global gitignore first, or the notes get committed with the repo. `CLAUDE.md` (Context) keeps each note to one decision with its reason.
- `skill-model-invocable <skill>…` removes `disable-model-invocation: true` from the frontmatter of each skill it names; the example names `review-animations`. An update such as `npx skills update` puts the line back, and the next session start removes it again.
- `skill-patch` re-applies the local patches in `skill_patches.json` to installed skills. Each entry names a skill, one exact line of its `SKILL.md` (`after`) and the text to insert right below it (`add`). It does nothing for a skill that is not installed or already has the text, and keeps the file's line endings. When an update changes or drops the `after` line, it writes nothing and says which skill no longer fits, so you can fix the entry.
- `cbm-session-reminder` adds `codebase-memory-mcp` graph context, cached per folder until an index changes; a notice such as "no CBM daemon" is shown but never cached. A binary that hangs is cut off after 7 seconds (`CBM_HOOK_TIMEOUT`; this needs `perl`). It does nothing if the binary is not at `~/.local/bin/codebase-memory-mcp`.
- `codemode_ponytail_band.py` acts when `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, which the example sets. Code Mode falls back to ordinary tools while a plugin's JS mod checks tool calls, and ponytail ships one (`hooks/claude-band.json`). Removing that entry from the cached `plugin.json` lets Code Mode start. A ponytail update puts it back, and this hook says so and names the file to edit. It is silent when `settings.json` turns ponytail off.

## Files the hooks read

- `fold_formats.py` holds the fold patterns of `write-fold-guard`. `session_audit.py` of the `claude-md-audit` skill counts context-mode folds with the same pattern.
- `path_only.py` gives `which(name)`: a program's full path from the absolute PATH entries only, because Windows starts a bare name from the project folder first. `armarium-links` and `claude/common/bin/snapshot.py` import it.
- `skill_patches.json` is the patch list of `skill-patch`. It has one entry, for the `migration` skill.

## Status line

`statusLine` in the example runs `claude/unix/statusline-command.sh`, which needs `jq`. It prints two rows: folder, git branch, model, effort and context use, then tokens, cache, time until the prompt cache goes cold, cost, and the 5-hour and 7-day limits.

## Self-tests

Each hook has a self-test beside it, named after the hook with underscores: `python3 -I ~/.claude/hooks/test_agent_no_downgrade.py`. The status line's is `hooks/test_statusline_command.py`. `bin/check` runs them all.

## In the repo, not called by the settings example

Three files in `claude/unix/hooks/` ship, and the example calls none of them. The first two left the example in December 2026, when `CLAUDE.md` was cut to its short form; [rule-origins.md](rule-origins.md) keeps that record.

- `bash-ban-raw-tools` blocks a Bash command that starts with `cat`, `head`, `tail`, `find`, `grep`, `rg` or `wc`, and a `| head` or `| tail` after a reader. With `rtk` installed it lets the readers through. You can unlock it for 10 minutes with `touch /tmp/bash-raw-unlock-$PPID`; the block messages do not say so, because the unlock is for you and not for the model. It stays because a `settings.json` written from an older example may still call it, and it works as before under PreToolUse, matcher `Bash`.
- `run-cli-hook` finds a CLI such as `rtk` when the hook environment lacks its PATH entry, runs it, and exits 0 if it is not installed. A Code Mode REPL call (`tool_use_id` starting `repl_`) skips the CLI. It stays because `bash-ban-raw-tools` calls it to look for `rtk`, and because `run-cli-hook rtk hook claude` under PreToolUse, matcher `Bash`, is how `rtk` rewrites Bash calls.
- `codemode-ponytail-band` is a shell shim that starts `codemode_ponytail_band.py`. It stays for a `settings.json` that still calls the old name.
