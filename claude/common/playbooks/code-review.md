# Code flow step 8: review
Read at step 8, once step 7 is green. A Small diff skips the step. This file is for Claude Code: pi keeps the step in its AGENTS.md.

After 7 is green; each range reviewed once (a review `/implement` already ran counts; `/implement`'s closing `code-review` covers only commits no earlier review covered).
- Diff not Small → `reviewer` ← changed files + acceptance criteria (a plan or acceptance file another agent wrote counts as criteria). A spec or ticket a person wrote → `code-review` instead. Last open ticket of a spec → `code-review` on the whole spec range.
- Untrusted input or auth/secrets → also a security review, whatever the size: the cwd is the diff's repo and `git rev-parse origin/HEAD` succeeds → `security-review`; otherwise, or when it fails → a separate `reviewer` call with a security-only prompt on the same diff, never folded into the general review.
- Animation in the diff → also `review-animations`: UI per frontend gate step 6, rendered video per video gate step 5.
- Model: `reviewer` runs on opus at its default medium or the main session's effort, whichever is higher (main on high → `effort: "high"`); hard to undo (auth/permission, secrets, money, migration) → one level above that, whatever the size. A review that still missed a bug → one tier up per `~/.claude/agent-tuning.md`.
- Fix every P0/P1 → back to 7; a P0 was found → one P0-only re-check. Still P0 after 2 rounds → stop and report. A P0/P1 you cannot fix (it needs access, an environment or a decision you lack) stays ✗ in Exit, naming what it needs and from whom. P2 → list in the final reply.
