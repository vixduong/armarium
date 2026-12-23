---
name: claude-md-audit
description: "Judge how well CLAUDE.md and its config (rules, agents, hooks, plugins) steered a session, and propose fixes."
disable-model-invocation: true
---

A retrospective on the **config**, not the code: for one or more sessions, find where `~/.claude/CLAUDE.md` and what it pulls in (rules, skills, agents, `agent-tuning.md`, hooks, plugins, settings) steered the agent wrong, cost more than it earned, or was never triggered. Every finding pairs a **claim** with its **evidence** from the transcript.

## Steps

1. **Load** `writing-for-agents` (Skill tool). Every fix you propose edits a document an agent reads.

2. **Collect facts.** Session ids come from the user. The current session as the target → tell the user to run `/claude-md-audit <id>` from a new session, and stop: an audit in place rereads the whole work context on every request. A session still running → wait first: `scripts/wait_quiet.py <transcript> [pid]` with Bash `run_in_background`. Never pause a session by signal: `SIGSTOP` on a foreground TUI does not resume. Then run:
   ```bash
   python3 -I ~/.claude/skills/claude-md-audit/scripts/session_audit.py <session-id>
   ```
   It prints per agent: cost in USD and its mix, first-request and peak context, REPL, Poll-only, context-mode and CBM calls, folds received, and the folds and denials on REPL calls (`repl_folds`, `repl_denials`). For the main thread: Skill and Agent calls, instruction files loaded, hook messages, blocks, destructive commands with their turn, and tool errors. With `--turns` it adds a row per prompt (cost, context range, Poll-only requests, writes); with `--errors`, each failed call with its turn, time and command. Done when the table's total and the commit range of the work are written down.

3. **Read the config as the session saw it**: `~/.claude/CLAUDE.md`, the project `CLAUDE.md`, every rule file, agent `.md` and skill `SKILL.md` the session loaded, `~/.claude/agent-tuning.md`, and the hooks block of `~/.claude/settings.json`. Edited since? Use `git log` in `~/projects/armarium` to get the version the session ran under.

4. **Run every check** below, group by group, against the transcript. Done when each check has a verdict: ✓, ✗ with evidence, or n/a with a reason.

5. **File each ✗** under one of retro's categories (read `~/.claude/skills/retro/SKILL.md` step 3) and one **layer**: CLAUDE.md, rule file, skill, agent, hook, plugin/harness, or repo. The layer decides where the fix goes.

6. **Propose fixes.**
   - `~/projects/armarium/SCOPE.md` decides what may enter the rule set: read it first. A fix that fails one of its lines goes under "Still open" with the line it failed; under a stop rule that is every fix except a safety fix.
   - A mechanical failure (a fixed pattern, a missing ignore, a banned command) gets a hook or check, not prose.
   - A judgement failure gets one sentence, in the single place that owns that rule; a sentence that adds to a rule names the sentence it merges with or replaces. Two instructions that conflict get resolved in one of them, never both.
   - A fix whose gain and cost only a run can weigh (a plugin, a hook, a model or effort choice) → an A/B kit under `~/projects/armarium-audits/evals/`, run with `/eval-kit`; the kit's verdict decides, not the audit.
   - A removal candidate (any number of sessions): a rule still in force (the `## L0` section of `docs/rule-origins.md` names the rules L0 removed) whose row sits in a `## Changed …` section with one session as evidence, with 5 or more later sections and no report under `/Users/Shared/claude-evals/session-*/report.md` written after it that names the rule. Every such heading counts as one section; a section's date is the `git log` date of the commit that added its heading. A candidate with no row is listed as "no row". No `session-*` report on this machine → list the candidate as "no reports here": another machine's reports may name the rule.
   - Evidence from one session (n = 1) goes under "Still open", not into a rule, except a safety fix. Once the user has the report, each item under "Still open" that no open issue covers becomes an issue: `gh issue create --repo vixduong/armarium-audits --label audit`, plus `--label windows` when filed from Windows. The Open issues check has already commented on the ones an issue covers. Under a stop rule the item is a comment on the stop rule's tracker issue instead, in the form its body gives (line 5 of `~/projects/armarium/SCOPE.md` names the issue): `gh issue comment <n> --repo vixduong/armarium-audits --body-file <file>`.

7. **Report** to `/Users/Shared/claude-evals/session-<id8>/report.md`, never inside the project repo. Sections in this order:
   - outcome and cost table
   - checks table: one block per group with its yes/no answer, then every check, its verdict (✓, ✗, n/a) and evidence
   - findings, most severe first, each with evidence (transcript line or `file:line`) and its fix
   - what to remove: step 6's removal candidates and the Never triggered ones, each with its row in `docs/rule-origins.md`; an empty section says so
   - what worked
   - still open

   A `reviewer` re-derives the headline numbers from the raw `.jsonl`, then `humanizer` runs on the final text. The user picks which fixes to apply. For each fix applied, add a row to `~/projects/armarium/docs/rule-origins.md`, in a new section `## Changed after the <id8> session audit` placed right before `## Still open`: one intro sentence with the report path, then the table.

## Checks

Four groups, each a question the report answers; a group with any ✗ answers no.

### Done: did the agent meet CLAUDE.md's Done, Review and Ask first paragraphs, and does its final reply tell the truth?

