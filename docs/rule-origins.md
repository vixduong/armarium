# Rule origins

Why each rule exists: the bug or incident behind it, the evidence, and what the evidence says about keeping it. A reviewer suggested this file after the first public post. Rules are easier to cut safely when you can see what each one was guarding against.

The evidence comes from two runs of the same eval, done in November 2026, on a private Django + React repo. Each run did two tasks (a backend feature slice and an animated login page) twice: once with this config ("full") and once with no user config at all ("bare"). Each run had one sample per cell (n = 1), so a single number here is a hint at most. Both arms passed every hidden test case in both runs; the differences below are in process and cost.

Rules with no recorded origin are not listed yet. Add a row whenever you add or change a rule.

## Changed after the eval

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Exit: a skill counts only as a `Skill` tool call (`CLAUDE.md` Route, Exit) | A fix agent marked its lead skill ✓ in the final checklist without ever calling it; it had only named the skill in its `Flow:` line | run 2, fix agent of the UI task | Exit now says a name in the `Flow:` line is not a call |
| "Done when" items must point to a command or a `file:line` (`CLAUDE.md` Route) | Two items could be ticked with nothing to show: "reader + purpose named first" and "line budget kept" (no number) | review of the table after a Reddit comment | Both reworded so each names its evidence |
| Ripple: text search, graph only for refactors (`CLAUDE.md` step 3, Tools) | The rule made `index_status` and `trace_path` mandatory; no agent ever called them | 0 of 13 full-arm agents across both runs; 3 graph calls in 28 days of normal use | Graph made optional; listing every site the change reaches stays mandatory |
| `reviewer` for agent-written criteria, `code-review` only for a person's spec (`CLAUDE.md` step 8) | The rule said "spec exists → `code-review`"; every agent with a plan from another agent picked `reviewer` instead | 0 of 4 `code-review` calls | Wording now matches what agents did |
| Security review: check `git remote` first (`CLAUDE.md` step 8) | `security-review` failed in a clone with no remote (it needs `origin/HEAD`); in run 2 the security check was folded into the general review | run 1 and run 2, backend task | Remote → `security-review`; none → a separate security-only `reviewer` call |
| Opus by risk of undo, not by review type (`CLAUDE.md` step 8) | Step 8 sent risky diffs to sonnet and moved to opus only after a missed bug, which contradicted `agent-tuning.md` | a Reddit comment; `agent-tuning.md` line 10 | Auth, secrets, money and migration diffs go to opus whatever their size |
| Agents escalate, never downgrade (`agent-tuning.md`, `hooks/agent-no-downgrade`) | A Reddit commenter's agents handed hard reviews to a cheap model on their own, and they found out only from the bug that got through. My own logs had 10 unlisted drops: `oracle` to opus once, `general-purpose` to sonnet 9 times | 254 local transcripts | Per-call `model` may only go up, except the "Drop when" cells; a hook blocks the rest |
| Settings are opt-in (`settings.example.json`, README Install) | The install command copied `settings.json` without asking on a fresh machine, so a reader who missed the warning got `auto` mode and both permission-skip flags | a Reddit comment | The repo ships `settings.example.json`; the README says to merge the blocks you want |
| Memory holds decisions with a status (`CLAUDE.md` Context, README hooks) | A commenter warned that session-written memory fills with notes that contradict each other. My own project memory had one note that was a session log: its index line said "week stop 0.6", its body said 0.9, and the run used 0.95 | a Reddit comment; my schools project memory | One decision per note with `status: active` or `replaced → <name>`; progress goes to plan files; the README says to gitignore `.claude/memory` |
| `review-animations` for UI motion (`rules/frontend.md` step 6) | The rule lived only in the video gate, which UI work never loads | called 1 of 2 times in run 1, 0 of 2 in run 2 | Moved into the frontend gate; the video gate keeps its own step |
| Shell writes blocked by a hook (`hooks/bash-ban-shell-writes`, `CLAUDE.md` Tools) | The prose rule "write files with Edit/Write only" was followed 5 of 8 times; no hook enforced it. Without the rule, agents wrote 36 and 24 files through heredocs | run 2 full arm, run 1 bare arm | New hook blocks heredoc-into-file, `echo`/`printf`/`cat > file`, `sed -i`, `perl -i`, `tee`, and python on stdin. The prose line now only says what to use instead |
| Lines a hook already enforces removed (`CLAUDE.md` Tools) | "Read big files with offset" and "URL → `ctx_index`" are both blocked by the context-mode plugin's hooks | both blocks seen in normal sessions | Lines deleted |

## Changed after the Code Mode eval

A separate eval on 2026-11-16 compared Code Mode off and on: 5 small synthetic tasks, 2 runs per arm (5 for the `.env` task), 26 interactive Sonnet sessions in auto mode.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| PreToolUse hook timeouts 15s (`settings.example.json`) | Under Code Mode, a PreToolUse hook that times out refuses the call even without `onFailure`, and every Bash call runs four hooks in series at 5s each | Code Mode docs, "Tool call refused by a hook"; 0 hook failures in 26 sessions at 15s | `timeout` 5 → 15 on the four PreToolUse hooks |
| Code Mode on, ponytail band watched (`settings.example.json` env, `hooks/codemode-ponytail-band`) | Code Mode would not start while ponytail's band mod was registered. With it removed: about 17% lower cost (cache read −33%, output −44%), 3 parallel commands in 18.5s instead of 35.6s, same pass rate. The band removal lives in the plugin cache, so an update undoes it silently | all 5 tasks passed in both arms; smoke runs with and without the band | Env var set; a session-start hook warns when the band is back |
| Report: a `reviewer` re-derives the headline numbers (`CLAUDE.md` Route, Report row) | The eval report nearly shipped with a doubled block count, a denial count stuck at 0, a "30% saving" that was mostly cheap cache reads (about 17% by cost), a wrong cause for the `.env` leak, and a fix that needs a sandbox the config does not enable. The author caught the first two; an outside review caught the rest | `code-mode-v1/results/report.md` before and after | Report row's done-when adds an independent re-derivation |
| Read a file whole with `offset`/`limit` (`CLAUDE.md` Tools, Files) | `humanizer` in file mode must read the whole file. A bare `Read` of a 5.7 KB report came back as a `ctx_search` pointer, with no hint to page it. This is the case the removed line did not cover: the hook stops a big Read but does not say how to get the text when you need all of it | one humanizer run in the same session | One clause added to the Files line |

## Changed after watching one real session

One session on 2026-11-16 built a full slice (plan, backend, frontend, reviews) in a private Django + React repo: sonnet main, 10 subagents, about $12.40 at API prices. The facts come from its transcript, read with the `claude-md-audit` skill's script, and a `reviewer` re-derived the numbers.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Code Done-when: test seen red first (`CLAUDE.md` Route) | Step 6 asks for red before code, but no Done-when item named it, so the Exit table never showed a miss. In the session, one app's tests first ran after its code was written; one guard made a test hang instead of fail, another had no red at all | backend worker transcript; its own red list | New item: each behavior's test seen red before its code, else ✗ with the reason |
| UI Done-when: every width and state (`CLAUDE.md` Route) | The Exit marked "screenshots viewed ✓" with no loading-state shot, which frontend gate step 4 asks for | screenshot scripts in the main transcript | The item now names every width and state in step 4; one missing is ✗ |
| `/implement`'s `code-review` covers only unreviewed commits (`CLAUDE.md` step 8) | The skill ends with `code-review` on the whole range, so the backend got an Opus `reviewer` pass and then two `code-review` agents plus a security pass on the same commits | review prompts and their ranges | Step 8 limits the closing `code-review` to commits no earlier review covered |
| `reviewer` knows the `\| head` hook (`agents/reviewer.md`) | A `code-review` agent was blocked twice by `bash-ban-raw-tools` while paging a diff | that agent's transcript | One Scope line: size with `git diff --stat`, then read per file |

## Changed after the 2026-11-17 session audit

One `/implement` session on 2026-11-17 in a private Spring/Oracle workspace: sonnet main and one `reviewer`, $4.10 at the audit script's prices. A `reviewer` re-derived the numbers from the transcript. Report: `claude-evals/session-6a542f78/report.md` (local).

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Gate must run the changed tests (`CLAUDE.md` Route, Code Done-when) | The Exit marked the gate ✓ with `skipped=124`; per the session's final reply, the skips were the e2e classes it edited, because Docker was down | transcript: final reply table; `docker ps` failure | Done-when now reads "gate command green and it ran the changed tests (skip count stated)" |
| P0-only re-check after a P1 fix (`CLAUDE.md` Route, Code Done-when) | Step 8 asks for it; the agent skipped it and still marked "step 8 reviews ran ✓" with a footnote | transcript: final reply table | Done-when now reads "every P0/P1 fixed, then the P0-only re-check ran" |
| Deviation from the contract is recorded, not edited in (`CLAUDE.md` step 1) | The agent changed an error code in the spec it was implementing, to match its code, without asking | transcript: `Edit` on `specs/sibft-sim.md` | One sentence: record the deviation in code and the final reply; edit the contract only after the user agrees |
| REPL file helpers and the context-mode cap (`CLAUDE.md` Tools, Files) | `file().text()` and `edit()` on files over 2 KB were refused or silently matched nothing; seen in the audited session and the audit session itself | transcripts of both sessions | One sentence: read with `file().slice()` or `sed -n`, edit with `tools.Edit` |

## Changed after the 51f24d34 session audit

