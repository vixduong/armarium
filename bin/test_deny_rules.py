#!/usr/bin/env python3
"""The deny rules of both settings.example.json stop the git commands that throw away work, in the spellings sessions use:
plain, with git -C <repo>, and after the rtk rewrite (a PreToolUse hook's updatedInput is what Claude Code checks).
Matching follows the documented Bash rule shape: '*' matches any text; a rule whose only '*' is a trailing ' *' also matches the bare command."""
import json, os, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAD = ["git clean -fd", "git -C /r clean -fdx", "git reset --hard", "git -C /r reset --hard HEAD",
       "git checkout -- f", "git checkout .", "git checkout HEAD -- f", "git -C /r checkout .", "git checkout -f", "git checkout --force main",
       "git restore f", "git -C /r restore .", "git stash drop", "git -C /r stash drop stash@{1}", "git stash clear", "git -C /r stash clear",
       "git switch --discard-changes main", "git switch -f main", "git -C /r switch --force main",
       "git -C /r checkout -- f", "git -C /r checkout HEAD -- f", "git -C /r checkout -f", "git -C /r checkout --force main",
       "git -C /r switch --discard-changes main", "git -C /r switch -f main", "git -C /r stash drop"]
BAD += ["rtk " + c for c in BAD]
GOOD = ["git status", "git -C /r log --oneline", "git checkout -b feat", "git checkout main", "git stash list", "git stash", "git switch main", "rtk git status",
        "git -C /r commit -m 'chore: clean up x'", "git clean"]
# Known false blocks, kept visible: the verb word anywhere after -C matches, e.g. git -C /r commit -m "fix: restore x".
def rx(pat):
    r = re.escape(pat).replace(r"\*", ".*")
    if pat.endswith(" *") and pat.count("*") == 1: r = re.escape(pat[:-2]) + "( .*)?"
    return re.compile(r + r"\Z", re.S)
def denied(rules, tool, cmd):
    return any(rx(r[len(tool) + 1:-1]).match(cmd) for r in rules if r.startswith(tool + "(") and r.endswith(")"))
fails = 0
for f, tools in (("claude/unix/settings.example.json", ["Bash"]), ("claude/windows/settings.example.json", ["Bash", "PowerShell"])):
    rules = json.load(open(os.path.join(REPO, f), encoding="utf-8"))["permissions"]["deny"]
    for tool in tools:
        for c in BAD:
            if not denied(rules, tool, c): fails += 1; print("FAIL %s %s(%s) is not denied" % (f, tool, c))
        for c in GOOD:
            if denied(rules, tool, c): fails += 1; print("FAIL %s %s(%s) is denied" % (f, tool, c))
print("FAILS %d" % fails)
sys.exit(1 if fails else 0)