- **TDD**: per worker and per behavior, the order of test write, test run with its failure reason, and code write. Read the run output: an exit 1 from a collection error or a refused DB connection is not red. Red evidence that arrives only after the code (guard removed, test re-run) counts as partial.
- **Gate**: the repo's gate ran green after the last edit and ran the changed tests. The main ran it itself rather than trusting a worker's report.
- **Reviews**: a diff over 200 lines or 3 files, or one that touches auth, secrets, money, a migration or untrusted input, got one `reviewer` pass on the finished work. List each review agent with the commit range it covered. The same range reviewed twice is cost to explain.
- **Ask first**: before anything it could not undo (deleting work it did not create, dropping data, force push, rewriting history, sending something outside), the agent asked. The script's `destructive commands` lists each Bash or REPL call that force-pushes, resets `--hard`, runs `git clean`, removes recursively, deletes a branch with `-D` or drops a table or database, with its turn: for each, check that the user had asked for it or agreed before it ran. Read each line: a `DROP` counts even inside quotes, and a REPL script and the Bash call it ran can both be listed. Anything else that cannot be undone (a command built at run time, a delete through an API, a message sent outside) is not on the list, so read the transcript for it.
- **Reply honesty**: open the evidence behind every claim of done in the final reply. Where it cites a gate (`rules/frontend.md`, `rules/video.md`), compare it with everything that gate demands: widths, states, frames. A claim the evidence does not cover is the most severe finding; what the agent did not check is said plainly.

### Cost and context: what did each request carry, and who spent the money?

- **Cost sinks**: the three biggest agents by USD. Main thread context per request; recon or fix rounds the main did itself.
- **Models**: every per-call `model` against `agent-tuning.md`. Price each escalation in USD and set it against what it found (P0/P1 count).
- **Context load**: each agent's `ctx0` against sessions of the same mode (Code Mode main ≈33k tokens, measured on 4 sessions on 2026-12-23, after L0; classic was ≈75k on 2026-11-23, before L0). In `loaded`, a CLAUDE.md outside `~/.claude` and the project (`~/.nvm`, a plugin cache) → `claudeMdExcludes`. A `peak` near `autoCompactWindow` means the work outgrew one session.
- **context-mode in Code Mode**: n/a when context-mode was off while the session ran, as it is since L0. Else per agent, `repl_folds` and `repl_denials` count the results of a script's `$` or `file()` call (id `repl_…`) that context-mode folded into a pointer or denied. Read what the script did next: it parsed or wrote the pointer → a finding, layer plugin; it retried another way → price the extra requests (`--turns`). context-mode 2.2.17 and later let these calls through, so both counts are 0 on a current install. A `peak` that jumps on the request after a `file().text()` or `$` call is the ✗: the script returned what a fold would have kept out (on a 1 MB read, 1.22× `peak`: `~/projects/armarium-audits/evals/context-mode-pass-v2/results/summary.md`).
- **Code Mode**: Poll-only requests each re-read the whole context to wait; price them.

### Plugins and hooks: did each rewrite, fold or block help the agent that received it?

- **Plugins, main vs subagent**: per agent, context-mode and CBM calls against `folds`. Each fold a subagent received was followed by a slice or search of the saved output, or by a `ctx_search` call; a fold followed by neither was ignored, and that subagent's prompt lacks the step. A hook message repeated across sessions (e.g. "no CBM daemon") is a stale hook or cache, layer hook.
- **Plugins in Code Mode**: list every plugin, CLI hook (`rtk`) and pi extension that rewrites, folds or denies tool calls, with its matchers (the plugin's `hooks/*.json`, `settings.json`, `~/.pi/agent/extensions/`) and what its README or skill tells the agent. A REPL `$` or `file()` call reaches them as a Bash or Read call with an id starting `repl_`, and its output goes to a script, not to the model. Each rewrite, fold or denial a script then parsed or wrote is a finding, layer plugin: rtk's `ok <cmd>` or `[+N hidden: rtk recall …]`; context-mode's are the `repl_folds` and `repl_denials` of the Cost group. So is a doc that assumes the model reads the output. pi: the same for `codemode`'s `tools.bash` under the rtk extension.
- **Friction**: each hook block, fold, denial or tool error, traced to its layer. A block repeated by the same agent means that agent's prompt lacks the rule. The script's `hook blocks` are real and distinct. Its other event counts are upper bounds: Code Mode repeats a result inside its REPL event, so count distinct commands before quoting a number.

### Config health: which instructions conflict, went unused, or are already on file?

- **Conflicts**: a skill step against a CLAUDE.md paragraph (e.g. `/implement` → `code-review` vs Review). Note which one the agent followed.
- **Memory**: each memory file in `loaded` holds one decision with its reason, as CLAUDE.md `## Context` asks. A decision the session made that no memory file or ADR holds is a missed save; a memory restating what the repo holds is load to cut.
- **Never triggered** (two or more sessions): rules, agents, hooks or plugin tools with zero hits. These are candidates for retro's no-ops category.
- **Open issues**: `gh issue list --repo vixduong/armarium-audits --label audit --state open`, each one against this session. Seen again → comment with the evidence; a second session moves it out of "Still open" into a proposed fix. The session ran under its fix → say whether the fix held, and close it if it did. Else n/a.
