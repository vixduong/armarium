# Git: commit, push, merge, rebase, tag
Read after `Flow: Git`, before the first git command that changes anything. This file is the row's flow and Done-when.

1. `git status` first: it shows what the op would take with it.
2. Run only the op asked. Files outside the request (uncommitted or unrelated), a failing hook, an auth or remote error → stop and ask.
3. `git status` again, and show both.

**Exit**, one line per id, the id first, ✓ with its evidence or ✗ with the reason:
- `asked-op`: only the asked op ran, else ✗ with what stopped it
- `git-status`: `git status` before and after shown
- `staged`: nothing outside the request staged
