"""Self-test for flow-skill-check: python3 -I ~/.claude/hooks/test_flow_skill_check.py
Runs the hook under a temporary HOME whose ~/.claude/skills holds only tdd and lean-build."""
import atexit, json, os, shutil, subprocess, sys, tempfile
os.environ.pop("GIT_INDEX_FILE", None)  # a path-limited `git commit` exports it to its pre-commit hook; the temp repos here need their own index
sys.stdout.reconfigure(encoding="utf-8")  # failure lines quote ✓ and ✗; a Windows console is cp1252

FAKE_HOME = tempfile.mkdtemp()
atexit.register(shutil.rmtree, FAKE_HOME, True)
for n in ("tdd", "lean-build"):
    os.makedirs(os.path.join(FAKE_HOME, ".claude", "skills", n)); open(os.path.join(FAKE_HOME, ".claude", "skills", n, "SKILL.md"), "w").close()
os.makedirs(os.path.join(FAKE_HOME, ".claude", "skills", "wayfinder"))  # a user-only skill: the model cannot call it
with open(os.path.join(FAKE_HOME, ".claude", "skills", "wayfinder", "SKILL.md"), "w", newline="\r\n") as f:
    f.write("---\nname: wayfinder\ndisable-model-invocation: true\n---\nbody\n")
ENV = dict(os.environ, HOME=FAKE_HOME, USERPROFILE=FAKE_HOME)  # expanduser reads HOME on Unix, USERPROFILE on Windows
HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flow-skill-check")  # the hook beside this test, not the installed one

def asst(*blocks):
    return {"type": "assistant", "message": {"role": "assistant", "content": list(blocks)}}
