# Plan or spec only (someone else codes)
Read after `Flow: Plan`, before the first line of the plan file. The steps are Code flow steps 1, 3 and 4; this file is the row's Done-when.

The plan file replaces plan mode, where the harness has one.

**Exit**, one line per id, the id first, ✓ with its evidence or ✗ with the reason; an item whose condition does not hold is ✓ with what shows it:
- `plan-names`: plan names every file, the gate command, and independent acceptance checks
- `plan-reviewed`: risk area → `reviewer` ran on the plan; one-way door → `oracle` ran, or the approved doc that settles it is cited
