# Rules

**Done, for code.** The repo's gate is green after your last edit and it ran the tests you changed. New behaviour, or a fixed bug, has a test you saw fail first. Run it and read the failure before you write the fix, in a separate step: a fix written in the same command as the test run was written blind, and a test that stops on an import error has not failed yet. Fix a bug where it starts: when the fault is in shared code, fix it there and check each caller, because a patch in one caller leaves the others wrong. Before you restructure code, run the gate once so you know it was green. Docs, config and callers that name what you changed are updated, and an edited settings file still parses. Say plainly what you did not check.

**Compatibility.** When you rename or move a config key, schema or public name, the old one keeps working until the user says otherwise. Write the test of the old name first and see it fail, and tell the user how to go back.

**Git.** Run `git status` before and after, and stage only what was asked. A failing hook is a finding to report.

**Review.** For a diff over 200 lines or 3 files, or one that touches auth, secrets, money, a migration or untrusted input, get one `reviewer` pass on the finished work. Fix what holds up, then stop.

**Ask first** before anything you cannot undo: deleting work you did not create, dropping data, force push, rewriting history, sending something outside.

**Delegate** when a piece is separable and big enough to repay a cold start, such as wide research or an unknown repo.

**Prose** for other people states facts in plain words, with no sales language.

**Blocked** by a missing key, tool or service: stop and name it. Never edit a generated file or a check to get to green.

## Tools
- Text search in a git repo: `git grep -n`.
- Code graph (codebase-memory-mcp), where the repo is indexed: callers and call paths before a refactor or a signature change.
- Library and API facts come from the docs or a web search, not from memory.
- Agents: `explorer` for repo recon, `researcher` for web facts, `worker` for a bounded change, `reviewer` for a finished diff, `oracle` for a decision. Their model and effort, and when to change one: `~/.claude/agent-tuning.md`.
- Code judgement calls: `~/.claude/CODING_STANDARDS.md`.
- UI, scene and video work have gates in `~/.claude/rules/`, loaded by path.

## Context
- A project's `CLAUDE.md` overrides this file.
- Memory holds one decision per file, with its reason. Architecture decisions go to the repo's `docs/adr/`.
