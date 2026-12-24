# Requirements

The files in this repo call other projects, and none of them is copied here. This page lists what the settings examples and the installed files need. Windows has its own list in [claude/windows/README.md](../claude/windows/README.md), and pi in [pi.md](pi.md).

## Programs

| What | Used by | Where to get it |
|---|---|---|
| `python3` | the seven hooks in `claude/common/hooks/` (`agent-no-downgrade`, `bash-ban-shell-writes`, `write-fold-guard`, `armarium-links`, `skill-model-invocable`, `skill-patch`, `codemode_ponytail_band.py`), `bin/check` and the other `bin/` scripts, the `.py` scripts in `claude/common/bin/` and in the skills, every self-test, armarium-pi's shell-write check | preinstalled on macOS; your package manager elsewhere |
| `jq` | `cbm-session-reminder`, `statusline-command.sh`, `claude/cloud/setup.sh` | `brew install jq` |
| `codebase-memory-mcp` | `cbm-session-reminder`, the optional code graph in `CLAUDE.md` | [DeusData/codebase-memory-mcp](https://github.com/DeusData/codebase-memory-mcp), install script in its README |
| `node` | `update-skills.py` (through `npx`), `pi/test_armarium_pi.py` (node 22.18 or later; without node it skips) | [nodejs.org](https://nodejs.org/) |
| `gh` | the `claude-md-audit` and `config-finding` skills, for the issues | [cli.github.com](https://cli.github.com/), then `gh auth login` |
| `ffmpeg`, `ffprobe`, `yt-dlp` | the `video-ref` skill; `gallery-dl` in place of `yt-dlp` for an image post | `brew install ffmpeg yt-dlp`; the script names the missing one |

`codebase-memory-mcp` re-indexes git repos when they change. A folder with no git stays at its first index unless you run `index_repository` again or set `config set watch_non_git true`. Each linked git worktree becomes its own permanent index; `config set ignore_worktrees true` skips them.

## Plugins

`settings.example.json` lists five marketplaces and sets each plugin on or off.

| Plugin | In the example | Used by | Where to get it |
|---|---|---|---|
| `ponytail` | on, level `ultra` | `codemode_ponytail_band.py` watches its band mod | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) |
| `humanizer` | on | the report step of `claude-md-audit` | [blader/humanizer](https://github.com/blader/humanizer) |
| `context-mode` | off | `write-fold-guard` refuses its fold pointers, `update-plugins.py` raises its hook timeouts, `pi/AGENTS.md` describes it for pi | [mksglu/context-mode](https://github.com/mksglu/context-mode) |
| `hyperframes` | off | `rules/video.md` | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) |
| `lemo-opuscar` | off | `rules/video.md` | [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) |

Change the ponytail level with the env key `PONYTAIL_DEFAULT_MODE` (`lite`, `full` or `ultra`), and turn context-mode on for one machine with `"context-mode@context-mode": true` in its `settings.json`. If a plugin you turn on is missing after you merge it, add it with `/plugin marketplace add <owner/repo>` and then `/plugin install`. The measurements behind these defaults are in the Plugins row of [rule-origins.md](rule-origins.md).

The two video plugins are off in user settings. Their skill descriptions take about 1.4k tokens in every session (`claude plugin details <id>`), and only video work needs them. Turn them on in a video project with `claude plugin enable hyperframes@hyperframes --scope project` (or `lemo-opuscar@lemolab`). The command writes the project's `.claude/settings.json`, which overrides the user setting; `/reload-plugins` loads the skills into a session that is already open. `remotion-best-practices` is a plain skill, not a plugin, so user settings hide it with `skillOverrides`; a Remotion project turns it back on with `"skillOverrides": {"remotion-best-practices": "on"}` in its `.claude/settings.json`.

## Skills

`CLAUDE.md` names no skill. The rules, the coding standards, one hook and the `claude-md-audit` skill name these:

| Skill | Named by | Source |
|---|---|---|
| `tdd` | `rules/video.md` | [mattpocock/skills](https://github.com/mattpocock/skills) |
| `lean-build` | `rules/video.md` | [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) |
| `remotion-best-practices` | `rules/video.md` | [remotion-dev/skills](https://github.com/remotion-dev/skills) |
| `review-animations` | `rules/frontend.md`, `rules/scene.md`, `rules/video.md` | [emilkowalski/skills](https://github.com/emilkowalski/skills). It ships with `disable-model-invocation: true`, and the `skill-model-invocable` hook removes that line so the rules can call it. |
| `dataviz` | `rules/frontend.md`, as an option | built into the Claude desktop app |
| `code-review` | `CODING_STANDARDS.md` | [mattpocock/skills](https://github.com/mattpocock/skills) |
| `security-review` | `CODING_STANDARDS.md` | built into Claude Code |
| `writing-for-agents`, `retro` | `claude-md-audit`: step 1 loads the first, and step 5 reads the category list in step 3 of `retro` | [mattpocock/skills](https://github.com/mattpocock/skills) |
| `migration` | `hooks/skill_patches.json`, which adds one line to it | [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) |

`claude/common/bin/update-skills.py` installs or updates these and the rest of its `SKILLS` list, 30 skills from five sources, with `npx skills@latest`. The example's `skillOverrides` turns off or limits skills on the owner's machine, some from that list; `bin/skill-reach` reports a hidden skill that a file still calls.

The repo's own four skills (`claude-md-audit`, `config-finding`, `eval-kit`, `video-ref`) install with `claude/common/`; [tools.md](tools.md) describes them.

## Named in the repo, not needed by what the examples wire

- `rtk` (`brew install rtk`, [rtk-ai.app](https://www.rtk-ai.app/)): only `run-cli-hook` starts it, and no settings example calls that hook. Install it if you wire the hook yourself; [hooks.md](hooks.md) says how.
- `claude/common/RTK.md` tells a session how to read output that rtk condensed. No file loads it. It stays with `run-cli-hook`, for an install that wires rtk.
- `claude/common/playbooks/` holds seven process notes and a README, and `CLAUDE.md` loads none of them. They stay as a record and for anyone who reads one by hand, and `bin/check` still caps each at 2000 bytes. The skills only they name, such as `artifact-design`, are not needed.
