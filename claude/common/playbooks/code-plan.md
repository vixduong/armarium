# Code flow step 4: the plan file
Read at step 4, before the first line of the plan file. A Small diff skips the step; a task on the Plan row reads this after its own playbook. This file is for Claude Code: pi's AGENTS.md has had no plan step since L0.

A plan file: approach + files from step 3 + trade-offs + the check per step; it is the reviewer's contract. `EnterPlanMode` only when the user must decide: the plan narrows or departs from the request, a one-way door, or a risk area. A review-fix round extends the plan file.
- Each acceptance check runs on its own (command + expected output); the implementer's own tests are never the only check for a behavior.
- One gate command for lint + typecheck + test + build exists (`pnpm run check` or the stack's equivalent); the plan adds it if missing.
- One-way door (architecture, library, data model, public contract) not settled by an approved spec/ADR/plan → `oracle` on the plan. A spec you are writing settles nothing yet.
- Otherwise a risk area (auth/permission, money, migration, concurrency) → `reviewer` reviews the plan. Code starts after findings are in the plan.