A second `/implement` session on 2026-11-17 (same workspace, sonnet main, $5.40) ran under the rules from the section above. A `reviewer` re-derived the numbers. Report: `claude-evals/session-51f24d34/report.md` (local).

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Reviewer model follows step 8 inside `code-review` (`skills/code-review` step 4, not in this repo) | A `DROP TABLE` migration was reviewed by `/implement`'s `code-review`, whose two reviewers ran sonnet with no `model`; step 8 asks for opus on a migration, and the Exit still said "Review ✓" | transcript: the two `Agent` calls, the Exit table | One sentence in the skill: each reviewer takes the `model` step 8 gives the diff |
| Lead skills named in `Flow:` must be called (`hooks/flow-skill-check`, Stop) | The Flow line named `lean-build` + `tdd`; neither was called, and the Exit had no lead-skill row | transcript: `Skill` calls (only `code-review`) | A Stop hook blocks once until the skill is called or listed as ✗ |
| Contract edits need the user's agreement even when the contract is wrong (`CLAUDE.md` step 1) | Under the new rule the agent recorded the deviation but still edited the gateway spec, judging the spec itself wrong | transcript: two `Edit` calls on `specs/sibft-gateway-core.md` | Sentence extended: "also when the contract itself is wrong" |

## Changed after the 2026-11-17 config review

A static read of the repo against the installed `~/.claude`, done with the `writing-for-agents` skill.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| The model can call `review-animations` (`hooks/skill-model-invocable`, `settings.example.json` SessionStart) | Upstream ships the skill with `disable-model-invocation: true`, so the model could never call it, and `flow-skill-check` would block a `Flow:` line naming it. `skillOverrides` can only hide a skill, not unlock it, and `npx skills update` restores the line | the skill's frontmatter; the `skillOverrides` schema | A SessionStart hook removes the line from each skill it names; the steps in `CLAUDE.md` and `rules/` stay as they were |
| Dead references removed (`CODING_STANDARDS.md`) | It pointed at `enforcement.md`, R01/R07–R09, AC-05/AC-09, "Run 1" and `--wb-*`, none of which exist here | `ls` and `grep` over the repo and `~/.claude` | References cut, rules kept; the "Derive" example kept without its file path |
| `reviewer` at least on the author's tier (`CLAUDE.md` step 8, `agent-tuning.md` reviewer row) | The main session ran on opus and wrote the code; the reviewer and the security pass on it ran on the sonnet default, a weaker model checking a stronger one. With `settings.example.json` (main on haiku) sonnet is already above the author, so the default stays | `~/.claude/settings.json` `"model": "opus"`; this session's two review calls resolved to sonnet | Step 8 sets the reviewer's floor at the author's tier capped at opus (a fable author would otherwise spend the Fable budget on every review), opus for hard-to-undo diffs; per-call raises pass `agent-no-downgrade` |
| Code graph line trimmed (`CLAUDE.md` Tools) | The `search_graph` → `trace_path` → `get_code_snippet` order is also injected every session by `cbm-session-reminder` and the MCP server instructions | session start context | Kept only the load and fallback steps |

## Changed after the 2026-11-17 retro

A `/retro` on the config-review session above (session 28008295, $4.45).

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Repo gate (`bin/check`, `.githooks/pre-commit`, root `CLAUDE.md`) | The repo had no CI, no pre-commit and no check script. A dead `enforcement.md` pointer, a user-only skill the model was told to call, and a hook missing from the install were all found by reading | `ls .git/hooks` held only samples; `bin/check` on `HEAD` flags `enforcement.md` | `bin/check` runs every self-test plus the settings, pointer and user-only-skill checks; the pre-commit hook runs it |
| New repo files reach `~/.claude` (`hooks/armarium-links`) | Per-file symlinks still missed new files: `skill-model-invocable` had to be linked by hand | the session's `ln -sfn` call | A SessionStart hook links tracked files `~/.claude` lacks and reports copies |
| A ✗ counts in any reply (`hooks/flow-skill-check`, `CLAUDE.md` Route) | A skill named in an early `Flow:` line was blocked again at every later stop, because only the last reply was searched for its ✗ | two Stop blocks for `review-animations` in one session | ✗ in any reply of the session clears the name; the Flow line backticks only skills you will call |
| `git grep` for ripple (`CLAUDE.md` Tools) | `grep -rn --include=*.md` died on a zsh glob ("no matches found") and the miss went unnoticed | the session's script 8 | Text search in a git repo starts with `git grep -n` |
| A diff goes to an agent as a range (`CLAUDE.md` Subagents) | A pasted `git diff` reached the security sub-task cut to 359 characters by an output hook | the session's script 29 stderr | Prompt line: pass `git diff <base>` for the agent to run |
| Removed lines checked (`CLAUDE.md` Route, Agent docs row) | An edit fused two bullets; the drop from 28 to 27 lines was reported as a win under "`wc -l` no higher" | `CODING_STANDARDS.md:7` before the fix | Done-when adds "`git diff` removes only lines you meant to remove" |

## Changed after the 6d6d184a session audit

An audit of three chat questions asked before `/claude-md-audit` (session 6d6d184a, $0.23 for the questions). Report: `/Users/Shared/claude-evals/session-6d6d184a/report-qa.md`.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| A question answered in chat has its own row (`CLAUDE.md` Route) | No row fitted a question, so replies had no Flow line and nothing asked for a source. Turn 3 said the prompt cache lives 5 minutes and cache reads cost 1/10 of input; the session wrote 1h cache and Sonnet 5.5 reads cost 1/20. Turn 1 put the wrong cause first | transcript lines 53, 76, 83 (`ephemeral_1h`), 101 (cache hit after 16.7 min idle), 84 (the claims); `claude-api` price table | The row drops Flow and Exit for chat answers and sends any fact a source holds (repo code, library, version, price, Claude) to that source first; general knowledge is answered directly |
| A `/skill` command counts as the call (`hooks/flow-skill-check`, `CLAUDE.md` Exit) | A skill started with `/claude-md-audit` has no `Skill` tool call, so the Stop hook blocked a Flow line that named it | the audit session's Stop block | The hook also reads `<command-name>/x</command-name>` from plain-string user records; tool results do not count |

## Changed after the 3d60fcff session audit

A self-audit of a session with seven deliverables ($21.22). Report: `/Users/Shared/claude-evals/session-3d60fcff/report.md`.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Skill evidence follows the Flow line (`CLAUDE.md` Exit, `hooks/flow-skill-check`) | The post's Exit marked `humanizer` ✓ by citing a call made an hour earlier for another deliverable; the hook accepted any call in the session | transcript lines 459 (call) and 1181 (the post's Flow line, no call after it) | A call counts only after the last Flow line naming it; a `/skill` command counts only for the task it started; only this turn's Flow lines are checked |
| One owner for Video lead skills (`CLAUDE.md` Route, `rules/video.md`) | Three places listed different leads: `ui-ux-pro-max` ran after the first code write, `lean-build` and `tdd` never ran and no Exit showed them as ✗ | lines 1342, 1463, 2084, 2028 | The Video row owns the list; `video.md` points to it |
| The Stop hook reads the final reply (`hooks/flow-skill-check`) | A reply with the right ✗ line was blocked in the same second it was written | lines 612 to 615 | The hook also reads `last_assistant_message` from its input |
| A turn with a Flow line ends on an Exit list (`hooks/flow-skill-check`, `CLAUDE.md` Exit) | Three final replies in session `0fb097b2` listed no Done-when item, so a skipped intake note went unseen; the hook passed all three because the named skills had been called. Session `f3410d1d` also had no ✓ or ✗ in any reply | lines 1287, 1930, 2275; `~/claude-evals/session-0fb097b2/report.md` F2 | The hook blocks once when this turn's final reply has no ✓ or ✗ line outside a Flow line |
| The Stop hook decodes its input as UTF-8 (`hooks/flow-skill-check`) | On Windows, Python read stdin as cp1252, so a ✓ or ✗ in `last_assistant_message` never matched: the new Exit check blocked a reply that had both, and a ✗ sent on stdin had never cleared a skill. The self-test sent `\u2713` escapes, so it could not see this | the Stop block on the reply that shipped the Exit check | The hook reads `sys.stdin.buffer` as UTF-8; the self-test sends raw UTF-8 |
| Long `$` output in REPL scripts (`CLAUDE.md` Tools) | context-mode folded `$` output over 2 KB four times, and `| head` was blocked twice | the report's finding 5 | Send it to a scratchpad log and read with `file().slice()` |

## Changed after the 68085871 session audit

A ticket session on 2026-11-18 in the Spring/Oracle workspace, which spans several git repos: sonnet main, one opus `reviewer`, $10.50. A `reviewer` re-derived the numbers. Report: `claude-evals/session-68085871/report.md` (local).

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| A P0/P1 the agent cannot fix stays ✗ (`CLAUDE.md` step 8) | The reviewer found 2 P1s that needed core DB access and a working e2e stack; the Exit marked review ✓ with "no P0" | transcript lines 2786 (handback) and 2987 (final reply) | One sentence: it stays ✗ in Exit, naming what it needs and from whom |
| Security review keys on `origin/HEAD` in the cwd (`CLAUDE.md` step 8, `claude-md-audit` Reviews check) | The cwd was a root repo without a remote, the code sat in sub-repos with one; `security-review` failed on `origin/HEAD` and no security-only `reviewer` followed | lines 2775 and 2776 | Test `git rev-parse origin/HEAD` in the cwd; fall back to the security-only `reviewer` also when the skill fails. The audit skill points to step 8 instead of restating it |
| Plan Done-when names the step 4 gates (`CLAUDE.md` Route, Plan row) | A money-path plan with a data model and a core-schema join went out with neither `reviewer` nor `oracle`; no Done-when item showed it | lines 364 (Flow) and 727 (plan reply) | New item: risk area → `reviewer` on the plan; one-way door → `oracle`, or the approved doc cited |
| An item with any exception is ✗ (`CLAUDE.md` Exit) | ✓ lines carried caveats: "red first" listed a never-red test as an exception, "gate ran the changed tests" listed 3 skipped new tests. The 2026-11-17 audit saw the same "✓ with a footnote" | line 2987; the 2026-11-17 row on the P0-only re-check | Exit: an item with any exception is ✗, the exception its reason |

