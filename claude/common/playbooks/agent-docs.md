# Agent docs: a rule file, skill, agent `.md`, prompt
Read after `Flow: Agent docs`, before the first edit. The steps are the Deliverable flow and the lead skill is the row's; this file is the row's Done-when.

Before the first edit: `wc -l` on each file you will change. The count is the baseline of `line-count`, and it cannot be taken afterwards.

**Exit**, one line per id, the id first, ✓ with its evidence or ✗ with the reason:
- `pointers`: every pointer target `ls`-verified
- `line-count`: `wc -l` no higher than before, or the growth and its reason stated
- `diff-removals`: `git diff` removes only lines you meant to remove
