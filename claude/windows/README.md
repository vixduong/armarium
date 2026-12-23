# Windows

`claude/windows/` overlays `claude/common/` for Windows 11 (Git for Windows, Windows PowerShell 5.1 or later). Shared files (CLAUDE.md, agents, rules, the Python hooks and their self-tests) come from `claude/common/`, so there is one copy to maintain. `settings.example.json` has the same keys as `claude/unix/settings.example.json`; the hook commands, their timeouts and one matcher differ: `bash-ban-shell-writes` gates both Bash and PowerShell. `bash_gate.py` (three Bash hooks in one process) ships but is not wired since L0.

| Here | Port of (in `claude/unix/`) |
|---|---|
| `statusline.py` | `statusline-command.sh` |
| `hooks/bash-ban-raw-tools.py` | `hooks/bash-ban-raw-tools`; the matcher is `Bash\|PowerShell`, so it also bans `Get-Content`, `Select-String`, `findstr`. Not wired since L0 |
| `hooks/run_cli_hook.py` | `hooks/run-cli-hook`, for the per-call `rtk hook claude`. Not wired since L0, but `statusline.py` and `cbm_session_reminder.py` import its `resolve` |
| `hooks/bash_gate.py` | the three Bash hooks the unix settings had before L0, in one process: runs `bash-ban-raw-tools.py` and `bash-ban-shell-writes` in-process on the same input, then `run_cli_hook.py rtk hook claude` if neither blocks. Each `python.exe` start counts against the hook timeout on a slow machine; on Linux the three start in parallel and are faster apart. Not wired since L0: the unix settings now wire one Bash hook, `bash-ban-shell-writes` |
| `hooks/cbm_session_reminder.py` | `hooks/cbm-session-reminder`; a stale cache is replayed at once and refreshed in the background |
| `hooks/memory_repo_symlink.py` | `hooks/memory-repo-symlink` (a junction, so no admin rights are needed) |

`agent-no-downgrade`, `bash-ban-shell-writes`, `write-fold-guard`, `skill-model-invocable`, `skill-patch` and `codemode_ponytail_band.py` are Python and run as they are, called with `python.exe`. `armarium-links` is copied but not called: it acts only when `~/.claude/CLAUDE.md` is a symlink, and `install.ps1` copies files. The ones that start `git` find it with `path_only.py`, which reads only the absolute PATH entries, because Windows would otherwise run a `git.exe` from the project folder.

## Install

```powershell
pwsh claude\windows\install.ps1          # dry run: lists new / replace per file
pwsh claude\windows\install.ps1 -Apply   # writes; each replaced file is copied to ~\.claude\backups\armarium-<time>\
```

The installer adds one line to `CLAUDE.md`, the Two shells bullet under `## Tools` (Git Bash and PowerShell), and stops if that heading is missing. It copies the repo's own `skills/` (other skills on the machine stay), never touches `settings.json` or `settings.local.json`, and it never deletes: no setting calls the PowerShell hooks an older install left in `~\.claude\hooks` (`bash-ban-raw-tools.ps1`, `cbm-session-reminder.ps1`, `codemode-ponytail-band.ps1`, `memory-repo-symlink.ps1`, `run-cli-hook.ps1`), nor the five files L0 removed (`flow-skill-check`, `reviewer-gate`, `route.py`, `test_flow_skill_check.py` and `test_reviewer_gate.py`), so delete them by hand.

Then merge `settings.example.json` into `~\.claude\settings.json` by hand, replace `C:/Users/YOU` with your profile path, and replace the `python.exe` path in every hook's `command` with what `uv python find --system 3.13` prints, in forward slashes (no uv: `(Get-Command python).Source`). That uv path is the minor-version junction, so `uv python upgrade` keeps it valid; avoid `~\.local\bin\python.exe`, a uv trampoline that starts one more process and becomes the hooks' parent PID. Each hook is exec form: `command` is the interpreter and `args` the script, so Claude Code starts `python.exe` directly instead of through Git Bash. A full path, since the user's project is the cwd.

## Upgrading from an install made before L0

`install.ps1` never touches `settings.json`, so edit `~\.claude\settings.json` by hand against `settings.example.json` here:

1. `hooks.Stop`: delete the block. `flow-skill-check` and `reviewer-gate` are gone from the repo, but their old copies would keep running at the end of every turn.
2. `hooks.PreToolUse`, matcher `Bash|PowerShell`: replace the entry whose `args` are `bash_gate.py rtk hook claude` with the `bash-ban-shell-writes` entry of the example.
3. `env.PONYTAIL_DEFAULT_MODE`: `"ultra"`.
4. `enabledPlugins`: `"context-mode@context-mode": false`, in the same edit as step 2.
5. `availableModels`, `modelSettings` and `advisorModel`: as in the example.
6. `permissions.deny`: copy the array from the example.
7. Delete from `~\.claude\hooks` the stale copies of the five files the repo no longer has: `flow-skill-check`, `reviewer-gate`, `route.py`, `test_flow_skill_check.py` and `test_reviewer_gate.py`.

## Requirements

Python 3 (the hooks call it by full path; the status line and the self-tests call `python` on PATH), Claude Code 2.1.139 or later (added hook `args`; an older one cannot run these hooks), Git for Windows with `git` on the Windows PATH (the Bash tool; exec-form hooks get Claude Code's PATH, not Git Bash's), and optionally `codebase-memory-mcp` and `rtk` (`winget install rtk-ai.rtk`; only `run_cli_hook.py` calls it, and that is not wired since L0). `run_cli_hook.py` also looks in `~\.local\bin`, `~\.cargo\bin`, `%APPDATA%\npm`, scoop shims and the WinGet links folder. Self-tests: `python -I ~\.claude\hooks\test_agent_no_downgrade.py`, `test_bash_ban_shell_writes.py`, `test_codemode_ponytail_band.py`, `test_skill_model_invocable.py`, `test_skill_patch.py`, `test_armarium_links.py`, `test_bash_ban_raw_tools.py`, `test_cbm_session_reminder.py`, `test_memory_repo_symlink.py`, `test_run_cli_hook.py`, `test_bash_gate.py` and `test_statusline.py`. `armarium-links` stays silent after `install.ps1`, which copies rather than links. `test_armarium_links.py` creates symlinks, which Windows allows only with Developer Mode on or from an elevated shell.

## Known gaps

- `bash-ban-shell-writes` gates `reviewer` and `oracle` only: every other caller, the main session included, passes at once, so its shell writes, PowerShell's included, go unchecked.
- Every hook is Python: a PowerShell start cost 0.3 to 0.9 s (measured) where the macOS hooks start bash, and the session-start hooks ran in parallel with the slowest setting the wait. In shell form each hook also started Git Bash first; exec form drops that process.
- Timeouts are higher than on macOS (PreToolUse 30 s, SessionStart 30 s): Claude Code starts a hook's timer before the spawn and can run it late while its event loop is busy, so on a loaded machine a hook that exited in time was reported timed out ([anthropics/claude-code#109138](https://github.com/anthropics/claude-code/issues/109138)). A PreToolUse gate that times out lets the call through. `cbm_session_reminder.py`: `hook-augment` takes about 2 s, so a stale cache is replayed at once and refreshed in the background, and the graph context can lag one index behind.
