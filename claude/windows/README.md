# Windows

`claude/windows/` overlays `claude/common/` for Windows 11 (Git for Windows, Windows PowerShell 5.1 or later). Shared files (`CLAUDE.md`, agents, rules, skills, the Python hooks and their self-tests) come from `claude/common/`, so there is one copy to maintain. This folder adds the installer, a settings example, a status line and Python ports of the bash hooks in `claude/unix/`.

## What the settings example wires

`settings.example.json` has the same keys as `claude/unix/settings.example.json`, and three of them differ: `hooks`, `statusLine` and `permissions.deny`, which repeats each git rule as a `PowerShell(...)` rule. It calls eight hooks, each with a 30 s timeout:

| Event | Matcher | Hook | File |
|---|---|---|---|
| PreToolUse | `Agent` | `agent-no-downgrade` | shared |
| PreToolUse | `Bash\|PowerShell` | `bash-ban-shell-writes` | shared; here it gates both shells |
| PreToolUse | `Write\|Edit\|MultiEdit` | `write-fold-guard` | shared |
| SessionStart | none | `memory_repo_symlink.py` | port of `hooks/memory-repo-symlink`; it makes a junction, so no admin rights are needed |
| SessionStart | none | `skill-model-invocable review-animations` | shared |
| SessionStart | none | `skill-patch` | shared |
| SessionStart | none | `cbm_session_reminder.py` | port of `hooks/cbm-session-reminder`; a stale cache is replayed at once and refreshed in the background |
| SessionStart | none | `codemode_ponytail_band.py` | shared |

`statusLine` runs `statusline.py`, the port of `statusline-command.sh`. [docs/hooks.md](../../docs/hooks.md) says what each hook does.

Each hook is exec form: `command` is the full path of `python.exe` and `args` the script, so Claude Code starts Python directly instead of through Git Bash. `bin/check` fails a Windows hook in any other form. A file that starts `git` or another program finds it on PATH and never in the project folder, which Windows would search first: the ports use `resolve` in `hooks/run_cli_hook.py`, and the shared files `armarium-links` and `bin/snapshot.py` use `path_only.py`.

## Install

```powershell
pwsh claude\windows\install.ps1          # dry run: lists new / replace per file
pwsh claude\windows\install.ps1 -Apply   # writes; each replaced file is copied to ~\.claude\backups\armarium-<time>\
```

The installer copies `claude/common/` and then `claude/windows/` into `~\.claude`, so re-run it after a pull. It adds one line to `CLAUDE.md`, the Two shells bullet under `## Tools` (Git Bash and PowerShell), and stops if that heading is missing. It copies the repo's own `skills/` (other skills on the machine stay) and never touches `settings.json` or `settings.local.json`. It stops at a file that is a symlink or a junction. It never deletes, so a file an older install left in `~\.claude\hooks` stays until you delete it by hand: the PowerShell hooks `bash-ban-raw-tools.ps1`, `cbm-session-reminder.ps1`, `codemode-ponytail-band.ps1`, `memory-repo-symlink.ps1` and `run-cli-hook.ps1`, which no setting calls, and the five files in step 7 below.

Then merge `settings.example.json` into `~\.claude\settings.json` by hand, replace `C:/Users/YOU` with your profile path, and replace the `python.exe` path in every hook's `command` with what `uv python find --system 3.13` prints, in forward slashes (no uv: `(Get-Command python).Source`). That uv path is the minor-version junction, so `uv python upgrade` keeps it valid; avoid `~\.local\bin\python.exe`, a uv trampoline that starts one more process and becomes the hooks' parent PID. Use full paths, since the user's project is the cwd.

To check the result, run `python -I bin\verify_windows_install.py` from the clone. It reads `~\.claude\settings.json` and the installed files and prints one line per check.

## Upgrading from an install made before L0

`install.ps1` never touches `settings.json`, so after L0, the December 2026 cut to a short `CLAUDE.md`, edit `~\.claude\settings.json` by hand against `settings.example.json` here:

