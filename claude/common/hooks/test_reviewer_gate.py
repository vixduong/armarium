"""Self-test for reviewer-gate: python3 -I ~/.claude/hooks/test_reviewer_gate.py"""
import json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timezone
os.environ.pop("GIT_INDEX_FILE", None)  # a path-limited `git commit` exports it to its pre-commit hook; the temp repos here need their own index
os.environ.pop("CLAUDE_PROJECT_DIR", None)  # set under Claude Code: the hook would also scan that repo; a case passes project= instead
sys.stdout.reconfigure(encoding="utf-8")

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reviewer-gate")  # the hook beside this test

def asst(*blocks): return {"type": "assistant", "message": {"role": "assistant", "content": list(blocks)}}
def text(t): return {"type": "text", "text": t}
def write(path, n): return {"type": "tool_use", "name": "Write", "input": {"file_path": path, "content": "\n".join("x" for _ in range(n))}}
def edit(path, old, new): return {"type": "tool_use", "name": "Edit", "input": {"file_path": path, "old_string": "\n".join("o" for _ in range(old)), "new_string": "\n".join("n" for _ in range(new))}}
def agent(t): return {"type": "tool_use", "name": "Agent", "input": {"subagent_type": t, "prompt": "review"}}
def skill(n): return {"type": "tool_use", "name": "Skill", "input": {"skill": n}}
def repl(code): return {"type": "tool_use", "name": "REPL", "input": {"code": code}}
def prompt(t, ts=None): return {"type": "user", "message": {"role": "user", "content": t}, **({"timestamp": ts} if ts else {})}
FLOW = text("Flow: UI page or component in a repo, Code flow + frontend gate")

def run(records, active=False, cwd=None, project=None):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
    f.write("\n".join(json.dumps(r) for r in records)); f.close()
    p = subprocess.run([sys.executable, HOOK], input=json.dumps({"transcript_path": f.name, "stop_hook_active": active, "cwd": cwd}),
                       capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, **({"CLAUDE_PROJECT_DIR": project} if project else {})))
    out = p.stdout.strip()
    return p.returncode, (json.loads(out) if out else {})

def blocked(r): return r[0] == 0 and r[1].get("decision") == "block"

CASES = [  # (name, records, active, expect_block)
    ("big write, no reviewer", [asst(FLOW, write("/r/index.html", 250)), asst(text("done"))], False, True),
    ("big write, reviewer after", [asst(FLOW, write("/r/index.html", 250)), asst(agent("reviewer")), asst(text("done"))], False, False),
    ("medium write is not Small: needs a review", [asst(FLOW, write("/r/index.html", 150)), asst(text("done"))], False, True),
    ("small write", [asst(FLOW, write("/r/index.html", 60)), asst(text("done"))], False, False),
    # issue #68: a Flow line inside a fenced example is not the turn's
    ("a fenced Flow line is no Flow line: no review owed", [asst(text("The form:\n```\nFlow: Code, Git (`tdd`)\n```"), write("/r/index.html", 250)), asst(text("done"))], False, False),
    ("a Flow line after a closed fence still owes the review", [asst(text("```\nexample\n```\nFlow: Code flow"), write("/r/index.html", 250)), asst(text("done"))], False, True),
    ("a ~~~ fence hides a Flow line too", [asst(text("~~~\nFlow: Code flow\n~~~"), write("/r/index.html", 250)), asst(text("done"))], False, False),
    ("3 files is not Small", [asst(FLOW, *(write("/r/f%d.js" % i, 5) for i in range(3))), asst(text("done"))], False, True),
    ("2 small files", [asst(FLOW, *(write("/r/f%d.js" % i, 5) for i in range(2))), asst(text("done"))], False, False),
    ("reviewer before the only edits does not count", [asst(FLOW, agent("reviewer")), asst(write("/r/index.html", 250)), asst(text("done"))], False, True),
    ("a fix after the review keeps the review", [asst(FLOW, write("/r/index.html", 250)), asst(agent("reviewer")), asst(write("/r/index.html", 5)), asst(text("done"))], False, False),
    ("edits add up past 200", [asst(FLOW, edit("/r/a.js", 60, 60), edit("/r/a.js", 50, 50)), asst(text("done"))], False, True),
    ("more than 3 files", [asst(FLOW, *(write("/r/f%d.js" % i, 5) for i in range(4))), asst(text("done"))], False, True),
    ("markdown only", [asst(FLOW, write("/r/REPORT.md", 400)), asst(text("done"))], False, False),
    ("no Flow line this turn", [asst(write("/r/index.html", 250)), asst(text("done"))], False, False),
    ("stop hook already active", [asst(FLOW, write("/r/index.html", 250))], True, False),
    ("reviewer launched from REPL code", [asst(FLOW, write("/r/index.html", 250)), asst(repl("await tools.Agent({subagent_type: 'reviewer', prompt: 'x'})")), asst(text("done"))], False, False),
    ("code-review skill counts", [asst(FLOW, write("/r/index.html", 250)), asst(skill("code-review")), asst(text("done"))], False, False),
    ("other agent type does not count", [asst(FLOW, write("/r/index.html", 250)), asst(agent("worker")), asst(text("done"))], False, True),
    ("reviewer of an earlier turn does not count", [asst(agent("reviewer")), prompt("next"), asst(FLOW, write("/r/index.html", 250)), asst(text("done"))], False, True),
    ("writes of an earlier turn do not count", [asst(FLOW, write("/r/index.html", 250)), prompt("next"), asst(FLOW), asst(text("done"))], False, False),
]

