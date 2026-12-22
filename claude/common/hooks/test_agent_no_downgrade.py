"""Self-test for agent-no-downgrade: python3 -I ~/.claude/hooks/test_agent_no_downgrade.py
Uses the agent files beside the hooks (repo or ~/.claude), under a temp HOME (reviewer=opus, worker=sonnet, oracle=fable, explorer=haiku)."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "agent-no-downgrade")  # the hook beside this test, not the installed one
# The hook reads ~/.claude/agents: point HOME at a temp one holding the agents beside these hooks (repo: claude/common/agents;
# installed: ~/.claude/agents), so the test runs where nothing is installed yet.
home = tempfile.mkdtemp()
shutil.copytree(os.path.join(HERE, "..", "agents"), os.path.join(home, ".claude", "agents"))
ENV = dict(os.environ, HOME=home, USERPROFILE=home)

BLOCK = [
    {"subagent_type": "reviewer", "model": "haiku"},
    {"subagent_type": "reviewer", "model": "claude-haiku-5-5"},
    {"subagent_type": "reviewer", "model": "sonnet"},     # below its opus default, and no listed drop
    {"subagent_type": "oracle", "model": "haiku"},
]
ALLOW = [
    {"subagent_type": "reviewer"},
    {"subagent_type": "reviewer", "model": "opus"},
    {"subagent_type": "reviewer", "model": "claude-fable-5-2"},
    {"subagent_type": "worker", "model": "haiku"},       # listed drop: mechanical edits
    {"subagent_type": "worker", "model": "fable"},
    {"subagent_type": "oracle", "model": "opus"},        # listed drop: Fable limit exhausted
    {"subagent_type": "oracle", "model": "sonnet"},
    {"subagent_type": "explorer", "model": "haiku"},
    {"subagent_type": "general-purpose", "model": "sonnet"},  # no frontmatter: default unknown
    {"subagent_type": "Explore", "model": "haiku"},
    {"subagent_type": "no-such-agent", "model": "haiku"},
    {"subagent_type": "reviewer", "model": "inherit"},
    {"model": "haiku"},
]

def run(tool, inp, transcript=None, err=False):
    data = {"tool_name": tool, "tool_input": inp}
    if transcript is not None:
        data["transcript_path"] = transcript
    p = subprocess.run([sys.executable, HOOK], input=json.dumps(data), capture_output=True, text=True, env=ENV)
    return (p.returncode, p.stderr) if err else p.returncode


def transcript(name, *entries):
    """A transcript of assistant entries, each (model, effort); effort None writes no `effort` key. A str is a raw line."""
    path = os.path.join(home, name + ".jsonl")
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "hi"}}) + "\n")
        for e in entries:
            if isinstance(e, str):
                f.write(e + "\n")
                continue
            d = {"type": "assistant", "message": {"model": e[0], "role": "assistant", "content": []}}
            if e[1] is not None:
                d["effort"] = e[1]
            f.write(json.dumps(d) + "\n")
    return path


SYN = ("<synthetic>", None)
FABLE_HIGH = transcript("fable-high", ("claude-fable-5-2", "high"))
REVIEW = {"subagent_type": "reviewer"}
# (name, tool_input, transcript_path, exit code, text the block message must hold)
EFFORT = [
    ("fable / high, no effort", REVIEW, FABLE_HIGH, 2, 'effort: "high"'),
    ("the effort block cites agent-tuning.md", REVIEW, FABLE_HIGH, 2, 'Pass `effort: "high"` (agent-tuning.md)'),
    ("fable / high, effort below", dict(REVIEW, effort="medium"), FABLE_HIGH, 2, 'effort: "high"'),
    ("fable / high, effort high", dict(REVIEW, effort="high"), FABLE_HIGH, 0, ""),
    ("fable / high, effort above", dict(REVIEW, effort="xhigh"), FABLE_HIGH, 0, ""),
    ("opus / xhigh, effort high", dict(REVIEW, effort="high"), transcript("opus-xhigh", ("claude-opus-5-5", "xhigh")), 2, 'effort: "xhigh"'),
    ("opus / medium keeps the default", REVIEW, transcript("opus-medium", ("claude-opus-5-5", "medium")), 0, ""),
    ("sonnet / high keeps the default", REVIEW, transcript("sonnet-high", ("claude-sonnet-5-5", "high")), 0, ""),
    ("haiku / high keeps the default", REVIEW, transcript("haiku-high", ("claude-haiku-5-5", "high")), 0, ""),
    ("no effort field in the transcript", REVIEW, transcript("no-effort", ("claude-fable-5-2", None)), 0, ""),
    ("last entry synthetic, fable / high before it", REVIEW, transcript("syn-last", ("claude-fable-5-2", "high"), SYN, SYN), 2, 'effort: "high"'),
    ("the last real entry counts, not an older one", REVIEW, transcript("newest", ("claude-fable-5-2", "high"), ("claude-sonnet-5-5", "high"), SYN), 0, ""),
    # the shape of the call in session bdcc6056 (armarium-audits #66): description, prompt and subagent_type only
    ("shape of bdcc6056", {"description": "Re-derive the numbers", "prompt": "Read the report", "subagent_type": "reviewer"},
     transcript("bdcc6056", SYN, ("claude-fable-5-2", "high"), SYN, ("claude-fable-5-2", "high"), SYN, SYN), 2, 'effort: "high"'),
    ("no transcript_path", REVIEW, None, 0, ""),
    ("transcript_path is no string", REVIEW, 7, 0, ""),
    ("transcript missing", REVIEW, os.path.join(home, "none.jsonl"), 0, ""),
    ("caller effort unknown", REVIEW, transcript("turbo", ("claude-fable-5-2", "turbo")), 0, ""),
    ("caller effort no string", REVIEW, transcript("list-effort", json.dumps({"type": "assistant", "effort": ["high"], "message": {"model": "claude-fable-5-2"}})), 0, ""),
    ("call effort unknown", dict(REVIEW, effort="turbo"), FABLE_HIGH, 0, ""),
    ("call effort no string", dict(REVIEW, effort=["low"]), FABLE_HIGH, 0, ""),
    ("lines that are no entry are skipped", REVIEW, transcript("junk", ("claude-fable-5-2", "high"), "not json", "[1, 2]", '"assistant"',
     json.dumps({"type": "assistant", "message": "text"}), json.dumps({"type": "assistant", "message": {"model": 5}, "effort": "low"})), 2, 'effort: "high"'),
    ("another agent is judged as today", {"subagent_type": "worker"}, FABLE_HIGH, 0, ""),
    ("another agent, listed drop", {"subagent_type": "worker", "model": "haiku"}, FABLE_HIGH, 0, ""),
    ("model drop still blocks at the right effort", dict(REVIEW, effort="high", model="haiku"), FABLE_HIGH, 2, "per-call model"),
    ("model raise at the right effort", dict(REVIEW, effort="high", model="fable"), FABLE_HIGH, 0, ""),
    ("model raise does not excuse the effort", dict(REVIEW, model="fable"), FABLE_HIGH, 2, 'effort: "high"'),
    ("oracle under fable / high, no effort", {"subagent_type": "oracle"}, FABLE_HIGH, 2, '`oracle` would run at medium. Pass `effort: "high"`'),
    ("oracle, effort high", {"subagent_type": "oracle", "effort": "high"}, FABLE_HIGH, 0, ""),
    ("oracle under sonnet / high keeps its default", {"subagent_type": "oracle"}, transcript("sonnet-high-2", ("claude-sonnet-5-5", "high")), 0, ""),
    ("oracle, listed drop at the right effort", {"subagent_type": "oracle", "model": "opus", "effort": "high"}, FABLE_HIGH, 0, ""),
    ("oracle, listed drop does not excuse the effort", {"subagent_type": "oracle", "model": "opus"}, FABLE_HIGH, 2, 'effort: "high"'),
    ("oracle, a drop that is not listed", {"subagent_type": "oracle", "model": "haiku", "effort": "high"}, FABLE_HIGH, 2, "per-call model"),
    ("the message names reviewer", REVIEW, FABLE_HIGH, 2, "`reviewer` would run at medium"),
    ("call effort in another case, below", dict(REVIEW, effort=" Medium"), FABLE_HIGH, 2, 'effort: "high"'),
    ("call effort in another case, equal", dict(REVIEW, effort="HIGH"), FABLE_HIGH, 0, ""),
    ("caller effort in another case", REVIEW, transcript("upper", ("claude-fable-5-2", "High")), 2, 'effort: "high"'),
    ("a path open() rejects does not hide a model drop", dict(REVIEW, model="haiku"), "a\x00b", 2, "per-call model"),
    ("a path open() rejects passes at the default", REVIEW, "a\x00b", 0, ""),
]

fails = 0
for i in BLOCK:
    if run("Agent", i) != 2: fails += 1; print("SHOULD BLOCK:", i)
for i in ALLOW:
    if run("Agent", i) != 0: fails += 1; print("SHOULD ALLOW:", i)
if run("Bash", {"command": "ls"}) != 0: fails += 1; print("non-Agent tool should pass")
if run("Task", {"subagent_type": "reviewer", "model": "haiku"}) != 2: fails += 1; print("the Task tool name is the same tool: SHOULD BLOCK")
for name, inp, path, want, text in EFFORT:
    rc, stderr = run("Agent", inp, path, err=True)
    if rc != want or text not in stderr: fails += 1; print("EFFORT %s: exit %s, want %s with %r: %s" % (name, rc, want, text, stderr.strip()[:160]))
# Windows starts the hook with python.exe directly, where stdin can decode as cp1252: the input is UTF-8 whatever the locale.
raw = json.dumps({"tool_name": "Agent", "tool_input": {"subagent_type": "reviewer", "model": "haiku", "description": "xem lại lỗi ề"}}, ensure_ascii=False).encode("utf-8")
p = subprocess.run([sys.executable, HOOK], input=raw, capture_output=True, env=dict(ENV, PYTHONIOENCODING="cp1252"))
if p.returncode != 2: fails += 1; print("SHOULD BLOCK with a cp1252 stdin and UTF-8 input, got exit", p.returncode)
print("FAILS", fails, "of", len(BLOCK) + len(ALLOW) + 3 + len(EFFORT))
sys.exit(1 if fails else 0)