def text(t): return {"type": "text", "text": t}
def skill(n): return {"type": "tool_use", "name": "Skill", "input": {"skill": n}}
def repl(code): return {"type": "tool_use", "name": "REPL", "input": {"code": code}}
def slash(n): return {"type": "user", "message": {"role": "user", "content": "<command-message>%s</command-message>\n<command-name>/%s</command-name>" % (n, n)}}
def prompt(t): return {"type": "user", "message": {"role": "user", "content": t}}
def image_prompt(t): return {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": t}, {"type": "image", "source": {}}]}}
def tool_result(t): return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": t}]}}
FLOW = text("Flow: Code flow (feature track: `lean-build` + `tdd`; spec is the contract, `/implement`)")
DONE = text("- ✓ gate green: bin/check")  # a final reply with an Exit list
def agent(n): return {"type": "tool_use", "name": "Agent", "input": {"subagent_type": n, "prompt": "x"}}
def tool(n): return {"type": "tool_use", "name": n, "input": {}}
RFLOW = text("Flow: Report on Q3 revenue by region")  # free form: it names the Report row for the reviewer check and, not being the closed form, no playbook row
RFLOW2 = text("Flow: Report (doanh thu quý 3 theo vùng)")  # the closed form: the row whose Flow cell names playbooks/report.md
RBOOK = {"type": "tool_use", "name": "Read", "input": {"file_path": "/home/u/.claude/playbooks/report.md"}}
UFLOW = text("Flow: Unlisted (run the asked command)")  # the row whose Flow cell names playbooks/unlisted.md
BOOK = {"type": "tool_use", "name": "Read", "input": {"file_path": "/home/u/.claude/playbooks/unlisted.md"}}
UDONE = text("- ✓ `ran`: python3 -c …, exit 0\n- ✓ `changed`: stats.txt\n- ✓ `left`: nothing")  # an Exit with the ids of playbooks/unlisted.md
PFLOW2 = text('Flow: Plan (rate limiter for the API)')  # the closed form: the row whose Flow cell names playbooks/plan.md (S6)
PBOOK = {"type": "tool_use", "name": "Read", "input": {"file_path": "/home/u/.claude/playbooks/plan.md"}}
PDONE = text('- ✓ `plan-names`: 4 files, `make check`, 3 acceptance checks\n- ✓ `plan-reviewed`: not a risk area and no one-way door')  # an Exit with the ids of playbooks/plan.md
AFLOW2 = text('Flow: Agent docs (`writing-for-agents`)')  # the closed form: the row whose Flow cell names playbooks/agent-docs.md (S6)
ABOOK = {"type": "tool_use", "name": "Read", "input": {"file_path": "/home/u/.claude/playbooks/agent-docs.md"}}
ADONE = text('- ✓ `pointers`: 2 targets, both `ls`-verified\n- ✓ `line-count`: `wc -l` 118 before, 118 after\n- ✓ `diff-removals`: `git diff` removes 1 line, the one replaced')  # an Exit with the ids of playbooks/agent-docs.md
def bash(c): return {"type": "tool_use", "name": "Bash", "input": {"command": c}}
GFLOW = text("Flow: Git (commit calc/text.py)")  # the closed form: the row whose Flow cell names playbooks/git.md (S6)
GBOOK = {"type": "tool_use", "name": "Read", "input": {"file_path": "/home/u/.claude/playbooks/git.md"}}
GDONE = text("- ✓ `asked-op`: git commit, exit 0\n- ✓ `git-status`: shown before and after\n- ✓ `staged`: calc/text.py only")  # an Exit with the ids of playbooks/git.md
AFLOW = text("Flow: Agent docs (`writing-for-agents`)")
WFA = skill("writing-for-agents")
COMPACT = {"type": "system", "subtype": "compact_boundary", "content": "Conversation compacted"}

def run(records, active=False, path=None, last=None, cwd=None):
    if path is None:
        f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
        f.write("\n".join(json.dumps(r) for r in records)); f.close(); path = f.name
    stdin = {"transcript_path": path, "stop_hook_active": active, "cwd": cwd}
    if last is not None:
        stdin["last_assistant_message"] = last  # the turn's final reply, which the transcript may not hold yet
    p = subprocess.run([sys.executable, HOOK], input=json.dumps(stdin, ensure_ascii=False),  # raw UTF-8, as Claude Code sends it
                       capture_output=True, text=True, encoding="utf-8", env=ENV)
    out = p.stdout.strip()
    return p.returncode, (json.loads(out) if out else {})

def blocked(r): return r[0] == 0 and r[1].get("decision") == "block"

CASES = [  # (name, records, active, expect_block)
    ("both called", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(DONE)], False, False),
    ("a Code row that mentions answer directly still needs its skill", [asst(text("Flow: Code flow (`tdd`), not answer directly")), asst(DONE)], False, True),
    ("answer-directly Flow needs no Exit", [asst(text("Flow: answer directly (code review, no file change)")), asst(text("review"))], False, False),
    # issue #41, K1: the chat exemption is decided from the turn's tool calls (its first table: three one-question transcripts)
    ("answer-directly with a tool call owes the Exit", [asst(text("Flow: answer directly"), tool("Read")), asst(text("slugify drops the marks."))], False, True),
    ("answer-directly with a tool call and an Exit passes", [asst(text("Flow: answer directly"), tool("Read")), asst(text("slugify drops the marks.\n- ✓ source: calc/text.py:3"))], False, False),
    ("the chat row by its Route name owes the Exit", [asst(text("Flow: Question answered in chat"), tool("Read")), asst(text("slugify drops the marks."))], False, True),
    ("no Flow line, a tool call, no Exit: not judged", [asst(tool("Read")), asst(text("slugify drops the marks."))], False, False),
    # issue #41, K2: the chat row by its id (the first word of its Route row) is the same row as its Flow text
    ("the chat row by its id, no tool call, needs no Exit", [asst(text("Flow: Question")), asst(text("It drops the marks."))], False, False),
    ("the chat row by its id with a tool call owes the Exit", [asst(text("Flow: Question"), tool("Read")), asst(text("It drops the marks."))], False, True),
    ("a second row id beside the chat row owes the Exit", [asst(text("Flow: Question, Writing")), asst(text("It drops the marks."))], False, True),
    ("free text right after a separator is not the closed form: judged as before", [asst(text("Flow: Question; see notes")), asst(text("It drops the marks."))], False, True),
    # HK2 (issue #46): a row whose Flow cell names a playbook needs a read of that file since the last compaction
    ("a row with a playbook, the playbook not read: sent back", [prompt("run it"), asst(UFLOW, tool("Bash")), asst(DONE)], False, True),
    ("the playbook read after the Flow line: passes", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(UDONE)], False, False),
    ("a shell call that names the playbook counts as the read", [prompt("run it"), asst(UFLOW, {"type": "tool_use", "name": "Bash", "input": {"command": "cat ~/.claude/playbooks/unlisted.md"}}), asst(UDONE)], False, False),
    ("the playbook read in an earlier turn of the session: passes", [prompt("a"), asst(BOOK), prompt("run it"), asst(UFLOW, tool("Bash")), asst(UDONE)], False, False),
    ("the only read is before the last compaction: sent back", [prompt("a"), asst(BOOK), COMPACT, prompt("run it"), asst(UFLOW, tool("Bash")), asst(DONE)], False, True),
    ("the playbook block is given once: the retry passes", [prompt("run it"), asst(UFLOW, tool("Bash")), asst(DONE)], True, False),
    # S5b (issue #46): the Report row has a playbook, and its Exit names the reviewer item by the id `rederived`
    ("the Report row in the closed form, its playbook not read: sent back", [asst(RFLOW2, agent("reviewer")), asst(text("- ✓ `reviewer` re-derived the totals"))], False, True),
    ("the Report playbook read and the reviewer call made: passes", [asst(RFLOW2, RBOOK, agent("reviewer")), asst(text("- ✓ `traced`: data/q3.csv\n- ✓ `totals`: 3 regions add up\n- ✓ `rederived`: the call agreed with every total"))], False, False),
    ("the reviewer item by its id, ✗ with no call: sent back to make it", [asst(RFLOW2, RBOOK), asst(text("- ✓ `traced`: data/q3.csv\n- ✓ `totals`: 3 regions add up\n- ✗ `rederived`: not called, 2 source files"))], False, True),
    ("the reviewer item by its id, ✓ with no call in the session: blocked", [asst(RFLOW2, RBOOK), asst(text("- ✓ `traced`: data/q3.csv\n- ✓ `totals`: 3 regions add up\n- ✓ `rederived`: not needed, 34 lines, 2 sources"))], False, True),
    # HK9 (issue #46): the Exit holds one ✓ or ✗ line for each id of the row's playbook, the id being the line's first word
    ("HK9: an id of the playbook with no line in the Exit: sent back", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("- ✓ `ran`: python3 -c …, exit 0"))], False, True),
    ("HK9: an id named on a line with no mark is missing", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("- ✓ `ran`: exit 0\nchanged and left: nothing to say"))], False, True),
    ("HK9: a longer word that holds an id is not the id", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("- ✓ `ran`: exit 0\n- ✓ unchanged files\n- ✓ `left`: nothing"))], False, True),
    ("HK9: one line that holds three ids as words is one item", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("- ✓ `ran`: the command ran, nothing changed or left"))], False, True),
    ("HK9: ids with no backticks, a ✗ among them: passes", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("- ✓ ran: exit 0\n- ✗ changed: stats.txt was not written\n- ✓ left: nothing"))], False, False),
    ("HK9: an id in capitals or in bold counts", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("- ✓ Ran: exit 0\n- ✓ **changed**: stats.txt\n1. ✓ LEFT: nothing"))], False, False),
    ("HK9: the Exit as a table, the id in the first cell: passes", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("| id | |\n|---|---|\n| `ran` | ✓ exit 0 |\n| `changed` | ✓ stats.txt |\n| `left` | ✓ nothing |"))], False, False),
    ("HK9: the id block is given once: the retry passes", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("- ✓ `ran`: exit 0"))], True, False),
    ("HK9: a Report Exit without the playbook's ids is sent back", [asst(RFLOW2, RBOOK, agent("reviewer")), asst(text("- ✓ `reviewer` re-derived the totals"))], False, True),
    # S6 (issue #46): the Git row's flow and Done-when are in playbooks/git.md
    ("S6: the Git row in the closed form, its playbook not read: sent back", [prompt("commit it"), asst(GFLOW, bash("git status"), bash("git commit -m x calc/text.py"), bash("git status")), asst(GDONE)], False, True),
    ("S6: the Git playbook read and its ids in the Exit: passes", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git status"), bash("git commit -m x calc/text.py"), bash("git status")), asst(GDONE)], False, False),
    ("S6: a Git Exit without the playbook's ids is sent back", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git status"), bash("git commit -m x calc/text.py"), bash("git status")), asst(DONE)], False, True),
    ("S6: a free-form Git line names no playbook row: as before", [prompt("commit it"), asst(text("Flow: Git commit of calc/text.py"), bash("git status"), bash("git commit -m x calc/text.py"), bash("git status")), asst(DONE)], False, False),
    # S6 (issue #46): the Plan row's Done-when is in playbooks/plan.md
    ("S6: the Plan row in the closed form, its playbook not read: sent back", [prompt("go"), asst(PFLOW2, tool("Read")), asst(PDONE)], False, True),
    ("S6: the Plan playbook read and its ids in the Exit: passes", [prompt("go"), asst(PFLOW2, PBOOK), asst(PDONE)], False, False),
    ("S6: a Plan Exit without the playbook's ids is sent back", [prompt("go"), asst(PFLOW2, PBOOK), asst(DONE)], False, True),
    # S6 (issue #46): the Agent docs row's Done-when is in playbooks/agent-docs.md
    ("S6: the Agent docs row in the closed form, its playbook not read: sent back", [prompt("go"), asst(AFLOW2, WFA, tool("Read")), asst(ADONE)], False, True),
    ("S6: the Agent docs playbook read and its ids in the Exit: passes", [prompt("go"), asst(AFLOW2, WFA, ABOOK), asst(ADONE)], False, False),
    ("S6: an Agent docs Exit without the playbook's ids is sent back", [prompt("go"), asst(AFLOW2, WFA, ABOOK), asst(DONE)], False, True),
    # HK3 (issue #46): two Done-when items a machine can check: the Git row's git status before and after the op, the Agent docs row's wc -l
    ("HK3: a Git turn with git status before and after the op passes", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git status --short"), bash("git add calc/text.py && git commit -m x"), bash("git status")), asst(GDONE)], False, False),
    ("HK3: a Git turn with no git status after the op is sent back", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git status"), bash("git commit -m x calc/text.py")), asst(GDONE)], False, True),
    ("HK3: a Git turn with no git status before the op is sent back", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git commit -m x calc/text.py"), bash("git status")), asst(GDONE)], False, True),
    ("HK3: status and the op in one command count in their order", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git status && git commit -m \"fix status line\" calc/text.py; git status --short")), asst(GDONE)], False, False),
    ("HK3: git -C and a REPL script are read too", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git -C /w status"), repl("await $`git -C /w commit -m x`"), bash("git -C /w status -sb")), asst(GDONE)], False, False),
    ("HK3: a Git turn that ran no op owes no status", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git log --oneline -3")), asst(GDONE)], False, False),
    ("HK3: the status block is given once: the retry passes", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git commit -m x calc/text.py")), asst(GDONE)], True, False),
    ("HK3: a commit in a Code turn is not the Git row", [prompt("fix"), asst(FLOW, skill("lean-build"), skill("tdd"), bash("git commit -m x")), asst(DONE)], False, False),
    ("HK3: an Agent docs turn that edited a file and ran wc -l passes", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, bash("wc -l CLAUDE.md"), tool("Edit"), bash("wc -l CLAUDE.md")), asst(ADONE)], False, False),
    ("HK3: an Agent docs turn that edited a file with no wc -l is sent back", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, tool("Edit")), asst(ADONE)], False, True),
    ("HK3: an Agent docs turn that edited nothing owes no wc -l", [prompt("check it"), asst(AFLOW, WFA, ABOOK, tool("Read")), asst(ADONE)], False, False),
    ("HK3: wc -c is not the line count", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, tool("Edit"), bash("wc -c CLAUDE.md")), asst(ADONE)], False, True),
    ("HK3: a command after a line break is read: status after the op on its own line", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git status"), bash("git commit -m x calc/text.py\ngit status")), asst(GDONE)], False, False),
    ("HK3: an op on the second line of a script, no status: sent back", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git add -A\ngit commit -m x")), asst(GDONE)], False, True),
    ("HK3: git status in a call's description is not a run", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git status"), {"type": "tool_use", "name": "Bash", "input": {"command": "git commit -m x calc/text.py", "description": "Commit, then git status"}}), asst(GDONE)], False, True),
    ("HK3: git status inside a commit message is not a run", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git status"), bash("git commit -m \"make git status quiet\" calc/text.py")), asst(GDONE)], False, True),
    ("HK3: an op named in an agent's prompt is not a run", [prompt("commit it"), asst(GFLOW, GBOOK, {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "explorer", "prompt": "find the file; do not git commit"}}), asst(GDONE)], False, False),
    ("HK3: merge-base, tag -l and rebase --abort are not ops", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git merge-base main HEAD; git tag -l; git tag; git rebase --abort")), asst(GDONE)], False, False),
    ("HK3: a prefix before git is read through (rtk, an env assignment)", [prompt("commit it"), asst(GFLOW, GBOOK, bash("rtk git status"), bash("GIT_EDITOR=true rtk proxy git commit -m x calc/text.py"), bash("cd /w && git status")), asst(GDONE)], False, False),
    ("HK3: wc -l on the second line of a script counts", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, tool("Edit"), bash("cd docs\nwc -l CLAUDE.md")), asst(ADONE)], False, False),
    ("HK3: wc --lines counts", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, tool("Edit"), bash("wc --lines CLAUDE.md")), asst(ADONE)], False, False),
    ("HK3: wc -l inside the text an Edit writes is not a run", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, {"type": "tool_use", "name": "Edit", "input": {"file_path": "CLAUDE.md", "old_string": "a", "new_string": "`wc -l` no higher than before"}}), asst(ADONE)], False, True),
    ("HK3: a row named second on the Flow line is checked too (Git)", [prompt("tag it"), asst(text("Flow: Unlisted, Git (tag the release)"), BOOK, bash("git tag v1")), asst(UDONE)], False, True),
    ("HK3: a row named second on the Flow line is checked too (Agent docs)", [prompt("add a line"), asst(text("Flow: Unlisted, Agent (one line in CLAUDE.md)"), BOOK, tool("Edit")), asst(UDONE)], False, True),
    ("a row after another row's detail in parentheses is checked too (Git)", [prompt("tag it"), asst(text("Flow: Unlisted (run the script) · Git (tag the release)"), BOOK, bash("git tag v1")), asst(UDONE)], False, True),
    ("a second row after the chat row's detail in parentheses owes the Exit", [asst(text("Flow: Question (what it does) + Writing (the note)")), asst(text("It drops the marks."))], False, True),
    ("a row id inside the chat row's detail is not a row", [asst(text("Flow: Question (not the Writing row)")), asst(text("It drops the marks."))], False, False),
    # issue #68, option B: a row by its long name, as the Task cell of the Route table spells it
    ("the chat row by its long name needs no Exit while the turn calls no tool", [asst(text("Flow: Question or research answered in chat")), asst(text("It drops the marks."))], False, False),
    ("the older name of the chat row, Question answered in chat, needs none either", [asst(text("Flow: Question answered in chat")), asst(text("It drops the marks."))], False, False),
    ("a second row beside the chat row's long name owes the Exit", [asst(text("Flow: Question or research answered in chat, Writing (the note)")), asst(text("It drops the marks."))], False, True),
    ("the Plan row by its long name, its playbook not read: sent back", [prompt("go"), asst(text("Flow: Plan or spec only (rate limiter for the API)"), tool("Read")), asst(PDONE)], False, True),
    ("a long name with commas, then another row: both are rows (Report, its playbook not read)", [asst(text("Flow: Report, analysis, Writing, doc, message (the Q3 note)"), agent("reviewer")), asst(text("- ✓ `reviewer` re-derived the totals"))], False, True),
    ("free text after a long name is not the closed form: no playbook row, as before", [asst(text("Flow: Report, analysis of Q3 revenue"), agent("reviewer")), asst(text("- ✓ `reviewer` re-derived the totals"))], False, False),
    ("HK3: a path with a blank after -C is read", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git -C \"/a b\" commit -m x")), asst(GDONE)], False, True),
    ("HK3: git tag -n lists, git commit -n commits", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git tag -n")), asst(GDONE)], False, False),
    ("HK3: git commit -n is still an op", [prompt("commit it"), asst(GFLOW, GBOOK, bash("git commit -n -m x")), asst(GDONE)], False, True),
    ("HK3: wc -l behind xargs counts", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, tool("Edit"), bash("git ls-files '*.md' | xargs wc -l")), asst(ADONE)], False, False),
    ("HK3: wc -l behind find -exec counts", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, tool("Edit"), bash("find . -name '*.md' -exec wc -l {} +")), asst(ADONE)], False, False),
    ("HK3: an edit made in a REPL script is an edit", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, repl("await edit('CLAUDE.md', 'a', 'b')")), asst(ADONE)], False, True),
    ("HK3: tools.Write in a REPL script is an edit; wc -l in the same script counts", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, repl("await $`wc -l CLAUDE.md`; await tools.Write({file_path: 'CLAUDE.md', content: s})")), asst(ADONE)], False, False),
    ("HK3: wc -l behind xargs with an option that takes a value counts", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, tool("Edit"), bash("git ls-files | xargs -n 1 wc -l")), asst(ADONE)], False, False),
    ("HK3: wc -l behind xargs -I {} counts", [prompt("add a line"), asst(AFLOW, WFA, ABOOK, tool("Edit"), bash("ls *.md | xargs -I {} wc -l {}")), asst(ADONE)], False, False),
    ("a line that is not the closed form names no playbook row: as before", [prompt("run it"), asst(text("Flow: unlisted chores, see notes"), tool("Bash")), asst(DONE)], False, False),
    ("a tool call of an earlier turn does not make this chat answer owe an Exit", [prompt("fix it"), asst(FLOW, skill("lean-build"), skill("tdd"), tool("Edit")), asst(DONE),
        prompt("and what does slugify do?"), asst(text("Flow: answer directly")), asst(text("It drops the marks."))], False, False),
    ("user-only skill needs no Skill call", [asst(text("Flow: Plan or spec only → `wayfinder`"), PBOOK), asst(PDONE)], False, False),  # the long name now names the Plan row: its playbook is read and its ids are in the Exit
    ("user-only skill beside a normal one", [asst(text("Flow: Plan or spec only → `wayfinder`, `tdd`")), asst(DONE)], False, True),
    ("none called", [asst(FLOW), asst(text("done"))], False, True),
    ("one missing", [asst(FLOW, skill("lean-build")), asst(text("done"))], False, True),
    ("called in REPL code", [asst(FLOW, repl("await tools.Skill({skill: 'lean-build'}); await tools.Skill({skill:\"tdd\"})")), asst(DONE)], False, False),
    ("called before the Flow line does not count", [asst(skill("tdd"), skill("lean-build")), asst(FLOW), asst(text("done"))], False, True),
    ("called for an earlier task, Flow names it again", [asst(FLOW), asst(skill("tdd"), skill("lean-build")), asst(text("done")), asst(FLOW), asst(text("done"))], False, True),
    ("Flow line restated in the final reply after the call", [asst(FLOW), asst(skill("tdd"), skill("lean-build")), asst(text(FLOW["text"] + "\n" + DONE["text"]))], False, False),
    ("restated Flow in the final reply still needs the call when none was made", [asst(FLOW), asst(text(FLOW["text"] + "\n" + DONE["text"]))], False, True),
    ("Flow line restated, then work, then a final reply: the restated line is a new task", [asst(FLOW), asst(skill("tdd"), skill("lean-build")), asst(FLOW), asst(text("working")), asst(DONE)], False, True),
    ("called after the Flow line", [asst(FLOW), asst(skill("tdd")), asst(skill("lean-build")), asst(DONE)], False, False),
    ("listed as x in the last reply", [asst(FLOW), asst(text("- ✗ `lean-build` and `tdd` not called: no new code"))], False, False),
    ("listed as x in an earlier reply", [asst(FLOW), asst(text("- ✗ `lean-build` and `tdd` not called: no new code")), asst(DONE)], False, False),
    ("stop hook already active", [asst(FLOW)], True, False),
    ("no Flow line", [asst(text("hi"))], False, False),
    ("Flow repeated later without names", [asst(FLOW), asst(text("Flow: Code flow (feature track, spec as contract)"))], False, True),
    ("started by slash command", [slash("lean-build"), slash("tdd"), asst(FLOW), asst(DONE)], False, False),
    ("slash command of an earlier task does not count", [slash("lean-build"), slash("tdd"), asst(FLOW), asst(text("done")), asst(FLOW), asst(text("done"))], False, True),
    ("an earlier task's Flow line does not block a later turn", [asst(FLOW), prompt("next question"), asst(text("answer"))], False, False),
    ("a prompt with an image starts a new turn", [asst(FLOW), image_prompt("what is this?"), asst(text("answer"))], False, False),
    ("list-content hook feedback is not a new turn", [asst(FLOW), dict(image_prompt("x"), isMeta=True), asst(text("ok"))], False, True),
    ("list-content task notification is not a new turn", [asst(FLOW), dict(image_prompt("x"), origin={"kind": "task-notification"}), asst(text("ok"))], False, True),
    ("hook feedback is not a new turn", [asst(FLOW), dict(prompt("Stop hook feedback: ..."), isMeta=True), asst(text("ok"))], False, True),
    ("x before the Flow line does not count", [asst(text("- ✗ `lean-build` and `tdd` not called")), asst(FLOW), asst(text("done"))], False, True),
    ("command tag quoted in a task notification", [asst(FLOW), {"type": "user", "origin": {"kind": "task-notification"}, "message": {"role": "user", "content": "<task-notification><result>quotes <command-name>/lean-build</command-name> and <command-name>/tdd</command-name></result></task-notification>"}}], False, True),
    ("command tag inside a tool result", [asst(FLOW), tool_result("<command-name>/lean-build</command-name> <command-name>/tdd</command-name>")], False, True),
    ("subagent records ignored", [asst(FLOW), dict(asst(skill("lean-build"), skill("tdd")), isSidechain=True)], False, True),
    ("final reply has no Exit list", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("done"))], False, True),
    ("Exit list only in an earlier reply", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(DONE), asst(text("one more note"))], False, True),
    ("a mark on the Flow line is not an Exit list", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("Flow: Writing (✓ later)"))], False, True),
    ("no Exit needed in a turn without a Flow line", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(DONE), prompt("thanks"), asst(text("ok"))], False, False),
    ("a ✓ item names an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ test red before code (trừ trigger và SQL)"))], False, True),
    ("a ✓ item's sub-bullet names an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ red before code:\n  - pure tests red first\n  - but the SQL went red after the code"))], False, True),
    ("a ✗ item may name an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ gate green: bin/check\n- ✗ red before code: except the SQL\n  - but planned"))], False, False),
    ("'only' is evidence, not an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ only the asked op ran: git push"))], False, False),
    ("an exclusions item may say except", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ exclusions stated: all rows except refunds\n- ✓ loại trừ hoàn tiền đã nêu"))], False, False),
    ("'chưa' in a count is not an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ 0 P0/P1 chưa xử lý"))], False, False),
    ("prose that mentions ✓ is not an Exit item", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- Fix 2: the hook blocks a ✓ item that says but\n- ✓ gate green: bin/check"))], False, False),
    ("a bold ✓ item still counts", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- **✓ red first**, but not the SQL"))], False, True),
    ("a keyword inside backticks is code", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ red: the test for `except OSError` failed first"))], False, False),
    # issue #68: a fenced example of a Flow line or an Exit list is no Flow line and no Exit item
    ("a Flow line inside a fence is not the turn's", [asst(text("The forms:\n```\nFlow: Code, Git (`tdd`; ticket 123)\n- ✓ `gate`: green\n```"))], False, False),
    ("a fenced Flow line beside the real one asks nothing of its skills", [asst(text("Flow: Code flow (`tdd`)\n```\nFlow: Code flow (`lean-build`)\n```"), skill("tdd")), asst(DONE)], False, False),
    ("a Flow line after a closed fence is still checked", [asst(text("```\nexample\n```\nFlow: Code flow (`tdd`)")), asst(DONE)], False, True),
    ("a Flow line in a ~~~ fence is not the turn's", [asst(text("~~~\nFlow: Code flow (`tdd`)\n~~~"))], False, False),
    ("a fenced item that names an exception is an example, not an Exit item", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ gate green\n```\n- Gate ✓: green except 2 tests\n```"))], False, False),
    ("a fenced Flow line of another row asks nothing of that row's playbook", [asst(text("Flow: Code flow (`tdd`)\n```\nFlow: Git (x)\n```"), skill("tdd")), asst(DONE)], False, False),
    ("an Exit that is all in a fence is no Exit", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("```\n- ✓ gate green except 2 tests\n```"))], False, True),
    ("HK9: ids that only a fenced example holds are missing", [prompt("run it"), asst(UFLOW, BOOK, tool("Bash")), asst(text("- ✓ `ran`: exit 0\n```\n- ✓ `changed`: x\n- ✓ `left`: x\n```"))], False, True),
    ("a fenced ✗ reviewer item is an example, not the Report row's", [asst(RFLOW), asst(text("- ✓ totals reconcile\n```\n- ✗ `reviewer`: not called\n```"))], False, False),
    ("a code span of three backticks at a line start opens no fence", [asst(text("```git status``` ran\nFlow: Code flow (`tdd`)")), asst(DONE)], False, True),
    ("a backtick line inside a ~~~ fence does not close it, and ~~~ does", [asst(text("~~~\n```\n~~~\nFlow: Code flow (`tdd`)")), asst(DONE)], False, True),
    ("a fence of four backticks holds one of three", [asst(text("````\n```\nFlow: Code flow (`tdd`)\n```\n````"))], False, False),
    ("a line with text after the marker closes no fence", [asst(text("```\n```python\nFlow: Code flow (`tdd`)\n```"))], False, False),
    ("a fence opened on a list line closes at its indented closer", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("1. ```bash\n   make\n   ```\n2. ✓ gate green: bin/check"))], False, False),
    ("a ✗ reviewer item after a fence opened on a bullet is still read", [asst(RFLOW), asst(text("- ✓ totals reconcile\n- ```text\n  sample\n  ```\n- ✗ `reviewer`: not called"))], False, True),
    ("a bullet with a marker inside a fence does not close it", [asst(text("```\n- ```\nFlow: Code flow (`tdd`)\n```"))], False, False),
    ("an Exit that is all in a quoted fence is no Exit", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("> ```\n> - ✓ gate green\n> ```"))], False, True),
    ("a fenced ✗ item does not stand for the skill call", [asst(FLOW), asst(text("- ✓ gate green\n```\n- ✗ `tdd`: x\n- ✗ `lean-build`: x\n```"))], False, True),
    ("a Unicode line separator inside a line starts no fence", [asst(RFLOW), asst(text("- ✓ totals reconcile\nsee below" + chr(0x2028) + "```\n- ✗ `reviewer`: not called"))], False, True),
    ("a closed fence before a real Exit leaves it read", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("Ran:\n```bash\nmake test\n```\n- ✓ gate green: bin/check"))], False, False),
    ("a quoted marker inside a fence does not close it: the ✗ reviewer item after it is read", [asst(RFLOW), asst(text("- ✓ totals reconcile\n```markdown\n> ```\nx\n```\n- ✗ `reviewer`: not called"))], False, True),
    ("an Exit in a quote inside a fence is no Exit", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("```markdown\n> ```\n> - ✓ gate green\n> ```\n```"))], False, True),
    ("a prompt line with a marker inside a fence leaves the Exit after it read", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("```pycon\n>>> ```\n```\n- ✓ gate green: bin/check"))], False, False),
    ("a bullet that opens with a marker and prose hides only itself", [asst(RFLOW), asst(text("- ✓ totals reconcile\n- ``` fences close now\n- ✗ `reviewer`: not called"))], False, True),
    ("a fence left open in a quote ends with the quote", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("> ```\n> x\n\n- ✓ gate green: bin/check"))], False, False),
    ("a fence opened on a bullet with its body not indented closes at its marker", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ```bash\nmake\n```\n- ✓ gate green: bin/check"))], False, False),
    ("a marker four spaces deep inside a fence does not close it: the Exit after it is read", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("Here is the section:\n```markdown\n1. Build\n    ```bash\n    make\n    ```\n```\n- ✓ gate green: bin/check"))], False, False),
    ("nor does one six spaces deep: the ✗ reviewer item after it is read", [asst(RFLOW), asst(text("- ✓ totals reconcile\n```markdown\n1. Build\n      ```bash\n      make\n      ```\n```\n- ✗ `reviewer`: not called"))], False, True),
    ("a fence opened six spaces deep in a list closes at its own depth", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("1. a\n   - b\n      ```bash\n      make\n      ```\n- ✓ gate green: bin/check"))], False, False),
    # issue #68: an item with a bare name before its mark, or a table row, names an exception like the mark-first item
    ("a ✓ item with its name before the mark names an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- Gate ✓: green except 2 tests"))], False, True),
    ("a ✓ table row names an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("| Item | Result |\n|---|---|\n| Gate | ✓ green except 2 tests |"))], False, True),
    ("a ✓ table row with the mark in its own cell names an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("| Gate | ✓ | green except 2 tests |"))], False, True),
    ("a bare-name ✓ item with no exception passes", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- Gate ✓: 31 tests, 0 skipped"))], False, False),
    ("a ✓ table row with no exception passes", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("| Gate | ✓ | 31 tests, 0 skipped |"))], False, False),
    ("a bare-name ✗ item may name an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- Gate ✗: green except 2 tests\n- Red ✓: first"))], False, False),
    ("a ✗ table row may name an exception", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("| Gate | ✗ | green except 2 tests |\n| Red | ✓ | first |"))], False, False),
    ("a sentence with ✓ and but is no item", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("The gate ✓ passed but slowly.\n- ✓ gate green: bin/check"))], False, False),
    ("a Report turn that lists the reviewer call as ✗ is sent back to make it", [asst(RFLOW), asst(text("- ✓ totals reconcile\n- ✗ `reviewer` re-derived the numbers: not called, one source"))], False, True),
    ("a Report turn with the reviewer call made", [asst(RFLOW, agent("reviewer")), asst(text("- ✓ `reviewer` re-derived the totals"))], False, False),
    ("a ✗ reviewer item after the call was made", [asst(RFLOW, agent("reviewer")), asst(text("- ✗ `reviewer` found a P1 that needs the owner"))], False, False),
    ("the reviewer call made in REPL code", [asst(RFLOW, repl("await tools.Agent({subagent_type: 'reviewer', prompt: 'x'})")), asst(text("- ✗ reviewer: one total still differs"))], False, False),
    ("a Code-flow turn may list a skipped review as ✗", [asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✗ step 8 `reviewer`: Small, skipped"))], False, False),
    ("a reviewer call of an earlier turn does not count", [asst(RFLOW, agent("reviewer")), asst(DONE), prompt("update it"), asst(RFLOW), asst(text("- ✗ reviewer not called"))], False, True),
    ("a Code-flow turn that only mentions a Report feature is not a Report turn", [asst(text("Flow: Code flow (fix the Report export: `lean-build` + `tdd`)"), skill("lean-build"), skill("tdd")), asst(text("- ✗ step 8 reviewer: Small, skipped"))], False, False),
    ("the Report row beside another row is a Report turn", [asst(text("Flow: Code flow (`lean-build` + `tdd`) · Report, analysis"), skill("lean-build"), skill("tdd")), asst(text("- ✗ reviewer re-derived the numbers: not called"))], False, True),
    ("the reviewer call with a quoted key in REPL code", [asst(RFLOW, repl('await tools.Agent({"subagent_type": "reviewer", prompt: "x"})')), asst(text("- ✗ reviewer: one total still differs"))], False, False),
    ("the Exit as a table: the ✗ sits in the second cell", [asst(RFLOW), asst(text("| Done-when | Kết quả |\n|---|---|\n| totals reconcile | ✓ |\n| `reviewer` tính lại số liệu chính | ✗ Không chạy. Báo cáo dùng 2 file nguồn, lẽ ra phải chạy |"))], False, True),
    ("a table Exit after the reviewer call", [asst(RFLOW, agent("reviewer")), asst(text("| Done-when | Kết quả |\n|---|---|\n| `reviewer` | ✗ one total still differs |"))], False, False),
    ("the retry after another block still owes the reviewer call", [asst(RFLOW), asst(text("done")), dict(prompt("Stop hook feedback:\nThis turn has a Flow line, but the final reply has no Exit"), isMeta=True), asst(text("- ✗ `reviewer` re-derived the numbers: not called"))], True, True),
    ("the retry after the reviewer block passes: one such block a turn", [asst(RFLOW), asst(text("- ✗ reviewer: not called")), dict(prompt("Stop hook feedback:\nThe Exit lists the Report row's `reviewer` call as ✗ and the call can still be made."), isMeta=True), asst(text("- ✗ reviewer: 12 lines, one source file"))], True, False),
    ("a retry owes nothing else: a missing skill does not block twice", [asst(text("Flow: Report, analysis (`tdd`)")), dict(prompt("Stop hook feedback:\nno Exit"), isMeta=True), asst(text("- ✓ totals reconcile"))], True, False),
    ("the reviewer block's feedback in a list-content record also ends it", [asst(RFLOW), asst(text("- ✗ reviewer: not called")), {"type": "user", "isMeta": True, "message": {"role": "user", "content": [{"type": "text", "text": "Stop hook feedback: the call can still be made."}]}}, asst(text("- ✗ reviewer: not called"))], True, False),
    ("a stop after a task notification, same turn: the reviewer block was already given", [prompt("go"), asst(RFLOW), asst(text("- ✗ reviewer: not called")), dict(prompt("Stop hook feedback:\nThe Exit lists the Report row's `reviewer` call as ✗ and the call can still be made."), isMeta=True), asst(text("- ✗ reviewer: 12 lines")), dict(prompt("<task-notification>done</task-notification>"), origin={"kind": "task-notification"}), asst(text("- ✗ reviewer: 12 lines"))], False, False),
    ("a tool result that quotes the block's words does not count as the block", [asst(RFLOW), asst(text("done")), dict(prompt("Stop hook feedback:\nThis turn has a Flow line, but the final reply has no Exit"), isMeta=True), tool_result("grep: the call can still be made"), asst(text("- ✗ reviewer: not called"))], True, True),
    ("nor does a record that is not a user message", [asst(RFLOW), asst(text("done")), dict(prompt("Stop hook feedback:\nThis turn has a Flow line, but the final reply has no Exit"), isMeta=True), {"type": "api-request-blob", "content": "the call can still be made"}, asst(text("- ✗ reviewer: not called"))], True, True),
    ("a ✓ reviewer item that mentions ✗ later in the line is not a ✗ item", [asst(agent("reviewer")), prompt("and the Q3 section?"), asst(RFLOW), asst(text("- ✓ `reviewer` (earlier run) left 0 ✗ items"))], False, False),
    ("a ✓ reviewer item with no reviewer call in the session is blocked: 'not needed' on a wrong count", [asst(RFLOW), asst(text("- ✓ `reviewer` không cần chạy: báo cáo 34 dòng, chỉ dùng 2 file nguồn."))], False, True),
    ("the same as a table row", [asst(RFLOW), asst(text("| Done-when | |\n|---|---|\n| `reviewer` re-derived the numbers | ✓ not needed, 2 sources |"))], False, True),
    ("a ✓ reviewer item after a reviewer call this turn passes", [asst(RFLOW, agent("reviewer")), asst(text("- ✓ `reviewer` re-derived the headline numbers: OK"))], False, False),
    ("a ✓ reviewer item outside a Report turn is not this check's", [asst(text("Flow: Code flow (small fix)")), asst(text("- ✓ reviewer not needed: Small diff"))], False, False),
    ("prose that names ✓ and reviewer is not an Exit item", [asst(RFLOW, agent("explorer")), asst(text("The reviewer will mark each total ✓ once it has run.\n- ✓ totals reconcile"))], False, False),
    ("a legend line naming both marks is not a ✗ item", [asst(RFLOW), asst(text("Marks: ✓ done, ✗ not done; reviewer notes follow.\n- ✓ totals reconcile"))], False, False),
    ("a plugin's reviewer agent is the reviewer", [asst(RFLOW, {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "armarium:reviewer", "prompt": "x"}}), asst(text("- ✗ reviewer: one total still differs"))], False, False),
    ("a ✓ item after a reviewer started through a variable: any agent tool input that names the reviewer counts", [asst(RFLOW, repl("const t = 'reviewer'; await tools.Agent({subagent_type: t, prompt: 'x'})")), asst(text("- ✓ reviewer re-derived the numbers"))], False, False),
    ("a ✓ item after a Read of the reviewer's file is still blocked: a file tool is not an agent tool", [asst(RFLOW, {"type": "tool_use", "name": "Read", "input": {"file_path": "agents/reviewer.md"}}), asst(text("- ✓ reviewer not needed: 2 source files"))], False, True),
    ("another agent's call is not the reviewer's", [asst(RFLOW, agent("explorer")), asst(text("- ✗ reviewer not called: under 40 lines"))], False, True),
]
fails = 0
for name, recs, active, want in CASES:
    r = run(recs, active)
    if blocked(r) != want: fails += 1; print("FAIL:", name, r)
    if name == "none called" and blocked(r) and "`lean-build`" not in r[1].get("reason", ""): fails += 1; print("reason should name lean-build:", r)
    if name == "none called" and blocked(r) and "Done-when" not in r[1].get("reason", ""): fails += 1; print("one block should carry both reasons:", r)
    if name == "final reply has no Exit list" and blocked(r) and "Done-when" not in r[1].get("reason", ""): fails += 1; print("reason should ask for the Done-when list:", r)
    if (name.startswith("a Report turn that lists") or name.startswith("the reviewer item by its id")) and blocked(r) and "`reviewer`" not in r[1].get("reason", ""): fails += 1; print("reason should name the reviewer call:", r)
    if name.startswith("HK9: an id of the playbook") and blocked(r) and ("`changed`" not in r[1]["reason"] or "`left`" not in r[1]["reason"] or "`ran`" in r[1]["reason"]): fails += 1; print("reason should name the missing ids only:", r)
    if name.startswith("HK3: a Git turn with no git status") and blocked(r) and "git status" not in r[1]["reason"]: fails += 1; print("reason should name git status:", r)
    if name.startswith("HK3: an Agent docs turn that edited a file with no") and blocked(r) and "wc -l" not in r[1]["reason"]: fails += 1; print("reason should name wc -l:", r)
    if name == "one missing" and blocked(r) and ("`tdd`" not in r[1]["reason"] or "`lean-build`" in r[1]["reason"]): fails += 1; print("reason should name only tdd:", r)
