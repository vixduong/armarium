# Scope: what may enter the rule set

Read this before you propose a Route row, a sentence in `CLAUDE.md`, a skill or a hook. A proposal that fails a line stays an issue in `vixduong/armarium-audits`.

1. A new Route row needs a kind of task that recurs (weekly is a first guess) and that no installed skill already carries.
2. A new sentence in `CLAUDE.md` replaces one. The byte cap (`SIZE_CAPS` in `bin/check`) enforces this only while it holds: a diff that shows why may raise it.
3. A lesson goes into a hook, a check or a script before it goes into text, in the order pstack's `/correct` uses.
4. A finding from one session is an audit issue until a second session or a kit shows it again. A rule with one session of evidence is a removal candidate after 5 later sections of `docs/rule-origins.md`; `claude-md-audit` already lists these (`claude/common/skills/claude-md-audit/SKILL.md`, "A removal candidate").

The bar changes only by an edit to this file that the owner approves.
