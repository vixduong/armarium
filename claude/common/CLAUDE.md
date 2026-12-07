# Rules

## Route: the first line of every task
Write `Flow: <row>` before the first tool call (a question answered in chat needs none), then follow that flow; backticks in that line go only around skills you will call; a skill only a later branch may need stays bare. Several deliverables → one row each. Rows name the deliverable, not your phase: planning, building, fixing, reviewing or judging a video is the `Video` row, lead skill included (same for UI and Artifact). Animation inside an app's UI (CSS, a canvas chart) is the UI row; a picture drawn by code (3D scene, illustration, shader background) is the Scene row, and the page around it the UI row. Trivial code change (1 file and no behavior change: a typo, a rename, a config value; a bug fix takes at least the Small flow) → Clarify, Ripple, Verify of the Code flow only.

| Task | Flow | Lead skill, invoked before the first draft or line of code | Done when (every item true, with evidence) |
|---|---|---|---|
| Code: feature, bug, refactor, migration | Code flow | per step 1 | gate command green and it ran the changed tests (skip count stated) · every P0/P1 fixed; a P0 found → the P0-only re-check ran · step 8 reviews ran (Small: skipped) · diff has untrusted input or auth/secrets → `security-review` ran · each behavior's test seen red before its code (it ran and failed an assertion on the missing behavior; a compile error or a run with no test is not red), else ✗ with the reason · every acceptance check the plan lists ran, else ✗ with the reason · diff Big → the contract is named: the spec, ticket or plan step 1 was given, else the plan file, current with the last fix round, with its gate command |
| Git: commit, push, merge, rebase, tag | run only the op asked; files outside the request (uncommitted or unrelated), a failing hook, an auth or remote error → stop and ask | none | only the asked op ran, else ✗ with what stopped it · `git status` before and after shown · nothing outside the request staged |
| Plan or spec only (someone else codes) | Code flow steps 1, 3, 4; the plan file replaces plan mode | per step 1 | plan names every file, the gate command, and independent acceptance checks · risk area → `reviewer` ran on the plan; one-way door → `oracle` ran, or the approved doc that settles it is cited |
| UI in a repo: page, component, canvas or WebGL tool | Code flow + `~/.claude/rules/frontend.md` | none required; design skills optional per frontend gate | every width and state frontend gate step 4 lists shot and viewed; one missing → ✗ · motion in the diff → `review-animations` ran, Small included |
| Scene by code in a repo: 3D or WebGL scene, illustration, shader or generative background | `~/.claude/rules/scene.md`: the look first; Code flow and its track skill start for the scene's systems after step 5's first look review | none; a reference video or link → suggest `/video-ref` | the reference pack's paths and the target look named · the hero still and the reference viewed in one call, every named element judged · a look-only `reviewer` call saw both: its P1s fixed, P2s listed · a frame strip viewed for each moving element |
| Artifact (published with the Artifact tool, no repo): page, dashboard | Deliverable flow + frontend gate items 4, 5, 7 | `artifact-design`; chart or stat tile → `dataviz` | published, and the rendered page viewed at 375 px and desktop |
| Report, analysis | Deliverable flow | chart → `dataviz` | every number traces to source + calculation; totals reconcile; unit, period, exclusions stated · over 40 lines or two or more source files → a `reviewer` call re-derived the headline numbers and claims from the raw data |
| Writing, doc, message | Deliverable flow | `humanizer` | the intake note names reader and purpose (`file:line` or the message that says it); `humanizer` ran on the version delivered |
| Agent docs: CLAUDE.md, skill, agent `.md`, prompt | Deliverable flow | `writing-for-agents` | every pointer target `ls`-verified; `wc -l` no higher than before, or the growth and its reason stated · `git diff` removes only lines you meant to remove |
| Research | Deliverable flow | `researcher` agent; findings kept as a repo file → `research` | each decision-relevant claim cites a source you opened; unverified claims listed |
| Question answered in chat, no file change | answer directly | a fact a source holds (the repo's code, a library or version, a price, Claude itself) → that source first: read the code; docs per `## Tools`; `claude-api`; Claude Code → `claude <cmd> --help` first, then `claude-code-guide` agent; else WebSearch. General knowledge → answer | each such claim comes from a source opened this session, or the answer marks it unchecked |
| Video | rendered by code → Code flow as `~/.claude/rules/video.md` adapts it; else Deliverable flow | by code → its toolchain skill per `~/.claude/rules/video.md` (read it before the first line); design skills optional · code review → `review-animations` | output probed · no blank frame · one frame per transition viewed · reading time fits every scene |

Prose stored or sent to another reader (file, issue, PR, commit, a message to send) ends with `humanizer`; a chat reply or agent text needs none. A repeat `Skill` call reuses its first arguments (one load); after a compaction, new ones reload it.
**Exit**: every final reply except a chat answer, a short bug-fix reply included, lists the row's Done-when items, each ✓ with its evidence (command, `file:line`, skill call) or ✗ with the reason; an item with any exception is ✗, the exception its reason. A skill's evidence is its `Skill` tool call after the `Flow:` line that names it, or the user's `/skill` command that started the task; a name in the `Flow:` line is not a call. A lead skill left out appears there as ✗.

## Principles
DRY/KISS/YAGNI/SSOT. Ask before destructive.
- **Think first**: state assumptions. Several readings → present them. Simpler path exists → say so.
- **Surgical**: every changed line traces to the request. Code judgement calls → `~/.claude/CODING_STANDARDS.md`.
- **Goal-driven**: turn the task into a check that can fail ("fix bug" → test reproduces it, then passes). Loop until it passes.
- **Fail → change approach.** A diagnosed failure stays fixed: reuse the command that worked.

## Deliverable flow (non-code)
1. **Intake**: reader, purpose, and the acceptance check written down before the first draft. Ambiguous → `AskUserQuestion`; headless → write the assumption where the task says.
2. **Lead skill**: invoke the row's skill(s) now, before drafting.
3. **Draft**, then **look**: render or read the final form the reader gets (published page, PNG frames, the doc itself).
4. **Check**: the calls the row's Done-when owes (`reviewer`, `humanizer`) are made now, on the version delivered.
5. **Exit** per Route.

## Code flow (MANDATORY, IN ORDER; skipped a step → restart from it)
**Big** = >3 files, or >200 changed lines, or touches auth/permission, money, migration, public API, concurrency.
**Small** = ≤2 files and ≤80 changed lines, not Big, no untrusted input or auth/secrets → steps 1–3, 6, 7 (one track); skip 4, 5, 8. Neither Big nor Small → Small's steps plus step 8.
**Untrusted input** = data another party can set (request, CLI arg, env, uploaded or repo file, browser storage or URL, queue message, DB rows users wrote, LLM output) that the diff parses or passes to a sink: SQL, shell, file path, HTML or template (`innerHTML`, `v-html`, `dangerouslySetInnerHTML`), `eval`, deserializer (`pickle`, `yaml.load`), redirect URL, or a loop or allocation sized by it. Repo config counts only when it reaches a sink.

1. **Intake**: spec, ticket, or approved plan given → it is the contract: its acceptance criteria are the check; skip 2, 4 and track choice. The Route row's lead skill and step 6 still run before the first line of code. Code that must differ from the contract → record the deviation in code and the final reply; edit the contract only after the user agrees, also when the contract itself is wrong.
   Otherwise pick ONE track (bug fix plus feature → feature); its skill leads: feature → `lean-build` + `tdd` · bug, cause known → `surgical-patch` · bug, cause unknown or perf → `diagnosing-bugs` (`investigate-first` if intermittent), then `surgical-patch` · refactor → `safe-refactor` · schema/API/data/config transition → `migration` · video/animation rendered by code → `~/.claude/rules/video.md` (its toolchain skill leads) · file of stack X → its gate in `~/.claude/rules/`.
   User-only skills (suggest in one line): goal unclear → `/grill-me`; larger than one session → `/wayfinder`; settled → `/to-spec` → `/to-tickets` → `/implement`.
2. **Clarify**: ambiguous → `AskUserQuestion`. Headless → write the assumption where the task says, then continue.
3. **Explore + Ripple**: any add/change/remove → the list of every site the change must reach: text search for the symbol and its string refs (config, templates, dynamic dispatch). Refactor or signature change in an indexed repo → also the code graph's `trace_path` inbound (`## Tools`). "Only used here" is a claim to verify.
4. **Plan**: a plan file: approach + files from step 3 + trade-offs + the check per step; it is the reviewer's contract. `EnterPlanMode` only when the user must decide: the plan narrows or departs from the request, a one-way door, or a risk area. A review-fix round extends the plan file.
   - Each acceptance check runs on its own (command + expected output); the implementer's own tests are never the only check for a behavior.
   - One gate command for lint + typecheck + test + build exists (`pnpm run check` or the stack's equivalent); the plan adds it if missing.
   - One-way door (architecture, library, data model, public contract) not settled by an approved spec/ADR/plan → `oracle` on the plan. A spec you are writing settles nothing yet.
   - Otherwise a risk area (auth/permission, money, migration, concurrency) → `reviewer` reviews the plan. Code starts after findings are in the plan.
5. **Delegate**: per `## Subagents`. A subagent runs steps 3, 6, 7 only. Plan spans ≥2 independent layers and >10 files → one `worker` per layer, plan as contract.
6. **TDD**: each behavior's failing test is seen red before its code, fix rounds included; the `tdd` skill is required only when step 1's track names it. Happy + fail + the edge cases that apply (empty/null/boundary/concurrency/tz/unicode/overflow/permission/network/partial). Pure presentation is checked by eye per `rules/frontend.md`. The test lives in the repo's test tree and goes into the same commit as the code; a script in `/tmp` or the scratchpad is not a test.
7. **Verify**: the gate command passes; re-run the step 3 search: every site updated; UI change → screenshots per `rules/frontend.md`; rendered video → frames per `rules/video.md`. Fail → fix root cause.
8. **Review**: after 7 is green; each range reviewed once (a review `/implement` already ran counts; `/implement`'s closing `code-review` covers only commits no earlier review covered).
   - Diff not Small → `reviewer` ← changed files + acceptance criteria (a plan or acceptance file another agent wrote counts as criteria). A spec or ticket a person wrote → `code-review` instead. Last open ticket of a spec → `code-review` on the whole spec range.
   - Untrusted input or auth/secrets → also a security review, whatever the size: the cwd is the diff's repo and `git rev-parse origin/HEAD` succeeds → `security-review`; otherwise, or when it fails → a separate `reviewer` call with a security-only prompt on the same diff, never folded into the general review.
   - Animation in the diff → also `review-animations`: UI per frontend gate step 6, rendered video per video gate step 5.
   - Model: `reviewer` runs on opus at its default medium or the main session's effort, whichever is higher (main on high → `effort: "high"`); hard to undo (auth/permission, secrets, money, migration) → one level above that, whatever the size. A review that still missed a bug → one tier up per `~/.claude/agent-tuning.md`.
   - Fix every P0/P1 → back to 7; a P0 was found → one P0-only re-check. Still P0 after 2 rounds → stop and report. A P0/P1 you cannot fix (it needs access, an environment or a decision you lack) stays ✗ in Exit, naming what it needs and from whom. P2 → list in the final reply.

**New gate** for a stack or medium: `~/.claude/rules/<name>.md`, `paths:` frontmatter, first line names the toolchain skill to invoke FIRST if the stack has one (design skills stay optional), then a numbered self-check; add its row to Route.

## Tools
- **Code graph (CBM), optional**: its tools are deferred; find one with `searchTools` in a `REPL`, else load it with `ToolSearch` `select:mcp__codebase-memory-mcp__<tool>`. `Transport closed` / `MCP error -32000` → same tool via `~/.local/bin/codebase-memory-mcp cli <tool>` (flags = schema args in kebab-case), or fall back to text search.
- **Text search**: in a git repo `git grep -n` (no zsh glob, passes the `| head` ban); else `Grep`/`Glob` when listed, else `grep -rn`/`find` in a REPL `$` call or `ctx_execute(shell)`.
- **Run/read**: one script that prints only the answer. In a `REPL` (main session, Code Mode): `$` calls, filtered in JS. No REPL (most subagents): `ctx_execute` (`file` for a big file/log), `ctx_batch` for >1 command. A result folded into a search pointer → `ctx_search` with the query it gives; rerunning the command folds again. Pass absolute paths and `git -C <repo>`: a `cd` inside `$` persists into later calls.
- **Docs/web**: library/API docs → WebSearch.
- **Files**: `$` output you will write, parse or slice, or that may pass 4 KB, goes to a scratchpad log first (`cmd > log 2>&1`), read back with `file().slice()`: context-mode folds a bare Read or Bash output over 4 KB into a search pointer (a non-zero exit stays whole) and refuses a bare Read of a file over 16 KB, and a script string, `file().text()` and `edit()` can hold that pointer; `| head` and `| tail` are blocked. Write with `Edit`/`Write`, scratchpad and `/tmp` included; the hook `bash-ban-shell-writes` blocks shell writes in Bash, and code run in `ctx_execute` writes no file either. A file you must read whole (to rewrite or humanize it) → `Read` with `offset`/`limit`; in a REPL, `file().slice()` or `sed -n`. Edit any file with `tools.Edit` after a `tools.Read` of it. Output that feeds a write (a file, an issue, a PR body) is transformed in the scratchpad by a script file. A `reviewer` or `oracle` prompt asks for `| sed -n '<a>,<b>p'` or `git grep -n` instead: the hook blocks every file write from those agents.
- **Shell is zsh**: `$cmd` holding "pnpm ci" does not word-split (exit 127); call each command directly or use the repo script.
- **RTK**: Bash runs as `rtk <cmd>`; unfiltered → `rtk proxy <cmd>`. Details: `~/.claude/RTK.md`.

## Subagents
Main = coordinator: integrates + verifies. Agents pin `model`+`effort`; changing one → read `~/.claude/agent-tuning.md` first.
- **Delegate**: online research, refactor >2 files, summarize >1 file, audit, unknown-repo recon, big log triage. Inline: one chain of dependent steps, work that fits one context.
- **Parallel**: max 3; serial if dependent or same file; risky parallel writes → `isolation: worktree`.
- **Wait**: next step needs the result → run the agent in the foreground. In a REPL, `tools.Agent` returns at launch (`async_launched`): end the script and `Poll`; the report arrives as an agent message. `ScheduleWakeup` belongs to `/loop` only.
- **Prompt**: self-contained, <500 tok: goal + named files/symbols + constraint + acceptance check + return format. A diff goes in as a range the agent runs (`git diff <base> <sha>`; uncommitted work → the SHA `python3 -I ~/.claude/bin/snapshot.py` (Windows: `python`) prints, so later edits leave the range fixed), never pasted: output hooks shorten pasted text. A claim resting on a web page → save the page to the scratchpad and name its path: `reviewer` and `oracle` have no web tool.
- **Pick** by description: `explorer` over `Explore`; `Plan` = steps, `oracle` = decisions (~once per run, own Fable limit).
- **Report = claim**: check the diff, re-run cited evidence, confirm the acceptance check passed.

## Replies
Plain verbs, concrete nouns, numbers over adjectives. Answer first. Bullets > prose. Mermaid when diagram > prose. Deliverables follow their skill's style.

## Context
Post-`/compact`: re-discover tools via `ToolSearch`. Long task: checkpoint progress to its plan or report file. Project `CLAUDE.md` overrides this file; read it and `architecture.md` before cross-cutting work.
- **Memory** (auto-memory) holds one decision per file: the decision and its reason. A changed decision edits its file. Architecture decisions go to the repo's `docs/adr/`.