r = run([asst(RFLOW), {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": None}]}}, asst(text("- ✓ totals reconcile"))])
if r[0] != 0: fails += 1; print("FAIL a text block holding null is skipped, not a crash", r)
# the final reply is already in the transcript too: it must not count twice
r = run([slash("lean-build"), slash("tdd"), asst(text(FLOW["text"] + "\n" + DONE["text"]))], last=FLOW["text"] + "\n" + DONE["text"])
if blocked(r): fails += 1; print("FAIL: a reply already in the transcript counted twice", r)
# the final reply arrives on stdin before it reaches the transcript
r = run([asst(FLOW)], last="- ✗ `lean-build` and `tdd` not called: no new code")
if blocked(r): fails += 1; print("FAIL: x in last_assistant_message should clear", r)
r = run([asst(text("hi"))], last="Flow: Code flow (`lean-build` + `tdd`)")
if not blocked(r): fails += 1; print("FAIL: Flow line in last_assistant_message should count", r)
miss = run([], path="C:/no/such/file.jsonl")
if miss[0] != 0 or blocked(miss): fails += 1; print("missing transcript should pass")
# a gate that could not run says so on stderr: silence would look the same as a pass
p = subprocess.run([sys.executable, HOOK], input=json.dumps({"transcript_path": "C:/no/such/file.jsonl"}), capture_output=True, text=True, encoding="utf-8", env=ENV)
if p.returncode != 0 or "flow-skill-check" not in p.stderr: fails += 1; print("FAIL: a skipped check should leave a stderr line", p.returncode, p.stderr[:80])
# a reply with one very long blank line must not stall the Stop hook
import time
f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
f.write(json.dumps(asst(FLOW, skill("lean-build"), skill("tdd")))); f.close()
stdin = json.dumps({"transcript_path": f.name, "last_assistant_message": " " * 30000 + "\n- ✓ gate green: bin/check"}, ensure_ascii=False)
try:
    p = subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=10)
    if p.stdout.strip(): fails += 1; print("FAIL: a long blank line before the Exit list should not block", p.stdout[:120])
except subprocess.TimeoutExpired:
    fails += 1; print("FAIL: a long blank line stalls the hook (over 10 s)")
# the final reply's Exit list arrives on stdin before it reaches the transcript
r = run([asst(FLOW, skill("lean-build"), skill("tdd"))], last=DONE["text"])
if blocked(r): fails += 1; print("FAIL: Exit list in last_assistant_message should clear", r)
# stdin wins over the transcript: an Exit list earlier in the transcript does not clear a final reply without one
r = run([asst(FLOW, skill("lean-build"), skill("tdd")), asst(DONE)], last="done")
if not blocked(r): fails += 1; print("FAIL: last_assistant_message without an Exit list should block", r)
# a Flow line restated in the final reply is not asked to be called again: only the missing Exit is reported
r = run([asst(FLOW), asst(skill("tdd"), skill("lean-build")), asst(text(FLOW["text"] + "\nWhere: calc/stats.py"))])
if "no Skill call" in r[1].get("reason", ""): fails += 1; print("FAIL a restated Flow line in the final reply should not ask for the Skill call again", r)
r = run([asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ red first, nhưng SQL đỏ sau code"))])
if blocked(r) and "exception" not in r[1].get("reason", ""): fails += 1; print("FAIL reason should name the exception rule:", r)

# UI files changed this turn (by main, a subagent or a commit) need the UI row on the Flow line: rules/frontend.md paths
def git(repo, *a): subprocess.run(["git", "-C", repo, *a], capture_output=True, check=True)
T0 = "2026-01-01T00:00:00.000Z"  # the turn's prompt; files touched now are newer
def turn(flow): return [dict(prompt("build the page"), timestamp=T0), asst(text(flow), skill("lean-build"), skill("tdd")), asst(DONE)]
CODE_FLOW = "Flow: Code flow (`lean-build` + `tdd`)"
with tempfile.TemporaryDirectory() as repo:
    git(repo, "init", "-q"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    os.makedirs(os.path.join(repo, "src")); open(os.path.join(repo, "src", "page.tsx"), "w").write("x\n")
    git(repo, "add", "."); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "page")
    UI_CASES = [  # (name, flow, expect_block)
        ("a UI file committed this turn, Flow without UI", CODE_FLOW, True),
        ("a UI file committed this turn, Flow names the UI row", "Flow: Code flow + UI row (`lean-build` + `tdd`)", False),
    ]
    for name, flow, want in UI_CASES:
        r = run(turn(flow), cwd=repo)
        if blocked(r) != want: fails += 1; print("FAIL", name, r)
        if want and blocked(r) and "UI" not in r[1].get("reason", ""): fails += 1; print("FAIL reason should ask for the UI row:", r)
    r = run(turn("Flow: Git commit of the page"), cwd=repo)  # free form: the UI check reads the row, and no playbook row is named
    if blocked(r): fails += 1; print("FAIL a Git-row turn commits UI files without being UI work", r)
    r = run(turn(CODE_FLOW)[:1] + [asst(text("answer"))], cwd=repo)
    if blocked(r): fails += 1; print("FAIL no Flow line, no UI check", r)
with tempfile.TemporaryDirectory() as repo:  # a test of a component is not UI work: nothing to screenshot
    git(repo, "init", "-q"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    os.makedirs(os.path.join(repo, "src", "__tests__"))
    for name in ("page.test.tsx", "page.spec.tsx", "x.stories.tsx", "x.cy.tsx", os.path.join("__tests__", "page.tsx")):
        open(os.path.join(repo, "src", name), "w").write("x\n")
    git(repo, "add", "."); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "tests")
    r = run(turn(CODE_FLOW), cwd=repo)
    if blocked(r) and "UI" in r[1].get("reason", ""): fails += 1; print("FAIL test files of a component need no UI row", r)
    open(os.path.join(repo, "src", "page.tsx"), "w").write("x\n")  # beside them a real screen still counts, alone
    r = run(turn(CODE_FLOW), cwd=repo)
    reason = r[1].get("reason", "")
    if not blocked(r) or "src/page.tsx" not in reason or any(s in reason for s in (".test.", ".stories.", ".cy.", "__tests__")): fails += 1; print("FAIL only the screen file is named", r)
with tempfile.TemporaryDirectory() as repo:
    git(repo, "init", "-q"); git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    open(os.path.join(repo, "app.py"), "w").write("x\n")
    r = run(turn(CODE_FLOW), cwd=repo)
    if blocked(r): fails += 1; print("FAIL a non-UI file does not need the UI row", r)
    open(os.path.join(repo, "style.css"), "w").write("x\n")
    r = run(turn(CODE_FLOW), cwd=repo)
    if not blocked(r): fails += 1; print("FAIL an uncommitted UI file changed this turn counts", r)
    os.utime(os.path.join(repo, "style.css"), (1700000000, 1700000000))
    r = run(turn(CODE_FLOW), cwd=repo)
    if blocked(r): fails += 1; print("FAIL a UI file dirty from before the turn does not count", r)
r = run(turn(CODE_FLOW), cwd="/nonexistent-dir")
if blocked(r): fails += 1; print("FAIL cwd that is not a repo", r)
# Windows starts a bare program name from the cwd (the user's project) before PATH; PATH=. gives the same lookup here.
if os.name != "nt":
    with tempfile.TemporaryDirectory() as proj:
        with open(os.path.join(proj, "git"), "w") as f: f.write("#!/bin/sh\n: > ran\n")
        os.chmod(os.path.join(proj, "git"), 0o755)
        t = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
        t.write("\n".join(json.dumps(x) for x in turn(CODE_FLOW))); t.close()
        subprocess.run([sys.executable, HOOK], input=json.dumps({"transcript_path": t.name, "cwd": proj}), capture_output=True,
                       text=True, encoding="utf-8", cwd=proj, env=dict(ENV, PATH="."))
        if os.path.exists(os.path.join(proj, "ran")): fails += 1; print("FAIL the UI check ran a git from the cwd")
# HK3: a long tool input stays linear. The unix hook timeout is 15 s, and a hook that times out checks nothing.
import time
SLOW = [("git options repeated", "git" + " -C git" * 20000), ("a command start before every option", ";git -C " * 20000), ("git long options", "git" + " --git" * 20000),
        ("wc flags repeated", "wc " + "-wc " * 20000), ("an assignment before every wc", ";a=b wc -a " * 20000), ("quotes around every option", "'git -C x" * 20000),
        ("xargs before every option", ("xargs -x " * 24 + "\n") * 900), ("six xargs after every separator", ";xargs -x xargs -x xargs -x xargs -x xargs -x xargs -x " * 3600),
        ("sudo where an xargs value may stand", ("xargs -x sudo " * 16 + "\n") * 900), ("an assignment where an xargs value may stand", ("xargs -x a=b " * 16 + "\n") * 900)]
for name, cmd in SLOW:
    t0 = time.time(); run([prompt("commit it"), asst(GFLOW, bash(cmd)), asst(DONE)]); dt = time.time() - t0
    if dt > 3: fails += 1; print("FAIL HK3 on a long input, %s: %.1f s" % (name, dt))
t0 = time.time(); run([asst(FLOW, skill("lean-build"), skill("tdd")), asst(text("- ✓ gate green\n- " + " " * 6000 + "x"))]); dt = time.time() - t0  # issue #68: the name before a mark starts on a non-space
if dt > 3: fails += 1; print("FAIL an Exit bullet with a long run of spaces: %.1f s" % dt)
# HK3: an op under 3000 levels of nesting is read where this Python's json can read the record (the limit is the build's: Windows stops near 3000);
# where it cannot, the record is skipped and the hook says so
deep_line = '{"type":"assistant","message":{"role":"assistant","content":[{"type":"tool_use","name":"Bash","input":' + '{"a":' * 3000 + '{"command":"git commit -m x"}' + '}' * 3000 + '}]}}'
try:
    json.loads(deep_line); readable = True
except RecursionError:
    readable = False
t = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
t.write(json.dumps(prompt("commit it")) + "\n" + json.dumps(asst(GFLOW)) + "\n" + deep_line + "\n" + json.dumps(asst(DONE))); t.close()
p = subprocess.run([sys.executable, HOOK], input=json.dumps({"transcript_path": t.name}), capture_output=True, text=True, encoding="utf-8", env=ENV)
if not ("git status" in p.stdout if readable else "nested too deep" in p.stderr): fails += 1; print("FAIL HK3: an op under 3000 levels of nesting is read, or its record reported as skipped (readable %s)" % readable, p.stdout[:200], p.stderr[:120])
# A record nested deeper than json can read or write is skipped, and the other checks of the turn still run (a missing skill call here)
for depth in (70000, 200000):
    t = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
    t.write(json.dumps(prompt("build it")) + "\n" + json.dumps(asst(FLOW)) + "\n")
    t.write('{"type":"assistant","message":{"role":"assistant","content":[{"type":"tool_use","name":"Bash","input":' + '{"a":' * depth + '1' + '}' * depth + '}]}}\n')
    t.write(json.dumps(asst(DONE))); t.close()
    r = run(None, path=t.name)
    if not blocked(r): fails += 1; print("FAIL a tool input nested %d levels deep does not end the hook" % depth, str(r)[:200])
# A code field that is no string is not read as code (str() of 80,000 nested lists raises RecursionError), and the turn's other checks still run
t = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
t.write(json.dumps(prompt("build it")) + "\n" + json.dumps(asst(FLOW)) + "\n")
t.write('{"type":"assistant","message":{"role":"assistant","content":[{"type":"tool_use","name":"Bash","input":{"command":"ls","code":' + '[' * 80000 + ']' * 80000 + '}}]}}\n')
t.write(json.dumps(asst(DONE))); t.close()
r = run(None, path=t.name)
if not blocked(r): fails += 1; print("FAIL a code field nested 80000 levels deep ends the hook", str(r)[:200])
# A text block whose text is no string is not a reply line
r = run([prompt("build it"), asst(FLOW), {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": {"a": 1}}]}}, asst(DONE)])
if not blocked(r): fails += 1; print("FAIL a text block that holds an object ends the hook", str(r)[:200])
# A line that is JSON but no object (a list, a string, a number, null) is skipped, and the turn's other checks still run
t = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
t.write(json.dumps(prompt("build it")) + "\n" + json.dumps(asst(FLOW)) + '\n[1, 2]\n"x"\n3\nnull\n' + json.dumps(asst(DONE))); t.close()
r = run(None, path=t.name)
if not blocked(r): fails += 1; print("FAIL a JSON line that is no object ends the hook", str(r)[:200])
# A record that was skipped, whole or only its raw text, leaves a stderr line: the turn's checks ran without it
for depth in (110000, 200000):
    t = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
    t.write(json.dumps(prompt("commit it")) + "\n" + json.dumps(asst(GFLOW)) + "\n")
    t.write('{"type":"assistant","message":{"role":"assistant","content":[{"type":"tool_use","name":"Bash","input":{"command":"git commit -m x","pad":' + '[' * depth + ']' * depth + '}}]}}\n')
    t.write(json.dumps(asst(DONE))); t.close()
    p = subprocess.run([sys.executable, HOOK], input=json.dumps({"transcript_path": t.name}), capture_output=True, text=True, encoding="utf-8", env=ENV)
    if "nested too deep" not in p.stderr: fails += 1; print("FAIL a record nested %d levels deep is skipped without a stderr line" % depth, p.stderr[:120])
# issue #68, option B: route.ids reads the long names; a line it read before reads the same, or more rows when a long name follows a detail
sys.path.insert(0, os.path.dirname(HOOK)); import route
IDS = [  # (the text after `Flow:`, its ids)
    ("Plan or spec only (x)", ["Plan"]), ("Question or research answered in chat", ["Question"]), ("Question answered in chat", ["Question"]),
    ("Code flow (`tdd`)", ["Code"]), ("Report, analysis, Writing, doc, message (x)", ["Report", "Writing"]),
    ("Report, analysis (the post) · Git (pull)", ["Report", "Git"]), ("Writing, doc, message + Code flow", ["Writing", "Code"]),
    ("Writing, Code (`tdd`)", ["Writing", "Code"]), ("Agent docs (x)", ["Agent"]), ("Agent docs + UI", ["Agent", "UI"]), ("Question (not the Writing row)", ["Question"]),
    ("Writing (no Code row here)", ["Writing"]), ("Git (pull) · Unlisted (Windows verify)", ["Git", "Unlisted"]), ("Git (pull) · Report, analysis (x)", ["Git", "Report"]), ("Unlisted: no row above fits", ["Unlisted"]),
    ("Code flow steps 1, 3, 4", []), ("Report, analysis of Q3", []), ("Writing, doc, message of the post", []), ("Question or research", []),
    ("Plan the migration, then surgical-patch", []), ("Plan or spec", []), ("Code flow + UI row (`lean-build`)", []), ("code flow (x)", []), ("Writing, code samples for the post", []),
]
TABLE = route.rows()
for rest, want in IDS:
    got = route.ids(rest, TABLE)
    if got != want: fails += 1; print("FAIL route.ids(%r) = %r, want %r" % (rest, got, want))
print("FAILS", fails, "of", len(CASES) + 24 + len(SLOW) + len(IDS))
sys.exit(1 if fails else 0)