1. `hooks.Stop`: delete the block. `flow-skill-check` and `reviewer-gate` are gone from the repo, but their old copies would keep running at the end of every turn.
2. `hooks.PreToolUse`, matcher `Bash|PowerShell`: replace the entry whose `args` are `bash_gate.py rtk hook claude` with the `bash-ban-shell-writes` entry of the example.
3. `env.PONYTAIL_DEFAULT_MODE`: `"ultra"`.
4. `enabledPlugins`: `"context-mode@context-mode": false`, in the same edit as step 2.
5. `availableModels` and `modelSettings`: as in the example. Delete `advisorModel`: the example no longer has it.
6. `permissions.deny`: copy the array from the example.
7. Delete from `~\.claude\hooks` the stale copies of the five files the repo no longer has: `flow-skill-check`, `reviewer-gate`, `route.py`, `test_flow_skill_check.py` and `test_reviewer_gate.py`.

## Requirements

- Python 3. The hooks call it by full path; the status line and the self-tests call `python` on PATH.
- Claude Code 2.1.139 or later, which added hook `args`; an older one cannot run these hooks.
- Git for Windows with `git` on the Windows PATH. It gives the Bash tool, and exec-form hooks get Claude Code's PATH, not Git Bash's.
- Optional: `codebase-memory-mcp`, for `cbm_session_reminder.py`. `resolve` also looks for a program in `~\.local\bin`, `~\.cargo\bin`, `%APPDATA%\npm`, scoop shims and the WinGet links folder.

Self-tests: `python -I ~\.claude\hooks\test_agent_no_downgrade.py`, and beside it `test_bash_ban_shell_writes.py`, `test_write_fold_guard.py`, `test_codemode_ponytail_band.py`, `test_skill_model_invocable.py`, `test_skill_patch.py`, `test_armarium_links.py`, `test_bash_ban_raw_tools.py`, `test_cbm_session_reminder.py`, `test_memory_repo_symlink.py`, `test_run_cli_hook.py`, `test_bash_gate.py` and `test_statusline.py`. `test_armarium_links.py` creates symlinks, which Windows allows only with Developer Mode on or from an elevated shell. To run the unix self-tests from Windows, `python -I bin\wsl-check` runs `bin/check --repo-only` in a WSL clone.

## Known gaps

- `bash-ban-shell-writes` gates `reviewer` and `oracle` only: every other caller, the main session included, passes at once, so its shell writes, PowerShell's included, go unchecked.
- Every hook is Python, not PowerShell: a PowerShell start costs 0.3 to 0.9 s (measured), and the session-start hooks run in parallel, so the slowest one sets the wait. The macOS hooks start bash. In shell form each hook would also start Git Bash first; exec form drops that process.
- Timeouts are higher than on macOS (30 s against 15 s for PreToolUse and 10 s for SessionStart). Claude Code starts a hook's timer before the spawn and can run it late while its event loop is busy, so on a loaded machine a hook that exited in time was reported timed out ([anthropics/claude-code#109138](https://github.com/anthropics/claude-code/issues/109138)). A PreToolUse gate that times out lets the call through.
- `cbm_session_reminder.py`: `hook-augment` takes about 2 s, so a stale cache is replayed at once and refreshed in the background, and the graph context can lag one index behind.

## Copied by the installer, not called by the settings example

Four files land in `~\.claude\hooks` and no entry of the example calls them. The record of the December 2026 cut that took three of them out of the example is in [docs/rule-origins.md](../../docs/rule-origins.md).

- `hooks/bash-ban-raw-tools.py` is the port of `hooks/bash-ban-raw-tools`: under the matcher `Bash|PowerShell` it blocks raw `cat`, `grep`, `find` and their kin, and also `Get-Content`, `Select-String` and `findstr`. It stays because `bash_gate.py` runs it.
- `hooks/bash_gate.py` runs `bash-ban-raw-tools.py` and `bash-ban-shell-writes` in one `python.exe` on the same input, then `run_cli_hook.py rtk hook claude` if neither blocks. It stays for a `settings.json` that still calls it, until step 2 above is done.
- `hooks/run_cli_hook.py` is the port of `hooks/run-cli-hook`: as a hook it finds a CLI such as `rtk` (`winget install rtk-ai.rtk`) and runs it on each call. No setting calls it that way. It stays because `statusline.py`, `cbm_session_reminder.py` and `memory_repo_symlink.py` import its `resolve`.
- `hooks/armarium-links` acts only when `~/.claude/CLAUDE.md` is a symlink, and `install.ps1` copies files, so on Windows it stays silent. It is copied because the installer takes all of `claude/common/`.