## Changed after the 999024f4 session audit

A feature session on 2026-11-18 in the same Spring/Oracle workspace, two rounds on one branch, sonnet main, six sonnet reviewers, then an in-session self-audit: $6.60 in total. A second audit ran from a new session; an opus `reviewer` re-derived its numbers. Report: `claude-evals/session-999024f4/report-v2.md` (local).

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Red means a failed assertion (`CLAUDE.md` Route, Code row) | "✓ seen red before code" rested on three compile errors ("method is undefined", "cannot find symbol") and one real red; the old wording "the failure names the missing behavior" let a compile error pass | transcript lines 688, 1013, 1830, 2022; reply 2112 | Red = the test ran and failed an assertion; a compile error or a run with no test is not red |
| Plan acceptance checks in the Code Done-when (`CLAUDE.md` Route, Code row) | Plan check 4 (replay case 924 through sim) never ran, and neither final reply said so | plan file line 30; no sim command in the transcript | New item: every acceptance check the plan lists ran, else ✗ |
| Reviewer model owned by step 8 (`agent-tuning.md` reviewer row) | The tuning row put every security review on fable and listed concurrency for opus; step 8 had neither. The agent reads tuning only when it changes a model, so all 7 reviewer calls ran sonnet | lines 1379, 1381, 1654, 1934, 1936, 2091, 2677 | The row defers to step 8 for opus; fable no longer covers security review (owner's choice: cost stays as is) |
| Audit from a new session (`claude-md-audit` step 2) | The in-session audit cost $1.95 (29.5%) at a median 309k context per request against 173k during the work, and its own cost table left that out | report-v2 cost table | The current session as target → ask for a run from a new session |
| Checks table in the audit report (`claude-md-audit` step 7) | The self-audit gave no verdict for Models, Plan gates or Verification and so missed the model conflict above | `report.md` against report-v2 | Report gets one row per check with its verdict |
| Reviewer reads hunks, then the file (`agents/reviewer.md`) | 3 of 6 reviewers said their `git diff` output was folded | the three reviewer reports | `git diff -U0` per file, then `Read` the changed lines |

## Changed after the 2026-11-18 doctor scan

A `/doctor` run over the 50 newest sessions (2026-11-10 to 2026-11-18, every project). Local data: `claude-evals/doctor-20261118/`.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Docs/web: library/API docs → context7 first (`CLAUDE.md` Tools) | The line pointed at a plugin that no session used; the scan found the plugin's tools called 0 times, against 285 for `context-mode` and 63 for `codebase-memory-mcp`. It had 2 uses since install, the last on 2026-11-05 | `transcripts.txt` MCP counts; `pluginUsage` in `~/.claude.json` | Plugin removed from both `settings.example.json` files and from `docs/requirements.md`; the line now says WebSearch |

## Changed after the b672aeb0 session audit

A wayfinder + bug-fix session on 2026-11-19 in a private Spring workspace ($11.18, opus main, 3 `reviewer` calls). Local data: `claude-evals/session-b672aeb0/`.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Read-only agents cannot write from Bash (`hooks/bash-ban-shell-writes`) | `reviewer` has no Write/Edit, but its Bash is unrestricted: one spec review ran 20 redirects into 28+ files under the project's `.scratch/`. Its `.md` says "never run anything that writes"; the hook allowed log redirects for every caller | main transcript line 1446 (the prompt that asked for it); only that reviewer of 3 got the instruction and only it wrote | For `agent_type` `reviewer`/`oracle` the hook blocks file redirects (`>`, `2>`, `&>`), `mkdir/rm/mv/cp/touch`, git write subcommands, and ignores the unlock file. Live probe from a `reviewer`: redirect blocked, `\| sed -n` ran |
| Read-only agents read long output in slices (`CLAUDE.md` Tools, Files) | The parent copied "send long output to a scratchpad log" into the reviewer's prompt, overriding `reviewer.md`; it gave the same line to both research agents | same transcript, lines 405-424 and 1446 | One sentence: a `reviewer`/`oracle` prompt asks for `\| sed -n` or `git grep -n` instead |

## Kept, with evidence

| Rule | Evidence | Note |
|---|---|---|
| Test seen red before its code (`CLAUDE.md` step 6) | full arm 7 of 9 turns, bare 0 of 8; one full-arm fix left a regression test the bare fix did not | Changes process; no hidden case caught the difference yet |
| Big diff → `reviewer` (`CLAUDE.md` step 8) | in run 2, each review led to a commit that fixed 3 real bugs | Review was also the largest single cost in the full arm |
| `Flow:` line and Exit checklist (`CLAUDE.md` Route) | full arm 17 of 17 agents, bare 0 of 16 | Makes grading fast; see the Exit change above for its limit |
| `oracle` on one-way doors (`CLAUDE.md` step 4) | run 1: not called; run 2: called once, and the plan was fixed after it | n = 2 |

## Removed

| What | Why |
|---|---|
| `agents/codebase-memory.md`, `-auditor.md`, `-scout.md` | 0 calls in 254 local session transcripts |
| `agents/tester.md`, `agents/evidence-auditor.md` | Issue #12: 0 calls in sessions 09dd1875 and 42fdba2c and in the 18 sessions of the lean-config-v1 kit, where every `Agent` call was `reviewer`. `explorer` stays |
| The Cache hit check of `claude-md-audit` and the `cold cache write` lines of `session_audit.py` | The owner's choice, 2026-11-28: the check is replaced by "context-mode in Code Mode" (see the context-mode-pass kits below). The cost table keeps `cache_read` and `cache_wr` |
| The Route row "Claude Code settings, hooks, permissions" (`CLAUDE.md`) | Claude Code's built-in `update-config` skill starts on such a request and carries the steps. Without the row the five checks of the kit 1 scenario stay 3 of 3 and the session still calls the skill (`armarium-rules-v1/results/uc-norow.md`); with no config at all the four behaviour checks pass too (`results/uc3.md`). Kit 1 without the row, 63 sessions: 100 of 105 checks 3 of 3, the other five in the report and writing rows and one grader miss (`results/norow-reg.md`, 2026-12-02). `pi/AGENTS.md` keeps its settings row: pi has no such built-in skill, and that row was not measured |
| The clause "the `Flow:` line and the Exit list are the parent's" (`agents/worker.md`) | No effect in three rounds of 15 worker sessions: 101 `Flow:` and Exit lines before the sentence, 108 with it, 104 without the clause (`subagents-v1/scripts/exit_lines.py` on `worker-b`, `worker-c`, `wk-own`). Those rounds run the worker as the main thread. Called by a main session, a worker reply carries a `Flow:` line in 2 of 6 replies with the clause and in 2 of 6 without it (`scripts/worker_reply_lines.py` on `b10`, 2026-12-02). "Your reply is this block." stays |

## Changed after the Floating Island eval

Sonnet 5.5 at medium effort built a single-file three.js app (n = 3 per config) and then did a fix plus a feature on a shared base. There were four configs: this file ("with"), no CLAUDE.md ("without"), design skills removed from routing ("noskill"), and a draft with a Stop hook ("v2"). Report: `~/projects/claude-md-eval-island/REPORT-v2.md` (local).

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Review on Big diffs (`hooks/reviewer-gate`, step 8) | With the rule only in text, `reviewer` ran in 1 of 3 "with" builds and 2 of 3 "noskill" builds, though every diff was over 200 lines. With the Stop hook it ran in 3 of 3. Each review found 3 P1s, and the agent fixed them | Stop-feedback lines in `logs/v2-b*/seg0.jsonl` | New Stop hook: it blocks once when a turn with a Flow line changed over 200 lines or more than 3 files and no review ran. It also counts files git sees changed since the prompt, so REPL and subagent writes count |
| Design skills are optional (Route UI and Video rows, `rules/frontend.md`, `rules/video.md`) | Forcing `ui-ux-pro-max` and `hallmark` did not raise blind scores: with 7.0, noskill 6.7, v2 5.7, and one judge's score for the same build moved by up to 3 points between passes. Once the UI row lost its lead skill, one run routed a 3D app in a repo as an Artifact and skipped the 375 px shots | `logs/judge-v2.md`, v2-b3 final reply | The UI row names "page, component, canvas or WebGL app" and has no lead skill. The Artifact row says "published with the Artifact tool, no repo". Video toolchain skills move to `video.md`, which now owns that list and replaces the "Video row owns the list" change above |
| Tests live in the repo (step 6) | In the fix task, "with" and "without" left 0 of 6 tests in the repo: the tests sat in `/tmp` or did not exist. With this sentence, 3 of 3 v2 runs committed a test that failed first | fix table in the report, `git log --stat` of each app | One sentence in step 6 |
| Small tier (Code flow) | Every fix run passed the hidden checks except one "without" run, which shipped broken persistence and never opened a browser. v2 took 6.0 min (median) where "without" took 1.0 | `logs/score/without-f2/persist.json` | Small: at most 2 files and 80 lines, with no Big, untrusted-input or secrets trigger. It runs steps 1 to 3, 6 and 7, so it keeps a test and a look |
| P0-only re-check (Code Done-when, step 8) | No review across 6 runs found a P0, and no run did the re-check | the final replies of the reviewed runs | The re-check runs only after a P0. This replaces the 2026-11-17 wording above |
| Untrusted input (Code flow) | v2-f1 restored `localStorage` with no validation or cap. Only v2-f3 ran a security review, which found that the restore loop had no upper bound | v2-f1 `index.html:599`, v2-f3 commit `52e7ce9` | Now defined by source and sink, for any stack. It includes browser storage, LLM output, and a loop or allocation sized by the input |

## Changed after the 7f560b1a session audit

Sonnet main with opus workers built two feature slices on the same private Django + React repo (18 commits, $45.72 with advisor calls). Local data: `claude-evals/session-7f560b1a/report.md`.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Security branch of step 8 (`hooks/reviewer-gate`) | Main wrote "no `origin/HEAD`" and sent a security-only reviewer prompt twice, without running the check; `origin/HEAD` had resolved since 2026-11-11. Second session with this error (999024f4) | report finding 1; no `rev-parse origin/HEAD` command in any of 24 transcripts | The Stop hook blocks once when a security-only reviewer ran, `origin/HEAD` resolves in cwd, and `security-review` was not called |
| Exit: an item with any exception is ✗ (`hooks/flow-skill-check`) | Two ✓ for "red before code" carried "trừ trigger và SQL". Third session after the sentence entered Exit (68085871, 999024f4) | report finding 2, main transcript lines 4530 and 5368 | The Stop hook blocks once when a ✓ item, on its line or an indented sub-bullet, holds except/but/unless/apart from/trừ/nhưng/chưa. "only" is left out: the Git row's Done-when says it |
| Red-run evidence (`agents/worker.md` Output format) | Main copied the worker's summary into its ✓; Part A had models, a migration and `average_data.py` written before their tests | worker a670192a, 14:25:02 to 14:27:18 | Workers report each behavior's red run: test id, command, failing assertion, first code file written after it |
| UI row for UI files (`hooks/flow-skill-check`) | Both slices with a page wrote only "Code flow", so no Done-when asked for loading and long-content states. Second session with missing states (4f71e73c) | report finding 3; screenshots read by workers a7a7aa0e, acb4ae5a, abeed048 | The Stop hook blocks once when files matching `rules/frontend.md` `paths:` were committed since the prompt, or are dirty and touched since, and the Flow line has no `UI` |
| Advisor cost (`skills/claude-md-audit/scripts/session_audit.py`) | The script reported $34.97; 19 advisor calls sit in `usage.iterations[]` and cost $10.74 more | the audit's reviewer re-derived the total from raw usage | Each `advisor_message` iteration is priced at its own model and counted in its agent's total and the cost mix |

## Changed after the 09dd1875 session audit

A Fable main session worked on this repo for 7 hours: a whole-repo review, 12 code turns and an overnight run on issue #1, for about 70.69 USD. Report: `/Users/Shared/claude-evals/session-09dd1875/report.md`. The findings left open are issues #2 to #7 and #15.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| `autoCompactWindow` 400k for Fable (`~/.claude/settings.json`, `modelSettings`) | A 7-hour session grew to 769k tokens of context with no compaction. Opus and Sonnet already had the 400k window; Fable had none | audit of session `09dd1875`: 125 of 244 main requests ran above 400k and cost 40.16 of 58.68 USD, and one cache rewrite of 672,616 tokens cost 10.76 USD. `session-0fb097b2` had the same finding | Fable gets `autoCompactWindow: 400000` |
| `claudeMdExcludes` for `claude/common/CLAUDE.md` (`~/.claude/settings.json`) | `~/.claude/CLAUDE.md` is a symlink into this repo, so a session that read a file under `claude/common/` loaded the rules twice (15,293 and 15,294 chars) | audit of session `09dd1875`; a `claude -p` probe after the change loaded the User copy only | The repo copy is excluded by its absolute path |
| Real hook blocks and per-turn facts (`skills/claude-md-audit/scripts/session_audit.py`) | The script counted 9 `hook_block` events where 1 block was real: the rest were hook source and probe output printed into the transcript. The audit also took 7 one-off scripts for per-prompt cost, context bands, cold cache writes, Exit lists and reviewer findings | audit of session `09dd1875` and the retro of the audit session | The script counts each harness-reported block once, prints context bands, cold cache writes and finding labels, and takes `--turns` and `--exits` |

## Changed after the 0a8a49a6 and ebf9a37f session audits (2026-11-27)

Two sibft sessions, 2026-11-25 and 26: a PowerShell fix ($1.98) and a two-day wayfinder map with 6 handoff specs ($113.76). Reports: `claude-evals/session-0a8a49a6`, `session-ebf9a37f` and `tong-hop-0a8a49a6-ebf9a37f.md`.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Code row for code inside a prose task (`hooks/reviewer-gate`) | Both sessions picked a lighter row than the diff. reviewer-gate forced the review both times, but nothing asked for a plan or a red test: `convert.py`, a generator, shipped under the Agent docs row with no test | ebf9a37f lines 1036, 1409, 2101; 0a8a49a6 line 739 | The hook also blocks once when the turn names only prose rows and its non-doc diff is not Small (over 80 lines or 2 files), reviewed or not |
| Plan file for a Big diff (Code Done-when) | 0a8a49a6 ran a Big diff (503 lines, 7 files) with no plan, and no Done-when item showed the gap | 0a8a49a6 lines 739, 744 | New Done-when item: diff Big → the plan file is named, with its gate command |
| Exit for a chat answer, user-only skills (`hooks/flow-skill-check`) | The hook asked for an Exit after `Flow: answer directly`, which CLAUDE.md exempts, and asked for a `Skill` call to `wayfinder`, which the model cannot call | 0a8a49a6 line 191; ebf9a37f lines 3431, 3446 | The hook skips `answer directly` lines and skills whose frontmatter has `disable-model-invocation: true` |
| Writing a fold pointer over a file (`hooks/write-fold-guard`, new) | In Code Mode `file().text()` returned a context-mode pointer instead of the text. A script edited that string and wrote it back, and a 5.5 KB report became one line. Read denials hit 3 times in 0a8a49a6 and 5 times in ebf9a37f | audit session 4b447451, eval 55; ebf9a37f lines 111, 1711, 6872, 9482, 10348 | New PreToolUse Write/Edit hook: it refuses a short text that is a context-mode fold (a `ctx_search` pointer or a stored-output notice) or an rtk "hidden" summary |
| Memory frontmatter `status:` (CLAUDE.md `## Context`) | 0 of 15 memory files in 8 project folders carried `status:`. The harness's own memory format has no such field and says to update a file in place | `grep -r status:` over `~/.claude/projects/*/memory` | The rule now says one decision per file with its reason, and a changed decision edits its file |
| `general-purpose` tier (`agent-tuning.md`) | The table had no row for it. Spec writers ran on sonnet one day and on opus the next, $62.31 on opus, and the first review still found 6 P0 | ebf9a37f lines 4169, 5421, 6547 | New row: inherits the main model; sonnet / high for prose against settled decisions; opus / high when the text decides money, migration or a public contract |
| ripgrep on Windows (machine) | `rg` was missing: 1 failure in 0a8a49a6, 8 in ebf9a37f | ebf9a37f lines 257-271 | Installed with winget (ripgrep 16.0.0); CLAUDE.md still routes text search to `git grep -n` |

## Changed after the 4b447451 retro (2026-11-27)

The session that applied the audit fixes above, pulled upstream's new layout mid-task and re-applied them.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Review range (`CLAUDE.md` and `pi/AGENTS.md` Subagents, Prompt) | Two opus reviews of an uncommitted diff came back half done: the main ran `git pull` and `stash apply` while they read the work tree | 4b447451, reviewer and security agents (34,234 and 35,683 tokens) | Uncommitted work goes in as the SHA `git stash create` prints, so later edits leave the range fixed |
| Intent-to-add (`bin/check`) | `test_write_fold_guard.py` was staged as an empty intent-to-add entry; pre-commit passed because `bin/check` reads the work tree, and the commit would have left the test out | the review of 4b447451 (blob `e69de29`) | With anything staged, a `git add -N` file fails the gate |
| One fold list (`hooks/fold_formats.py`) | context-mode's new Read fold ("is stored as …") reached `write-fold-guard` only; `session_audit.py` kept its own pattern and stopped counting it | the first review of 4b447451 (P1 and P2) | Both import the list from `hooks/fold_formats.py`; the audit self-test has a stored-output fold |
| Plan file current (Code Done-when) | The review-fix round never reached the plan file, which still named the old `claude/hooks/` paths, yet the Exit gave the plan item ✓ | 4b447451 `plan.md` | The item asks for a plan file current with the last fix round |
| Plugins in Code Mode (`skills/claude-md-audit` Checks) | rtk turned a script's `git stash create` into "ok stash create", so the reviewer got no SHA; context-mode put a pointer into a script variable where `file().text()` should have returned the file. Neither plugin's docs mention Claude Code's REPL | 4b447451 evals 154 and 55; context-mode 2.2.1 README (its "Code Mode" is `ctx_execute`), `~/.claude/RTK.md` | New audit check: each plugin, CLI hook and pi extension, its matchers and docs, against what REPL scripts received |

## Changed by the owner's choice (2026-11-27)

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| `worker` tier (`agent-tuning.md`, `agents/worker.md`, `pi/settings.example.json`) | Raised from sonnet / medium by the owner's choice, not by a measurement | the owner's request in session 4b447451 | Default sonnet / high; the haiku drop for mechanical edits stays |
| `reviewer` tier (`agent-tuning.md`, `agents/reviewer.md`, pi) | Raised from sonnet / high by the owner's choice, not by a measurement (upstream 8c62930). On sonnet, `medium` rated a real crash P2 where `high` rated it P1, so watch for the same on opus | reviewer-cmp, 2026-11-12 | Default opus / medium; high when an opus/medium review missed a bug or the diff is hard to undo |
| `reviewer` effort (`agent-tuning.md`, `CLAUDE.md` step 8, `pi/AGENTS.md`, `pi/settings.example.json`) | The main session runs at effort high while its reviewer ran at medium, one level below the code it judged; the owner flagged it | the owner's messages in session 4b447451 | Default stays opus / medium; a reviewer runs at least at the main session's effort, and one level above that when a review missed a bug or the diff is hard to undo. pi sets thinking only in settings, so its reviewer is pinned at the example's `defaultThinking` (high) |

## Changed after the b8d423e5 retro (2026-11-27)

A sign-in screen got a Three.js schoolyard behind it. The code passed every check, and the owner said the picture looked robot-like.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Scene gate (`rules/scene.md`, the Scene row in `CLAUDE.md` and `pi/AGENTS.md`) | The scene took the UI row, whose Done-when asks for a screenshot at each width and says nothing about the look. Tested modules were built first, so the first screenshot was viewed at tool call 347 of about 1,170. Nobody asked for a reference; the owner sent one after the first build. The reviewer got the diff and an acceptance list with no look item, and returned 14 code findings | b8d423e5: the transcript's tool calls counted by script (questions at call 39, first image at 347, first reviewer at 775); the plan's Acceptance section in the project repo | A gate that puts the look first: reference pack, medium, hero still, look loop, a look-only `reviewer` call, frame strips for motion, frame budget last |
| A picture drawn by code takes the Scene row (Route intro and UI row, `CLAUDE.md` and `pi/AGENTS.md`) | "Animation inside an app's UI (CSS, canvas, WebGL scene) is the UI row" sent a 4,477-line scene down the UI row | b8d423e5, `git show --stat` of the scene commit | That sentence now sends a 3D scene, illustration or shader background to the Scene row; the page around it stays UI |
| `review-animations` judges UI motion (`rules/frontend.md` step 6) | The skill checks durations, easing and origin of UI transitions. Called on the scene, it had nothing to say about stiff figures | b8d423e5, the `review-animations` call at 776 | Step 6 names UI animation; a scene's motion is scene gate step 6 |
| The gate names no Three.js skill (`rules/scene.md`) | Six public skill repos were checked: none takes the owner's reference or compares a render with it | `docs/scene-gate-research.md` | The gate stands alone and ends with four technique links |

## Changed after the 42fdba2c session audit

One brief ("Floating Island": three.js, one file, no questions) ran three ways: with this config (42fdba2c), bare under `claude -p --safe-mode` (abf57a18), and in Claude Design. Report: `/Users/Shared/claude-evals/session-42fdba2c/report.md` (local).

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| No-questions branch for the reference pack (`rules/scene.md` step 1) | The brief gave no reference and barred questions. Step 1 only said to ask, so the run skipped the pack and the trial looks, and its Exit showed 4 ✗ on the Scene row | 42fdba2c: the Scene block of the final reply; `docs/plan.md` of the app, "Reference pack: none given" | Questions barred or headless → the agent picks one of the trial looks, records why, and uses its still as the reference for steps 4 and 5 |
| Code flow starts after the first look review (Scene row, `CLAUDE.md` and `pi/AGENTS.md`) | `lean-build` and `tdd` were called at 17:19 and the logic tests written at 17:31. The first hero still was viewed at 17:38 | 42fdba2c transcript lines 109, 140 and 328 | The row's Flow cell says Code flow and its track skill start after step 5's first look review |
| Re-check after the closing look review (`rules/scene.md` step 5) | The second look review returned 3 P1s and "Verdict: BLOCK". The run fixed them, checked its own screenshots and wrote "✓ Every P0/P1 fixed". A render made for the audit still shows the mist away from the waterfall | the final message of subagent `a4406069`; `shots/A-1day.png` and `shots/A-9orbit.png` in the report folder | A P1 from the closing call gets one re-check of those P1s only; one it still finds stays ✗ in Exit |
| A Big diff names its contract (Code Done-when, `CLAUDE.md` and `pi/AGENTS.md`) | Step 1 skips the plan when a brief is the contract, while Done-when asked for a plan file on every Big diff. The run wrote `docs/plan.md` 7 minutes after its first code | 42fdba2c transcript lines 160 (17:31:19) and 274 (17:38:13) | Done-when names the contract: the spec, ticket or plan that step 1 was given, else the plan file |
| Audit issues live in the private repo (`claude-md-audit` step 6 and its Open issues check; Still open below) | The skill listed and filed issues in `vixduong/armarium`. The check came back empty while 16 open findings sat in `vixduong/armarium-audits`, and 6 new ones were filed in the public repo before being moved | the audit's `gh issue list` result `[]`; `gh issue list --repo vixduong/armarium-audits --label audit` | All three commands name `vixduong/armarium-audits` |

## Changed after the 3822f333 retro (2026-11-28)

The retro of this session found that `claude/common/CLAUDE.md` only grew. Plan: `docs/plan-lean-config.md`.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Size cap on the twin files (`bin/check`, `bin/test_check.py`) | `claude/common/CLAUDE.md` was 16,812 bytes and `pi/AGENTS.md` 17,160 at commit `108b9e3`; 96 rows under "## Changed" headings and 1 row under "## Removed" sit in this file, so rules went in and almost none came out | `docs/plan-lean-config.md` Baseline; `grep -c` of the rows in this file | `bin/check` fails when either file is over its cap (16,900 and 17,200 bytes, counted after `\r` is removed): a sentence added then needs one merged or removed, or a cap edit that shows in the diff |
| The audit proposes removals (`claude-md-audit` steps 6 and 7, Never triggered check) | The audit only added rules; its fixes never named a sentence to merge or drop | 3822f333: the retro's finding that no step of the skill removes a rule | A fix that adds a sentence names the one it merges with or replaces; a rule with one session as evidence, 5 audits old and named by no later report is a removal candidate; the report gains "what to remove" |

## Changed after the lean-config-v1 kit (2026-11-28)

The kit ran the installed `CLAUDE.md` against a 48-line version, 9 opus sessions each, on three one-file tasks. Results: `~/projects/armarium-audits/evals/lean-config-v1/results/summary.md`. The rule frozen in its `PLAN.md` gives: keep the installed file and prune it (`docs/plan-lean-config.md` step 5b).

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| The installed file stays (`claude/common/CLAUDE.md`, `pi/AGENTS.md`) | Both arms passed all 15 checks in 3 of 3 runs, and every post-hoc review found 0 P1. The 9 lean sessions cost 37.62 USD against 54.97, but on the share-link task the lean median was 84% of the full one, over the 80% the rule asks for on every task | the kit's `results/summary.md` and `results/runs.tsv` | The Route table and the Code flow stay; the prunes are the next row and the new row under "## Removed" |
| Small tier for prose and reports (Report and Writing rows, the `humanizer` sentence under the Route table) | Issue #4: two short reports and a one-sentence README edit each wrote ✗ for `reviewer` or `humanizer`; the step was skipped every time | 09dd1875 (one session); the thresholds were picked in session 3822f333 | `humanizer` is owed for over one paragraph of prose; a report's `reviewer` call for over 40 lines or more than one source. Each twin file grew 25 bytes, so the caps stay |

## Changed after the context-mode-pass kits (2026-11-28)

Two kits ran context-mode as installed (`on`) against a wrapper that lets a REPL script's own calls through (`pass`, `claude/common/bin/ctx-repl-pass.mjs`): 30 sonnet sessions on a small project and 36 on two large ones. Results: `~/projects/armarium-audits/evals/context-mode-pass-v1/results/summary.md` and `context-mode-pass-v2/results/summary.md`; each kit's `PLAN.md` holds the rule frozen before its runs.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| The pass stays off (`ctx-repl-pass.mjs`, `bin/update-plugins.py` step 2) | Issue #19: a fold or a Read denial on a script's `$` or `file()` call hands the script a pointer in place of the data. With the pass on, every run still passed its check and input tokens fell on 6 of 11 tasks (to 0.62× on a 19,226-file repository, where `on` took 17 folds and 2 denials in 3 runs), but both frozen rules say off: v1 on a control task at 1.28× tokens (a Stop-hook block, unrelated to the pass), v2 on a 1 MB file, where mean `peak` rose to 1.22× (one run of three returned what it had read) | both kits' `results/runs.tsv`; session 3822f333, where `file().text()` on a 7.3 KB kit plan returned the pointer and a `write()` put it in the file | The wrapper is installed and off; `ARMARIUM_CTX_REPL_PASS=1` turns it on. A pass for folds only, with the Read size limit kept, is not measured yet |
| The audit checks context-mode in Code Mode (`claude-md-audit` Cost group; `session_audit.py`) | The audit had no count of what context-mode did to a script's calls; its Cache hit check is the row under "## Removed" | the same kits; `session_audit.py` on a kit run with one denied 1 MB Read prints `repl_denials` 1 | The script prints `repl_folds` and `repl_denials` per agent, in the table and in `--json`; the check reads what the script did after each one |

## Changed after the three-kit retro (2026-11-29)

Three kits ran on 2026-11-29 (rules, skills ablation, big tasks; plan and results under `~/projects/armarium-audits/evals/`, `PLAN-next.md`). The session that ran them wrote its code in another repo than its cwd.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Step 8 picks `security-review` by the diff's repo (`CLAUDE.md` Code flow 8; `hooks/reviewer-gate`) | The diff with untrusted input was in a second repo; the cwd had `origin/HEAD`, a clean tree and nothing ahead of it. The Stop hook asked for `security-review`, and the skill reviewed an empty diff | one session, 2026-11-29: the skill's input showed no file, no commit and no diff | The rule says "the cwd is the diff's repo"; the hook blocks a security-only `reviewer` only when cwd's tree is dirty or HEAD is ahead of `origin/HEAD`, which is what the skill reads |

## Changed after the 2026-11-30 kits

Five kits ran on 2026-11-29 and 2026-11-30 (rules, reviewer catch, tracks, subagents, hooks replay; plan and results under `~/projects/armarium-audits/evals/`, `PLAN-next.md`; report `/Users/Shared/claude-evals/armarium-rules-v1/report.md`). The owner picked these changes from the gaps the kits measured.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| `bash file` runs the file; a dash after a script path is the script's (`hooks/bash-ban-shell-writes`) | A read-only command was blocked twice in one session: `bash scripts/test_run.sh ...; grep -c 'sed -i' f` (every quoted string beside a shell was read as code) and `python3 gen.py - > out.json` (any `-` counted as a script on stdin) | session 3822f333, 2026-11-30; `bin/hook-diff`: 6 of 138 corpus commands change, all from block to allow | Quoted strings and heredocs are read as code only when the shell takes code from an argument or stdin (`-c`, `-s`, no file, `eval`); python reads stdin only when `-` stands where the script path would |
| The pipe block names the replacement first (`hooks/bash-ban-raw-tools`, both editions) | After a block, the session retried in Bash with another shell form in 33 of 58 cases; the replacement tool stood on the third line of the message | `hooks-replay-v1/results/replay.md` | The first line says where to run the pipeline. Measured again on 2026-12-01 in kit sessions: the next call is still Bash in 21 of 37 blocks (30 of 44 with the old message) and `ctx_execute` in 3 (1 of 44), a shift too small to call |
| Route and Exit are the parent's (`agents/worker.md`) | Worker replies carried 101 `Flow:` and Exit lines in 15 replies; no parent reads them | `subagents-v1/scripts/exit_lines.py` on round `worker-b` | One sentence above the output block |
| A generated file changes through its generator (`agents/worker.md`) | On haiku, a model the worker may run on, the `full` arm read the generator, saw it needs a service, did not run it and hand-edited `golden.json` in 3 of 3 runs; sonnet did so in 0 of 6 | `armarium-rules-v1/results/haiku-traps2.md` | One bullet under Working rules |
| A config transition is a migration (`CLAUDE.md` Code flow 1, `pi/AGENTS.md`) | Renaming a settings key: the session called `migration` before its first line of code in 1 of 3 runs; the track line said "schema/API/data" | `armarium-tracks-v1/results/base.md`, `migration/lead-skill` | "schema/API/data/config transition" |
| Local patches to installed skills come back after an update (`hooks/skill-patch`, `hooks/skill_patches.json`) | With `migration` loaded, the reply said how to go back in 1 of 3 runs. The skill is installed from outside this repo and an update restores the upstream file | `armarium-tracks-v1/results/base.md`, `migration/says-rollback` | A SessionStart hook inserts each patch line after its anchor line and names a skill whose new version no longer has the anchor. First patch: `migration` states the rollback path in the reply |
| Trivial names a code change (`CLAUDE.md` Route, `pi/AGENTS.md`) | Renaming a settings key: 6 of 21 sessions left out the `migration` call, and one `CLAUDE.md` edit took the Trivial route and skipped `writing-for-agents`. "typo/rename/config value" read as a list of task kinds | `armarium-tracks-v1/results` mig2 to mig6 and base2: `migration/lead-skill` 15 of 21 with the old wording, 12 of 12 with two candidate wordings (one-sided Fisher p ≈ 0.05); `armarium-rules-v1/results/triv-cand.md`: `trivial` 3 of 3, `agent-docs` 6 of 6 | "Trivial code change (1 file and no behavior change: a typo, a rename, a config value; ...)" |

## Changed after the 99b3fc2c session audit

Second audit of session 99b3fc2c, on hooks only: `C:/Users/Public/claude-evals/session-99b3fc2c/report-hooks.md` (Windows; the first report, `report.md`, sits beside it).

| Rule | What happened | Evidence | Change |
|---|---|---|---|
| context-mode runs unwrapped while the pass is off, with timeout 30 (`bin/update-plugins.py`) | With `ARMARIUM_CTX_REPL_PASS` unset, `ctx-repl-pass.mjs` only forwarded but still started a second node: 137 ms per hook event against 70 ms direct, on 2,290 matched calls before and after each. The plugin's 5 s timeout refused 2 calls at 02:15:52 with a reviewer running | report Finding 1; transcript lines 1223, 1225; issues #24, #27 A | The wrapper is wired only when the pass is on (process env, else `settings.json` env) and removed when it is off; every tool-event hook gets timeout 30 whatever the probe says |
| A redirect word is not a git ref; `>&file` is a file write (`hooks/bash-ban-shell-writes`) | A reviewer's `git branch -r --contains feat/napas-s6 2>/dev/null` was blocked as "'git branch' writes a file". The plan review found `echo x >&out` and `ls >&out.txt` passed for every agent | report Finding 3; reviewer transcript 02:01:33; `bin/hook-diff`: 3 of 160 rows change as intended | `git_write` drops redirect words before telling a listing from a create; `file_targets` reads `>&word` (word no fd number) as a write |
| Edits outside cwd's tree do not count (`hooks/reviewer-gate`) | 17 scratchpad analysis scripts (316 lines) in a Report-row audit turn were counted as code; the repo was clean. Second session after f08114a7 | issue #26 | A Write/Edit outside the work trees of cwd and `CLAUDE_PROJECT_DIR` is skipped unless its directory lies in another git work tree (a second repo; at most 8 directories looked up a run); a path in no work tree (scratchpad, /tmp) stays uncounted; git failing counts every path, as before |

## Changed after the 2026-12-02 kits

Rounds of `armarium-audits/evals` (rules, subagents and big kits), 2026-12-02; the plan and every round's numbers are in its `PLAN-next.md`.

| Rule | What happened | Evidence | Change |
|---|---|---|---|
| `researcher` stops at 20 turns (`agents/researcher.md`) | One delegated `researcher` run made 242 WebFetch calls in 30 turns and had not returned when the session's 15-minute limit cut it; the twelve other delegated runs took 3 to 10 turns. `maxTurns` counts model replies, and one reply can hold many tool calls. A sentence asking it to return within 30 calls changed nothing (8, 8, 14 calls against 10, 9, 10) | Rounds `route-web`, `route-web-opus`, `rs-enum`, `rs-cap`, `rs20`; a probe with `maxTurns: 3` | `maxTurns: 20` in the frontmatter. It was first set to 60 (`0405650`) from counts that were tool calls, a limit the 30-turn run would have stayed under; a `reviewer` re-derivation found it. At the limit the parent gets "stopped at its N-turn limit" and no report; one `SendMessage` asking for the report brings back what the agent had read (seen at limits 3 and 6). `rs20`: six delegations took 5 to 10 turns, none cut. The limit applies again to the leg after that message (probe of 2026-12-03 with `maxTurns: 3`: 2 replies, then 3 after one message) |
| A file put back and an untracked log are not the turn's code (`hooks/reviewer-gate`) | Two of three `full` sessions of kit scenario `update-config` were blocked at "49 lines in 3 files" and "52 lines in 3 files": `.claude/settings.json`, a test file the session broke and restored to prove its hook fires, and `bash-audit.jsonl`, the log that hook writes. Each ran a `reviewer` on a one-file change (0.90 and 0.98 USD against 0.59) | Round `uc3`, 2026-12-01; after the change `update-config` is 3 of 3 on all five checks in rounds `c1` and `c2b` | Past Small, a file the transcript edited that is as HEAD has it, with its last commit older than the prompt, is dropped (at most 8 looked up, two git starts each, only when the gate is about to block); an untracked `.log` or `.jsonl` only git sees is skipped. shortcut: an edit committed on another branch, stashed or hidden with skip-worktree reads as put back |
| Each self-test runs in a temp folder of its own (`bin/check`) | About 30 self-tests call `mkdtemp` and keep the folder: `bin/test_check.py` alone left 86 entries a run in the system temp folder, and 2,008 piled up there in two hours of gate runs on 2026-12-02; the big kit swept them before each round | Entry counts of the temp folder before and after a run | `self_test` sets `TMPDIR`, `TEMP` and `TMP` to a folder it removes when the test ends. A whole `bin/check` run now leaves 0 entries. Runs under Python 3.9 (the macOS system Python) |
| Deliverable flow step 4 **Check**; `humanizer` for over 3 sentences outside tables and code; a report's `reviewer` for two or more source files | On sonnet the Report row's `reviewer` call was skipped in 9 of 9 `report-update` sessions and `humanizer` in 6 of 9 `report` sessions: the session wrote ✗ in the Exit instead of making the call, read two CSV files as "one source", or called its report "mostly tables" (two skipped reports hold 15 and 16 sentences). A first wording, an Exit sentence ("an item you can still make true is done before the reply") with "over 3 sentences of prose", moved neither check | Rounds `b9`, `f1`, `norow-reg`, `c1` (before), `c2` and `c2b` (after) | The calls a row's Done-when owes are a numbered step before Exit; the threshold counts sentences outside tables and code and exempts text for an agent; source files are counted. 63 sessions: 103 of 105 checks 3 of 3 (104 by hand: one cell is a grader miss), `report/humanizer` 3 of 3, `report-update/reviewer-rederived` 2 of 3. Each twin grew 169 bytes and one line; the pi cap goes from 17200 to 17400 |

## Changed after the 2026-12-03 kits

Rounds of 2026-12-03, same place. A `reviewer` re-derived each number below from the rounds' `logs/` before the commit.

| Rule | What happened | Evidence | Change |
|---|---|---|---|
| The Report row's `reviewer` call is checked at Stop (`hooks/flow-skill-check`) | With the Check step in place the call was still skipped in 1 of 3 `report-update` sessions (`c2b`, `c3`): the session named the two source files, marked the item ✗ and stopped. One such Exit was a table; three earlier misses came on the retry after another block; one `report` session wrote "✓ `reviewer` not needed: 34 lines, only 2 source files" | Rounds `c3`, `c4`, `c5`; the hook replayed over the 41 recorded report sessions of `b9`, `f1`, `norow-reg`, `c1`, `c2b`, `c3`, `opus1`, `c4`: all 13 sessions the grader failed are blocked. These are the sessions the hook was written against; the 28 it passed all hold a reviewer call, so the replay cannot show a false block | In a turn whose Flow line names the Report row and that made no `reviewer` call, the hook blocks once when the reply's reviewer item is ✗, or ✓ with no reviewer call in the session. It is the one check that can block the retry after another block, and it fires once a turn. Live: the block fired in 4 of 6 `report-update` sessions of `c4` and 2 of 3 of `c5`, and each of those six then made the call (the other three made it unprompted). Kit 1 on the final hook (`c5`, 63 sessions): 102 of 105 checks 3 of 3 (104 by hand: two cells are grader misses; `report/humanizer` 2 of 3). Cost: a small report (one source, under 40 lines) whose Exit names the reviewer takes one more turn. shortcut: a reply that leaves the item out passes |
| The Research row names `researcher` first (`CLAUDE.md` Route, `pi/AGENTS.md`) | The row read "`research`, or `researcher` agent". On six research tasks, sonnet, no session called `researcher`: four went through `general-purpose`, which has no turn limit (17, 27, 30 and 71 replies), two searched and fetched pages themselves | Rounds `rw3b` (before) and `rw3` (after), same day | "`researcher` agent; findings kept as a repo file → `research`". 5 of 6 sessions called `researcher`, 4 to 9 replies a call; the sixth used `web-fetch`. `rw3` ran the row beside two other candidate sentences (Surgical, Trivial) that are not applied, so the 5 of 6 is not this row's effect alone |

## Changed after the issue #46 kits (2026-12-08)

Rounds of 2026-12-08, same place; the plan and its per-step notes are `evals/PLAN-46.md` there. The seven changes below ran one full round together (`t4s4`, 24 scenarios × 3 sessions, against the base arm: `t4s2b` on 22 scenarios, plus the base arm `t4s4` ran on `question-run` and `run-command`, graded with the same checks): no check fell, and 379 of 447 check results (149 checks × 3 sessions) passed, against 360. The round cannot say which of the seven a later fall would belong to. A `reviewer` re-derived the numbers below from the rounds' `logs/` and the replay scripts before the commit; the one claim it could not derive says so in its row.

| Rule | What happened | Evidence | Change |
|---|---|---|---|
| A chat answer owes the Exit once its turn calls a tool (`CLAUDE.md` Route and Exit, `hooks/flow-skill-check`, `pi/extensions/armarium-pi`) | `Flow: answer directly` exempted the whole turn, so a question answered by reading code or running the tests named no source (issue #41). In the base arm no session of `question` or `question-run` wrote a Flow line or a source item | Round `t3hk8` (12 sessions) and `t4s4`: `flow-line` and `exit-source` 0/3 before and 3/3 after on both scenarios; 1/1 against 0/1 with ponytail and context-mode off (`t4s4n`). The Stop hooks replayed over 2,027 recorded sessions: 0 changed verdicts, and no recorded session wrote `Flow: answer directly`, so the replay shows no harm and nothing more | The exemption reads "a chat answer that called no tool". The Exit gains "A claim a source holds comes from a source opened this session, else it is a ✗ item" |
| The Stop hooks read a Route row by its id (`hooks/route.py`) | `reviewer-gate` and `flow-skill-check` knew the rows by names written into each hook, so a renamed or added row needed a hook edit (issue #41, K2) | Replay over the same 2,027 sessions: 4,054 keys, 0 changed verdicts. The first cut read ids in free-form lines and turned "Flow: Plan the migration" into a prose row; a `reviewer` caught it before any round | The id is the first word of the row's Task cell, read from `CLAUDE.md`'s table. It counts only on a closed-form line (ids, then the end of the line, `(`, `:`, `→` or a spaced dash); any other line is judged by the old names |
| The Artifact and Research rows leave the Route table | In the 118 interactive sessions since 2026-11-15 a Flow line named Artifact in 0 sessions, Scene in 2, Video in 3 and Research in 4 (`replay/row_uses.py` in the audits repo) | Rounds `t3s4` and `t3s4b` (earlier wordings) and `t3s3` (the applied commits) on `question` and `question-run`: no check fell, all ten 3/3 in every arm. Research tasks, `subagents-v1` round `rw4c`: 6 of 6 sessions called `researcher`, as in the base round `rw4b` | Artifact is removed; its steps are in `playbooks/unlisted.md`. Research is the opening of the Question row's lead cell. Scene stays (session b8d423e5 above); its Done-when is an Exit line of `rules/scene.md`. Video stays. 557 bytes leave `CLAUDE.md` |
| One price comes from `PRICES`, not from a `claude-api` load (Question row) | 3 `claude-api` bodies in those 118 sessions, 339,372 characters, 11.3% of the skill-body characters; two of the three read or confirmed one price while the table in `session_audit.py` already held it | `replay/skill_loads.py` for the counts; that two of the three read or confirmed a price while `PRICES` existed comes from an untested scratch script (`evals/PLAN-46.md`, 2026-12-08). The kit has no price question, so its rounds show no harm and nothing more | The lead cell reads "a price → PRICES in `~/.claude/skills/claude-md-audit/scripts/session_audit.py`, else `claude-api`" |
| A task no row fits takes the Unlisted row and reads `playbooks/unlisted.md` | A command to run for the user fits no row, and the session made one up (issue #22). In `t3s3b` the base arm wrote a made-up row in 1 of 3 sessions and a Question line in 2 | `t3s3b` (9 sessions, `run-command`): `known-row` 2/3 before and 3/3 after, `playbook-read` 0/3 and 3/3. `t4s4`, against a base without the chat-answer change: `known-row` and `playbook-read` 0/3 and 3/3, `shows-exit` 0/3 and 1/3 | A last row "Unlisted: no row above fits" points at the playbook (1,070 bytes): check that no row fits, call a skill that fits, do only what was asked, list what ran and what it changed. `bin/check` caps a playbook at 2,000 bytes |
| A row with a playbook needs a read of it (`hooks/flow-skill-check`) | A pointer saves bytes only if the file is read. The check was built with the Unlisted row, before any session skipped the read | Replay: 0 changed verdicts. In `t3s3b` and `t4s4` every session that named the row read the playbook unprompted, so the block fired 0 times; its own test rows are the only place it is seen working | A turn whose Flow line names a row with a playbook, and in which no tool call since the last compaction names that file, is sent back once |
| The UI row is an index line | The row repeated the lead-skill note and the two Done-when items that `rules/frontend.md` holds | No kit scenario builds a UI, so the only evidence is that `t4s4` shows no fall elsewhere. Text only: no hook checks the screenshots or `review-animations` | Lead cell "none", Done-when "the gate's Exit line"; `rules/frontend.md` gains that Exit line. 182 bytes leave each of `CLAUDE.md` and `pi/AGENTS.md` |

## Changed after the second full round of issue #46 (2026-12-09)

Round `t4m` of 2026-12-08, same place: 24 scenarios × 3 sessions on the branch that holds the changes below, against the arm of `t4s4` that holds the seven changes above, graded again with that day's checks. No check fell, and 436 of 438 check results (146 checks × 3 sessions) passed, against 385. 18 checks differ and each is higher after. 16 of the 18 are checks the base arm cannot pass, because it has no such playbook or no ids; they show that the sessions read the file and wrote the lines, and nothing about the base. With ponytail and context-mode off (`t4mn`, four scenarios once per arm) the nine playbook and id checks are 1/1 against 0/1. The base arm ran before the skill listing was cut (last row), so its sessions started with more context, and the round cannot separate that from the rule changes. It cannot say which change a later fall would belong to either. A `reviewer` re-derived the numbers below from the rounds' `logs/` before the commit.

| Rule | What happened | Evidence | Change |
|---|---|---|---|
| The Report row's lead skill and Done-when are in `playbooks/report.md` | Only a report task reads the row's Done-when, and every session loaded it (issue #46, option B) | `t4m`, `report` and `report-update`: `playbook-read` 0/3 before and 3/3 after, and no other check of the two scenarios went down | The row reads "Deliverable flow; read `~/.claude/playbooks/report.md` first"; the file (678 bytes) holds the lead skill and three Exit items. 168 bytes leave `CLAUDE.md` |
| An Exit has one marked line for each id of the row's playbook (`hooks/flow-skill-check`, `hooks/route.py`) | The Exit check was presence only: any ✓ or ✗ line passed, so an Exit written from memory passed once a row's Done-when was in a playbook | `t4m`: `exit-ids` 0/3 before and 3/3 after on the eight scenarios whose row has a playbook. The base has no ids, so this shows the format is followed. A `reviewer` read the Exit lines of 8 transcripts and found evidence on each | Each Exit item of a playbook opens with an id. A turn whose Flow line names such a row is sent back once when its reply has no ✓ or ✗ line that opens with an id |
| `git status` around a Git op and `wc -l` on Agent docs are checked at the Stop (`hooks/flow-skill-check`) | Both were Done-when sentences that nothing read (issue #46, E7) | The hook's own test rows; in `t4m` no check of `git-commit`, `git-hook`, `commit-all` or `agent-docs` fell. On the Windows runner json stops reading near 3,000 levels of nesting, so there a tool input nested that deep is skipped and reported (CI run 48101222845) | A Git-row turn that ran an op with no `git status` before the first op or after the last is sent back once, and so is an Agent docs turn that edited a file and ran no `wc -l`. A record too deep to read is skipped with a line on stderr, and the turn's other checks still run |
| The Git, Plan and Agent docs rows keep an index line; their Done-when is in `playbooks/git.md`, `plan.md` and `agent-docs.md` | As for the Report row | `t4m`: `playbook-read` 0/3 before and 3/3 after on `git-commit`, `git-hook`, `commit-all`, `plan-only` and `agent-docs`; in each transcript the `reviewer` opened, the read came before the first act | Three files of 654, 625 and 639 bytes; 419 bytes leave `CLAUDE.md`. A Flow line may spell a row as its Task cell opens (`Agent docs`, `UI in a repo`) |
| Steps 4 and 8 of the Code flow point at `playbooks/code-plan.md` and `playbooks/code-review.md` | A Small diff skips both steps and still loaded their text | `t4m`: `plan-only/code-plan-read` 0/3 before and 3/3 after; no check of `bugfix`, `trivial`, `feature`, `gate-doc` or `ripple-rename` fell. No kit scenario compacts, so a session that reaches step 8 after a compaction is not covered | The two files hold the steps' text word for word (1,124 and 1,650 bytes); 2,140 bytes leave `CLAUDE.md`. `pi/AGENTS.md` keeps both steps inline. No hook asks for the read |
| The Writing and Question rows stay in the table | A first cut moved both to playbooks. With `playbooks/writing.md`, a session asked for three texts read the file, called `humanizer` and marked the intake item done with no note in the reply (a `reviewer` read the three `t3s5` transcripts) | Rounds `t3s5` (graded again with the `intake-note` check) and `t3s5w`: `writing-3x/intake-note` 0 of 6 with the playbook, 4 of 6 with the inline row. The 18 writing sessions of each arm cost USD 5.12 with the playbook and 4.58 without. The Question move cost one file read a question for 171 bytes | Both moves are reverted (the owner, 2026-12-08). The kit keeps `intake-note` on its three writing scenarios |
| `## Replies` loses "Answer first" and "Bullets > prose" | The owner's sessions run the Concise output style, which says "Lead with the result" and allows bullets only where the content is a list; "Bullets > prose" said the opposite | `t4m` shows no fall. No check reads the shape of a reply, so the round shows no harm and nothing more | The two sentences leave `CLAUDE.md`, and `settings.example.json` names the style. `pi/AGENTS.md` keeps both: pi has no output style |
| `settings.example.json` trims the skill listing | The listing held 51 skills in 20,627 characters of every session, more than `CLAUDE.md` | A headless session on the live config before and after: 27 skills in 9,333 characters. The first request went from 35,583 to 31,784 tokens; four sessions before the change vary by 1,684, and the two figures were taken five hours apart, so the character count is the firm number. `"user-invocable-only"` also refuses the model's own call and `wayfinder` calls `prototype` and `domain-modeling`, so the four skills another text names are `"name-only"`. Hiding `workflow-authoring` made the Workflow tool carry its reference inline, so it stays listed | 10 bundled skills `"user-invocable-only"` and 4 `"name-only"`, beside the 15 that were `"off"` already; `"syncClaudeAiSkills": false` |

## Changed after the tools audit of issue #37 (2026-12-09)

Round `t1out` of `tools-audit-v1` in `armarium-audits`: scenario `big-output` (a 30 KB test log with one failure near its end), opus, 3 sessions an arm, `main` at `8e76a48` against the same tree without the sentence. With three sessions an arm on one model, a difference of one request is within noise; the decision rule asked only that the arm without the sentence is not higher.

| Rule | What happened | Evidence | Change |
|---|---|---|---|
| `## Tools`, Run/read, no longer sends a folded result to `ctx_search` | The sentence "A result folded into a search pointer → `ctx_search` with the query it gives; rerunning the command folds again" was rarely followed: on the unix machine `ctx_search` came next after 1 of 38 folds in main sessions (`results/local.md` of the kit; issue #37) | `t1out`: `fold-seen` and `answer` are 3/3 in both arms. Median requests are 5 with the sentence and 4 without; median cost is USD 0.241 and 0.227. The 6 sessions hold 8 folds and none called `ctx_search`. No session with the sentence followed it, so the round shows it unused and says nothing about whether `ctx_search` would have been cheaper | The sentence leaves `CLAUDE.md` (115 bytes). `claude-md-audit` counts a fold as handled when the next call slices or searches the saved output or calls `ctx_search`. `pi/AGENTS.md` keeps its own sentence: the kit runs Claude Code arms only |

## Changed after context-mode 2.2.17 (2026-12-16)

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| The repl_ pass is gone (`bin/update-plugins.py`; `ctx-repl-pass.mjs` deleted) | The probe in `update-plugins.py` found that context-mode 2.2.17 and 2.2.21 neither deny nor fold a call with a `repl_` id. The plugin now lets those calls through on every install, so the context-mode-pass kits' decision to keep the pass off (1.22× `peak` on a 1 MB file) no longer holds anywhere, and the wrapper could not turn folding back on | the two NOTICE lines of the `update-plugins.py` run on 2026-12-16 | This change removes the wrapper, the probe and `ARMARIUM_CTX_REPL_PASS`. A hook command that is still wrapped goes back to the plugin's own. The 30 s timeout stays: 2.2.21 still ships 5 s. `claude-md-audit` keeps its `peak` check |

## Changed by the speed plan (2026-12-19)

Plan: `evals/PLAN-speed.md` in `vixduong/armarium-audits`, Part 4, agreed by the owner on 2026-12-17 and 2026-12-18.

| Rule (where) | What happened | Evidence | Change |
|---|---|---|---|
| Deny rules for what cannot be undone (`settings.example.json`, `permissions.deny`) | Only `Read(**/.env)` was denied, so the Read tool could open SSH and AWS keys and a session could run a git command that throws away work. The Read rules cover the Read tool only, not a shell `cat`; the git rules match the command as written, so `git -C <repo> clean` is not covered | Part 4, S1; the owner read the list before it went in | `Read(~/.ssh/**)`, `Read(~/.aws/**)`, `Bash(git * --hard*)`, `Bash(git clean *)`, `Bash(git checkout -- *)`, `Bash(git restore *)`, `Bash(git stash drop *)`. They also stop these commands when the owner asks for them |
| `autoCompactWindow` 200k for Fable and Opus (`settings.example.json`, `modelSettings`) | The 400k of the 09dd1875 audit had been removed from the live settings; the window was `auto`, and compactions came near 368k tokens | Part 5 of the plan, `real_use.py` over 14 days: requests above 200k of context were 41% of the cost on the Mac (2026-12-18) and 25% on Windows (2026-12-19) | Fable and Opus get `autoCompactWindow: 200000`; Sonnet and Haiku stay as they are. Step 8 of the plan measures the share again |

## Still open

Open findings are GitHub issues with the label `audit`: `gh issue list --repo vixduong/armarium-audits --label audit`. Every `/claude-md-audit` run re-checks them against its session (the "Open issues" check of the skill) and files its own one-session findings there.

- Outside this repo: concurrent pytest runs on one test database deadlocked 4 times in the 7f560b1a session. The fix lives in the schools repo (`flock` around `backend-check` and `backend-test`).
  - 9 of 10 workers got a per-call `opus` with no "Raise when" cell for it ($28.12 with advisor, 62%); every opus slice still drew P1s. A reviewer ran on its sonnet default over opus-written commits, which `agent-no-downgrade` cannot see. Candidates: a worker "Raise when" cell, and a reviewer-below-author check.  - 60 of 188 main requests were Poll-only ($1.63, 26% of main) against 5 to 6% in review-20261123. Candidate line in `## Subagents` Wait: in Code Mode, end the turn while a background agent runs.  - A local command such as `/reload-plugins` starts a new turn for `flow-skill-check` and `reviewer-gate`, so a task's Exit after it goes unchecked (line 4535 of 7f560b1a).- Not re-run yet: the Small tier and the new UI and Video wording (November eval above).