fails = 0
for name, records, active, expect in CASES:
    r = run(records, active)
    if r[0] != 0 or blocked(r) != expect:
        fails += 1; print("FAIL %s: exit=%s out=%s" % (name, r[0], r[1]))
r = run([asst(FLOW, write("/r/index.html", 250))])
if blocked(r) and "250" not in r[1].get("reason", ""):
    fails += 1; print("FAIL reason names the line count: %s" % r[1])
if blocked(r) and "index.html (250)" not in r[1].get("reason", ""):
    fails += 1; print("FAIL reason names each counted file with its lines (issue #51): %s" % r[1])
if blocked(r) and "review-animations" not in r[1].get("reason", ""):
    fails += 1; print("FAIL reason names review-animations for animated diffs: %s" % r[1])

# A Big code diff under prose rows only (Agent docs, Writing, ...) also needs the Code row, reviewer or not.
DOCFLOW = text("Flow: Agent docs → `writing-for-agents`")
r = run([asst(DOCFLOW, write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r) or "Code" not in r[1].get("reason", ""): fails += 1; print("FAIL prose row + big code needs the Code row: %s" % (r,))
if blocked(r) and "convert.py (250)" not in r[1].get("reason", ""): fails += 1; print("FAIL the Code-row reason names the files when it fires alone: %s" % (r,))
r = run([asst(DOCFLOW, write("/r/convert.py", 250)), asst(text("done"))])
if not blocked(r) or "reviewer" not in r[1].get("reason", "") or "Code row" not in r[1].get("reason", ""): fails += 1; print("FAIL no reviewer and no Code row: both reasons: %s" % (r,))
r = run([asst(DOCFLOW, text("Flow: Code flow (feature: `tdd`)"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL prose row beside a Code row: %s" % (r,))
r = run([asst(text("Flow: Agent docs (`writing-for-agents`) + Code flow (`tdd`)"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL prose and Code rows on one Flow line: %s" % (r,))
r = run([asst(text("Flow: Plan or spec only → Code flow steps 1, 3, 4"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r): fails += 1; print("FAIL the Plan row's 'Code flow steps' is not a Code row: %s" % (r,))
r = run([asst(text("Flow: Plan or spec only"), write("/r/spec.md", 900)), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL prose row, markdown only: %s" % (r,))
r = run([asst(DOCFLOW, write("/r/convert.py", 40)), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL prose row, small code: %s" % (r,))
# issue #41, K2: a Flow line may open with row ids, the first word of each Route row (`Flow: Writing, Code`); route.py reads them from CLAUDE.md's table.
r = run([asst(text("Flow: Plan"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r) or "Code" not in r[1].get("reason", ""): fails += 1; print("FAIL a prose row by its id + big code needs the Code row: %s" % (r,))
r = run([asst(text("Flow: Writing, Code (`tdd`)"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL a prose id and the Code id on one Flow line: %s" % (r,))
r = run([asst(text("Flow: Writing, code samples for the post"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r): fails += 1; print("FAIL a row word in lower case after the ids is free text: %s" % (r,))
r = run([asst(text("Flow: Git, Writing"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL the Git row is no prose row: %s" % (r,))
# ids only in the closed form: each id as the table spells it, then the end of the line or ( : → or a dash. Any other line is judged by the old row names.
r = run([asst(text("Flow: Plan the migration, then surgical-patch"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL a free-form line that opens with an id word is judged as before (no prose row named): %s" % (r,))
r = run([asst(text("Flow: Agent docs and UI"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r): fails += 1; print("FAIL a free-form prose line with an id word later is judged as before (prose only): %s" % (r,))
r = run([asst(text("Flow: Agent docs + UI"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])  # S6: a row spelled as its Task cell opens is the closed form
if blocked(r): fails += 1; print("FAIL a row by its label joined to the UI row names a code row: %s" % (r,))
r = run([asst(text("Flow: Agent docs (three lines) · Code (one script) · Git (commit)"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])  # each row with its detail in parentheses
if blocked(r): fails += 1; print("FAIL the Code row after a prose row's detail in parentheses is read: %s" % (r,))
# issue #68, option B: a row by its long name, as the Task cell of the Route table spells it, or the older `Code flow`
r = run([asst(text("Flow: Writing, Code flow (`tdd`)"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL the Code row by its long name `Code flow` names a code row: %s" % (r,))
r = run([asst(text("Flow: Report, analysis, Code flow (`tdd`)"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL a long name that holds a comma, then the Code row: %s" % (r,))
r = run([asst(text("Flow: Report, analysis, Writing, doc, message (the post)"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r): fails += 1; print("FAIL two long names with commas are two prose rows, no Code row: %s" % (r,))
r = run([asst(text("Flow: Writing, Code flow steps for the post"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r): fails += 1; print("FAIL a long name followed by free text is not the closed form: %s" % (r,))
r = run([asst(text("Flow: Question or research answered in chat"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])  # the old names missed this spelling
if not blocked(r): fails += 1; print("FAIL the chat row by its long name is no code row (prose only): %s" % (r,))
r = run([asst(text("Flow: Writing (no Code row here)"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r): fails += 1; print("FAIL a row id inside a detail is not a row (prose only): %s" % (r,))
r = run([asst(text("Flow: Writing (the post), Code samples later"), write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
if not blocked(r): fails += 1; print("FAIL free text after a detail and a separator is not a row (prose only): %s" % (r,))
with tempfile.TemporaryDirectory() as tree:  # a CLAUDE.md the hook cannot decode: no rows, the old names still judge, and the hook does not crash
    os.makedirs(os.path.join(tree, "hooks"))
    for name in ("reviewer-gate", "route.py", "path_only.py"): shutil.copy(os.path.join(os.path.dirname(HOOK), name), os.path.join(tree, "hooks", name))
    open(os.path.join(tree, "CLAUDE.md"), "wb").write(b"| Plan \xff | x | y | z |\n")
    real, HOOK = HOOK, os.path.join(tree, "hooks", "reviewer-gate")
    r = run([asst(DOCFLOW, write("/r/convert.py", 250)), asst(agent("reviewer")), asst(text("done"))])
    HOOK = real
    if not blocked(r): fails += 1; print("FAIL an undecodable CLAUDE.md leaves the old row names in charge: %s" % (r,))

# Writes the transcript cannot see (REPL write()/edit(), subagents, Bash) are counted from git: files changed since the turn's prompt.
def git(repo, *a): subprocess.run(["git", "-C", repo, *a], capture_output=True, check=True)
def lines_file(path, n): open(path, "w").write("\n".join("y" for _ in range(n)) + "\n")
T0 = "2026-01-01T00:00:00.000Z"  # the turn's prompt; files touched now are newer
LATER = "2090-01-01T00:00:00.000Z"  # a prompt after every commit and file of the temp repos
OLD = 1700000000  # 2023: an mtime before the prompt
with tempfile.TemporaryDirectory() as repo:
    git(repo, "init", "-q"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    NAMED = "app.js notes.md old.js shot.png link.js audit.jsonl run.log"  # the turn names these, so each filter below is what drops them
    REPL_TURN = [prompt("build it", T0), asst(FLOW, repl("await write('app.js', s) // %s" % NAMED)), asst(text("done"))]
    lines_file(os.path.join(repo, "app.js"), 250)
    r = run(REPL_TURN, cwd=repo)
    if blocked(r) != True: fails += 1; print("FAIL REPL write seen by git: %s" % (r,))
    if blocked(r) and "app.js (250)" not in r[1].get("reason", ""): fails += 1; print("FAIL a file only git sees is named in the reason (issue #51): %s" % (r,))
    lines_file(os.path.join(repo, "notes.md"), 400); os.remove(os.path.join(repo, "app.js"))
    r = run(REPL_TURN, cwd=repo)
    if blocked(r): fails += 1; print("FAIL markdown seen by git does not count: %s" % (r,))
    lines_file(os.path.join(repo, "old.js"), 250); os.utime(os.path.join(repo, "old.js"), (OLD, OLD))
    r = run(REPL_TURN, cwd=repo)
    if blocked(r): fails += 1; print("FAIL file dirty from before the turn does not count: %s" % (r,))
    # a file changed during the turn that no tool input of the turn names: another session in the same work tree
    lines_file(os.path.join(repo, "other.js"), 250)
    r = run(REPL_TURN, cwd=repo)
    if blocked(r): fails += 1; print("FAIL a file no tool input of the turn names is another session's: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, repl("await $`sed -i s/a/b/ other.js`")), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a file a REPL or shell command names is the turn's: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, agent("worker")), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a writing subagent may have changed any file: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, repl("await tools.Agent({subagent_type: 'worker', prompt: 'p'})")), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a writing subagent launched from a REPL may have changed any file: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, agent("explorer")), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL a read-only subagent changes no file: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, repl("for (const f of files) await edit(f, a, b)")), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a REPL edit of a path held in a variable may be any file: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, {"type": "tool_use", "name": "Bash", "input": {"command": "sed -i s/a/b/ src/*.js"}}), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL an in-place shell edit over a glob may be any file: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, repl("await tools.Agent({prompt: 'fix'}); await tools.Agent({subagent_type: 'explorer', prompt: 'r'})")), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL an untyped agent beside a typed explorer can write: %s" % (r,))
    # review of the option 2 landing: commands that write files they never name
    for cmd in ("cd src\nsed -i 's/a/b/' *.js", "sed -Ei s/a/b/ src/*.js", "sed --in-place s/a/b/ src/*.js", "perl -p -i -e s/a/b/ src/*.js",
                "git checkout HEAD~1 -- src/", "prettier -w src", "ruff check --fix .", "patch -p1 < x.diff", "cp -r tpl/ src/"):
        r = run([prompt("go", T0), asst(FLOW, {"type": "tool_use", "name": "Bash", "input": {"command": cmd}}), asst(text("done"))], cwd=repo)
        if not blocked(r): fails += 1; print("FAIL a shell command that writes unnamed files (%r) may be any file: %s" % (cmd, r))
    for code in ("for (const f of fs) await write(`src/${f}.ts`, s)", "await tools.Write({file_path: p, content: s})", "await tools.Edit({file_path: p, old_string: a, new_string: b})"):
        r = run([prompt("go", T0), asst(FLOW, repl(code)), asst(text("done"))], cwd=repo)
        if not blocked(r): fails += 1; print("FAIL a REPL write to a computed path (%r) may be any file: %s" % (code, r))
    r = run([prompt("go", T0), asst(FLOW, {"type": "tool_use", "name": "SendMessage", "input": {"to": "a1", "message": "fix the test"}}), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a message that resumes an agent may have changed any file: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, {"type": "tool_use", "name": "Agent", "input": {"subagent_type": ["worker"], "prompt": "p"}}), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL an agent with an odd subagent_type counts as a writer: %s" % (r,))
    for code in ('await tools.Agent({subagent_type: "explorer", prompt: "r"})', "process.stdout.write('x')"):
        r = run([prompt("go", T0), asst(FLOW, repl(code)), asst(text("done"))], cwd=repo)
        if blocked(r): fails += 1; print("FAIL %r writes no file: %s" % (code, r))
    r = run([prompt("old", T0), asst(FLOW, agent("worker")), asst(text("done")), prompt("go", T0), asst(FLOW), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL a worker of an earlier turn does not make this turn a writer: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, {"type": "tool_use", "name": "NotebookEdit", "input": {"notebook_path": os.path.join(repo, "other.js")}}), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a path in any input field names the file: %s" % (r,))
    os.remove(os.path.join(repo, "other.js"))
    lines_file(os.path.join(repo, "w.js"), 60)
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(repo, "w.js"), 60)), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL a Write git also sees is counted once (60, not 120): %s" % (r,))
    os.remove(os.path.join(repo, "w.js")); os.remove(os.path.join(repo, "old.js"))
    os.makedirs(os.path.join(repo, "src")); lines_file(os.path.join(repo, "src", "a.js"), 60)
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(repo, "src", "a.js"), 60)), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL file in a subdirectory counted once: %s" % (r,))
    open(os.path.join(repo, "shot.png"), "wb").write(b"\x89PNG\0" + b"\n" * 300)
    r = run(REPL_TURN, cwd=repo)
    if blocked(r): fails += 1; print("FAIL untracked binary does not count: %s" % (r,))
    os.remove(os.path.join(repo, "shot.png"))
    outside = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False); outside.write("z\n" * 300); outside.close()
    try:
        os.symlink(outside.name, os.path.join(repo, "link.js"))
    except OSError as e:
        if getattr(e, "winerror", None) != 1314: raise
        print("skip untracked symlink: Windows allows symlinks only with Developer Mode or elevated")
    else:
        r = run(REPL_TURN, cwd=repo)
        if blocked(r): fails += 1; print("FAIL untracked symlink is not followed: %s" % (r,))
        os.remove(os.path.join(repo, "link.js"))
    os.remove(outside.name)
    lines_file(os.path.join(repo, "t.js"), 10); git(repo, "add", "t.js")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "t")
    lines_file(os.path.join(repo, "t.js"), 230)
    r = run([prompt("go", T0), asst(FLOW, repl("await write('t.js', s)")), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL tracked file edited this turn counts via numstat: %s" % (r,))
    # a review that ran before any file changed (a plan review) is not the review of this diff
    early = dict(asst(agent("reviewer")), timestamp="2026-01-01T00:00:01.000Z")
    r = run([prompt("go", T0), asst(FLOW), early, asst(repl("await write('t.js', s)")), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL edits the transcript cannot see leave the order unknown, so the review counts: %s" % (r,))
    # a worker changed t.js (seen only by git), the reviewer ran, then the main agent fixed one line with Edit: reviewed
    r = run([prompt("go", T0), asst(FLOW), asst(agent("reviewer")), asst(edit(os.path.join(repo, "t.js"), 1, 1)), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL a fix after the review of a git-seen change keeps the review: %s" % (r,))
    lines_file(os.path.join(repo, "u.js"), 5)
    r = run([prompt("go", T0), asst(FLOW), asst(agent("reviewer")), asst(edit(os.path.join(repo, "t.js"), 1, 1)), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL another file only git sees: order unknown, review counts: %s" % (r,))
# A tracked file the turn edited and put back (broken to prove a hook fires, then restored) is no diff; one it committed is.
with tempfile.TemporaryDirectory() as repo:
    k = os.path.join(repo, "k.js")
    git(repo, "init", "-q"); lines_file(k, 10); git(repo, "add", "k.js")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "base")
    BACK = [asst(FLOW, edit(k, 60, 60), edit(k, 60, 60)), asst(text("done"))]
    r = run([prompt("go", LATER)] + BACK, cwd=repo)
    if blocked(r): fails += 1; print("FAIL a file edited and restored to HEAD does not count: %s" % (r,))
    r = run([prompt("go", T0)] + BACK, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a file edited and committed in the turn counts: %s" % (r,))
    ct = int(subprocess.run(["git", "-C", repo, "log", "-1", "--format=%ct"], capture_output=True, text=True).stdout)
    same = datetime.fromtimestamp(ct + 0.7, timezone.utc).isoformat().replace("+00:00", "Z")  # %ct drops the fraction: the commit may be 0.2 s after this prompt
    r = run([prompt("go", same)] + BACK, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a commit in the prompt's own second counts as made in the turn: %s" % (r,))
    lines_file(k, 12)
    r = run([prompt("go", LATER)] + BACK, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a file still changed counts at its transcript figure: %s" % (r,))
    git(repo, "checkout", "-q", "--", "k.js")
    # an untracked log some hook wrote is data; the same file written by the turn is the turn's
    lines_file(os.path.join(repo, "audit.jsonl"), 300); lines_file(os.path.join(repo, "run.log"), 300)
    r = run(REPL_TURN, cwd=repo)
    if blocked(r): fails += 1; print("FAIL untracked .jsonl and .log files are data, not code: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(repo, "audit.jsonl"), 300)), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a .jsonl the turn wrote counts: %s" % (r,))
# Step 8: a security-only reviewer stands in for `security-review` only when origin/HEAD does not resolve in the cwd.
def sec_agent(): return {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "reviewer", "prompt": "SECURITY-ONLY review of the diff"}}
SEC_REPL = repl("await tools.Agent({subagent_type: 'reviewer', prompt: 'SECURITY-ONLY review of x.diff: authorization, IDOR'})")
def general(p): return {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "reviewer", "prompt": p}}
with tempfile.TemporaryDirectory() as remote, tempfile.TemporaryDirectory() as plain, tempfile.TemporaryDirectory() as synced:
    def commit(repo, m): git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", m)
    for repo in (remote, plain, synced):
        git(repo, "init", "-q"); commit(repo, "base")
    for repo in (remote, synced):
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD"); git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    commit(remote, "work")  # remote is one commit ahead of origin/HEAD: the skill has a diff to read; synced has none
    SEC_CASES = [  # (name, records, cwd, active, expect_block)
        ("security-only reviewer although origin/HEAD resolves", [asst(sec_agent()), asst(text("done"))], remote, False, True),
        ("security-only reviewer from REPL code", [asst(SEC_REPL), asst(text("done"))], remote, False, True),
        ("security-only reviewer, no origin/HEAD", [asst(sec_agent()), asst(text("done"))], plain, False, False),
        ("security-review skill also called", [asst(sec_agent(), skill("security-review")), asst(text("done"))], remote, False, False),
        ("security-review called from REPL code", [asst(sec_agent(), repl("await tools.Skill({skill: 'security-review'})")), asst(text("done"))], remote, False, False),
        ("general reviewer only", [asst(agent("reviewer")), asst(text("done"))], remote, False, False),
        ("general reviewer prompt mentions a security review", [asst(general("Review x.diff; a separate security review follows")), asst(text("done"))], remote, False, False),
        ("general reviewer from REPL mentions a security review", [asst(repl("await tools.Agent({subagent_type: 'reviewer', prompt: 'no security review needed'})")), asst(text("done"))], remote, False, False),
        ("stop hook already active", [asst(sec_agent())], remote, True, False),
        ("security reviewer of an earlier turn", [asst(sec_agent()), prompt("next"), asst(text("done"))], remote, False, False),
        # the skill reads cwd's branch against origin/HEAD: with nothing ahead and a clean tree the diff is in another repo
        ("a later turn reviews work committed earlier", [prompt("go", LATER), asst(sec_agent()), asst(text("done"))], remote, False, True),
        ("cwd is level with origin/HEAD and clean", [asst(sec_agent()), asst(text("done"))], synced, False, False),
    ]
    for name, records, cwd, active, expect in SEC_CASES:
        r = run(records, active, cwd=cwd)
        if r[0] != 0 or blocked(r) != expect:
            fails += 1; print("FAIL %s: exit=%s out=%s" % (name, r[0], r[1]))
        elif expect and "`security-review`" not in r[1].get("reason", ""):
            fails += 1; print("FAIL %s: reason should name security-review: %s" % (name, r[1]))
    lines_file(os.path.join(synced, "new.js"), 5)
    r = run([asst(sec_agent()), asst(text("done"))], cwd=synced)
    if not blocked(r): fails += 1; print("FAIL cwd level with origin/HEAD but with an uncommitted file: %s" % (r,))
LIST_PROMPT = {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "next"}, {"type": "image", "source": {}}]}}
r = run([asst(FLOW, write("/r/index.html", 250)), LIST_PROMPT, asst(FLOW), asst(text("done"))])
if blocked(r): fails += 1; print("FAIL a prompt with an image starts a new turn: %s" % (r,))
# Issue #26: a Write or Edit outside cwd's repo (the session scratchpad, /tmp) is not this turn's code.
REPORT = text("Flow: Report (hook audit) → Deliverable flow")
with tempfile.TemporaryDirectory() as base:
    repo, scratch, sibling, plain, other = (os.path.join(base, n) for n in ("armarium", "scratchpad", "armarium-pi", "plain", "other"))
    for d in (repo, scratch, sibling, plain, other, os.path.join(repo, "sub")): os.makedirs(d)  # sibling stays a plain dir: its row tests the name-prefix match
    git(other, "init", "-q")  # a second repo beside cwd's
    git(repo, "init", "-q"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    scripts = [write(os.path.join(scratch, "s%d.py" % i), 40) for i in range(3)]
    r = run([prompt("audit", T0), asst(REPORT, *scripts), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL #26 scratchpad scripts under a prose row, no reviewer: %s" % (r,))
    lines_file(os.path.join(repo, "x.py"), 100)
    r = run([prompt("audit", T0), asst(REPORT, *scripts, write(os.path.join(repo, "x.py"), 100)), asst(text("done"))], cwd=repo)
    if not blocked(r) or "Code row" not in r[1].get("reason", ""): fails += 1; print("FAIL #26 code in the repo still counts: %s" % (r,))
    os.remove(os.path.join(repo, "x.py"))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(sibling, "a.js"), 250)), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL a sibling dir whose name starts with the repo's is outside it: %s" % (r,))
    # a second repo: code written there counts, as long as the file's directory lies in some work tree
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(other, "a.js"), 250)), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #26 a Write in a second git repo counts: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(other, "new", "deep", "a.js"), 250)), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #26 a Write in a not yet created directory of a second repo counts: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(other, "a.js"), 250)), asst(agent("reviewer")), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL #26 a second repo's Write is reviewed: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(plain, "a.js"), 250)), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL #26 a Write in a plain directory outside the repo stays uncounted: %s" % (r,))
    plains = [os.path.join(scratch, "d%d" % i) for i in range(8)]
    for d in plains: os.makedirs(d)
    r = run([prompt("go", T0), asst(FLOW, *(write(os.path.join(d, "a.js"), 5) for d in plains), write(os.path.join(other, "a.js"), 250)), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL #26 the ninth directory outside the roots is not looked up: %s" % (r,))
    # only the judged turn's paths are looked up: eight scratch directories of an earlier turn do not use up the cap
    r = run([prompt("old", T0), asst(FLOW, *(write(os.path.join(d, "a.js"), 5) for d in plains)), prompt("go", T0),
             asst(FLOW, write(os.path.join(other, "a.js"), 250)), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #26 directories of an earlier turn do not count against the cap: %s" % (r,))
    # an outside Write that turns out to be in a repo is an edit before a later review, an inside one is the same
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(other, "a.js"), 250)), asst(agent("reviewer")), asst(text("done"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL #26 second repo Write then review: reviewed: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, agent("reviewer")), asst(write(os.path.join(other, "a.js"), 250)), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #26 a review before the only second repo Write does not count: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(plain, "a.js"), 250), agent("reviewer"), write(os.path.join(other, "a.js"), 250)), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #26 a review after a plain-dir Write only, before the repo Write, does not count: %s" % (r,))
    try:
        os.symlink(other, os.path.join(scratch, "hooks"))
    except OSError as e:
        if getattr(e, "winerror", None) != 1314: raise
        print("skip symlink into a repo: Windows allows symlinks only with Developer Mode or elevated")
    else:
        r = run([prompt("go", T0), asst(FLOW, write(os.path.join(scratch, "hooks", "h.py"), 250)), asst(text("done"))], cwd=repo)
        if not blocked(r): fails += 1; print("FAIL #26 a Write through a symlink into a repo counts: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(repo, "a.js"), 250)), asst(text("done"))], cwd=os.path.join(repo, "sub"))
    if not blocked(r): fails += 1; print("FAIL cwd in a subdirectory: the whole repo counts: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write("rel.js", 250)), asst(text("done"))], cwd=repo)
    if not blocked(r): fails += 1; print("FAIL a relative path resolves against cwd: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(scratch, "a.js"), 250)), asst(text("done"))], cwd=plain)
    if blocked(r): fails += 1; print("FAIL cwd that is no repo: a path outside it is skipped: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(plain, "a.js"), 250)), asst(text("done"))], cwd=plain)
    if not blocked(r): fails += 1; print("FAIL cwd that is no repo: a path inside it counts: %s" % (r,))
    # cwd drifted out of the project (cd into the scratchpad): the project's repo, from CLAUDE_PROJECT_DIR, is still the turn's code
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(repo, "a.js"), 250)), asst(text("done"))], cwd=scratch, project=repo)
    if not blocked(r): fails += 1; print("FAIL cwd outside the project: a Write in the project's repo counts: %s" % (r,))
    r = run([prompt("go", T0), asst(FLOW, write(os.path.join(scratch, "a.js"), 250)), asst(text("done"))], cwd=scratch, project=repo)
    if blocked(r): fails += 1; print("FAIL cwd outside the project: a Write in the scratchpad cwd is not code (#26): %s" % (r,))
    lines_file(os.path.join(repo, "g.js"), 250)
    r = run([prompt("go", T0), asst(FLOW, repl("await write('g.js', s)")), asst(text("done"))], cwd=scratch, project=repo)
    if not blocked(r): fails += 1; print("FAIL cwd outside the project: git of the project's repo still counts: %s" % (r,))
    os.remove(os.path.join(repo, "g.js"))
r = run(REPL_TURN, cwd="/nonexistent-dir")
if blocked(r) or r[0] != 0: fails += 1; print("FAIL cwd that is not a repo: %s" % (r,))
# Windows starts a bare program name from the cwd (the user's project) before PATH; PATH=. gives the same lookup here.
if os.name != "nt":
    for name, records in (("change count", REPL_TURN), ("origin/HEAD check", [prompt("go", T0), asst(sec_agent()), asst(text("done"))])):
        with tempfile.TemporaryDirectory() as proj:
            with open(os.path.join(proj, "git"), "w") as f: f.write("#!/bin/sh\n: > ran\n")
            os.chmod(os.path.join(proj, "git"), 0o755)
            t = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
            t.write("\n".join(json.dumps(x) for x in records)); t.close()
            subprocess.run([sys.executable, HOOK], input=json.dumps({"transcript_path": t.name, "cwd": proj}), capture_output=True,
                           text=True, cwd=proj, env=dict(os.environ, PATH="."))
            if os.path.exists(os.path.join(proj, "ran")): fails += 1; print("FAIL %s ran a git from the cwd" % name)
p = subprocess.run([sys.executable, HOOK], input=json.dumps({"transcript_path": "/no/such/file.jsonl"}), capture_output=True, text=True, encoding="utf-8")
if p.returncode != 0 or "reviewer-gate" not in p.stderr: fails += 1; print("FAIL a skipped check should leave a stderr line: %s %s" % (p.returncode, p.stderr[:80]))
# A line that is JSON but no object (a list, a string, a number, null) is skipped, and the turn's edits are still counted
r = run([asst(FLOW, write("/r/index.html", 250)), [1, 2], "x", 3, None, asst(text("done"))])
if not blocked(r): fails += 1; print("FAIL a JSON line that is no object ends the hook", str(r)[:200])
# Issue #60: a Write over an existing file counts the lines its result's patch changed, not the whole file.
def wrote(tid, path, n, changed=None, kind="update"):
    """A Write of n lines and its result: an update whose patch changes `changed` lines (None: no patch), a create, or an error."""
    half = (changed or 0) // 2
    patch = [{"oldStart": 1, "oldLines": half + 1, "newStart": 1, "newLines": (changed or 0) - half + 1,
              "lines": [" same"] + ["-old"] * half + ["+new"] * ((changed or 0) - half)}] if changed else []
    res = "Error: the file changed since it was read" if kind == "error" else {"type": kind, "filePath": path, "content": "", "structuredPatch": patch}
    block = {"type": "tool_result", "tool_use_id": tid, "content": "ok", **({"is_error": True} if kind == "error" else {})}
    return [asst(FLOW, dict(write(path, n), id=tid)), {"type": "user", "message": {"role": "user", "content": [block]}, "toolUseResult": res}]
DONE = [asst(text("done"))]
r = run(wrote("t1", "/r/big.py", 500, 6) + DONE)
if blocked(r) or r[0] != 0: fails += 1; print("FAIL #60 a 6-line change written as a 500-line file is Small: %s" % (r,))
r = run(wrote("t1", "/r/big.py", 500, 200) + DONE)
if not blocked(r) or "200 lines" not in r[1].get("reason", ""): fails += 1; print("FAIL #60 a 200-line patch counts 200, not the file's 500: %s" % (r,))
r = run(wrote("repl_1", "/r/a_test.py", 539, 20) + wrote("repl_2", "/r/b_test.py", 318, 12) + DONE)
if blocked(r) or r[0] != 0: fails += 1; print("FAIL #60 two test files rewritten from a REPL with 32 changed lines are Small: %s" % (r,))
for label, recs in (("an update with no patch", wrote("t1", "/r/big.py", 500)), ("a create", wrote("t1", "/r/big.py", 500, kind="create")),
                    ("a Write that failed", wrote("t1", "/r/big.py", 500, kind="error"))):
    r = run(recs + DONE)
    if not blocked(r) or "500 lines" not in r[1].get("reason", ""): fails += 1; print("FAIL #60 %s counts the whole content: %s" % (label, r))
w = wrote("t9", "/r/big.py", 500, 6)  # a result that arrives after the next prompt belongs to no Write of the new turn
r = run([w[0], prompt("next"), w[1], asst(FLOW, write("/r/index.html", 250))] + DONE)
if not blocked(r) or "250 lines" not in r[1].get("reason", ""): fails += 1; print("FAIL #60 a late result leaves the new turn's count alone: %s" % (r,))
a, b2 = wrote("t1", "/r/a.py", 500, 2), wrote("t2", "/r/b.py", 500, 2)  # one patch cannot say which of two results it belongs to
both = dict(a[1], message={"role": "user", "content": a[1]["message"]["content"] + b2[1]["message"]["content"]})
r = run([a[0], b2[0], both] + DONE)
if not blocked(r) or "1000 lines" not in r[1].get("reason", ""): fails += 1; print("FAIL #60 an entry with two results keeps both whole counts: %s" % (r,))
bad = wrote("t1", "/r/big.py", 500, 6); bad[1]["toolUseResult"]["structuredPatch"] = [{"lines": 5}, "x", {"lines": None}]
r = run(bad + DONE)
if not blocked(r) or "500 lines" not in r[1].get("reason", ""): fails += 1; print("FAIL #60 a patch the hook cannot read counts the whole content: %s" % (r,))
r = run([asst(FLOW, dict(edit("/r/a.js", 60, 60), id="e1")), {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "e1", "content": "ok"}]},
         "toolUseResult": {"type": "update", "structuredPatch": [{"lines": ["+x"]}]}}] + DONE)
if not blocked(r) or "120 lines" not in r[1].get("reason", ""): fails += 1; print("FAIL #60 an Edit keeps its own count whatever its result holds: %s" % (r,))
with tempfile.TemporaryDirectory() as base:  # a second repo's Write is added up after the loop: the patch counts there too
    repo, other = os.path.join(base, "a"), os.path.join(base, "b")
    for d in (repo, other): os.makedirs(d); git(d, "init", "-q")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    r = run([prompt("go", T0)] + wrote("t1", os.path.join(other, "a.js"), 500, 6) + DONE, cwd=repo)
    if blocked(r) or r[0] != 0: fails += 1; print("FAIL #60 a small patch in a second repo is Small: %s" % (r,))
    r = run([prompt("go", T0)] + wrote("t1", os.path.join(other, "a.js"), 500, 200) + DONE, cwd=repo)
    if not blocked(r) or "200 lines" not in r[1].get("reason", ""): fails += 1; print("FAIL #60 a 200-line patch in a second repo counts 200: %s" % (r,))
with tempfile.TemporaryDirectory() as repo:  # armarium-audits #70: a temp file the turn wrote and deleted again is not its code
    repo = os.path.realpath(repo)
    git(repo, "init", "-q"); os.makedirs(os.path.join(repo, "src")); os.makedirs(os.path.join(repo, "tmp"))
    for f in ("old.py", "keep.py"): lines_file(os.path.join(repo, "src", f), 3)
    open(os.path.join(repo, ".gitignore"), "w").write("tmp/\n")
    git(repo, "add", "-A"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "base")
    tmp = os.path.join(repo, "tmp", "copy.sql")
    def sh(cmd): return {"type": "tool_use", "name": "Bash", "input": {"command": cmd}}
    r = run([asst(FLOW, write(tmp, 250)), asst(repl("await $`psql -f tmp/copy.sql && rm -f tmp/copy.sql`"))] + DONE, cwd=repo)
    if blocked(r) or r[0] != 0: fails += 1; print("FAIL #70 a file written, then removed by an rm that names it, is not counted: %s" % (r,))
    r = run([asst(FLOW, write(tmp, 250)), asst(sh("psql -f tmp/copy.sql\nrm -f tmp/copy.sql"))] + DONE, cwd=repo)
    if blocked(r) or r[0] != 0: fails += 1; print("FAIL #70 an rm at the start of a later line of the command counts as the delete: %s" % (r,))
    r = run([asst(FLOW, write(tmp, 250)), asst(sh("psql -f tmp/copy.sql"))] + DONE, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #70 a missing file no command of the turn deletes still counts: %s" % (r,))
    r = run([asst(FLOW, write(tmp, 250)), asst(sh("format tmp/copy.sql"))] + DONE, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #70 a verb inside a longer word (format) is no delete: %s" % (r,))
    git(repo, "rm", "-q", "src/old.py")
    r = run([asst(FLOW, edit(os.path.join(repo, "src", "old.py"), 60, 60)), asst(sh("git rm -q src/old.py"))] + DONE, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #70 a tracked file edited, then removed with git rm, is a deletion and counts: %s" % (r,))
    lines_file(os.path.join(repo, "src", "App.py"), 3); lines_file(os.path.join(repo, "src", "late.py"), 3)
    git(repo, "add", "-A"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "two more")
    git(repo, "rm", "-q", "src/App.py")  # Windows lower-cases the paths it compares: the transcript's name differs from HEAD's in case
    r = run([asst(FLOW, edit(os.path.join(repo, "src", "app.py"), 60, 60)), asst(sh("git rm -q src/App.py"))] + DONE, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #70 a tracked file is found in HEAD whatever the case of its name: %s" % (r,))
    git(repo, "rm", "-q", "src/late.py"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "remove both")
    r = run([prompt("go", "2020-01-01T00:00:00.000Z"), asst(FLOW, edit(os.path.join(repo, "src", "late.py"), 60, 60)), asst(sh("git rm -q src/late.py && git commit -qm x"))] + DONE, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #70 a tracked file removed and committed in the turn counts: %s" % (r,))
    lines_file(tmp, 250)
    r = run([asst(FLOW, write(tmp, 250)), asst(sh("psql -f tmp/copy.sql"))] + DONE, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #70 a file still on disk counts: %s" % (r,))
    r = run([asst(FLOW, write(tmp, 250)), asst(sh("rm -f tmp/copy.sql"))] + DONE, cwd=repo)
    if not blocked(r): fails += 1; print("FAIL #70 a file named in an rm but still on disk counts: %s" % (r,))
with tempfile.TemporaryDirectory() as fresh:  # no commit yet: git cannot say what HEAD holds, so the file counts
    fresh = os.path.realpath(fresh); git(fresh, "init", "-q"); os.makedirs(os.path.join(fresh, "tmp"))
    r = run([asst(FLOW, write(os.path.join(fresh, "tmp", "copy.sql"), 250)), asst(sh("rm -f tmp/copy.sql"))] + DONE, cwd=fresh)
    if not blocked(r): fails += 1; print("FAIL #70 a git error counts the file: %s" % (r,))
print("ok" if not fails else "%d failed" % fails)
sys.exit(1 if fails else 0)
