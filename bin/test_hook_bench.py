"""Self-test for bin/hook-bench: python3 -I bin/test_hook_bench.py
Times throwaway settings whose hooks sleep, so the expected wall time is known."""
import json, os, re, shutil, subprocess, sys, tempfile

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hook-bench")
fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name, "" if ok else str(detail)[:400])


tmp = tempfile.mkdtemp()
seen = os.path.join(tmp, "seen")


def hook(code):  # exec form, as the Windows settings write it: no shell between Claude Code and the program
    return {"type": "command", "command": sys.executable, "args": ["-c", code]}


NAP = 1.0 if os.environ.get("CI") else 0.4  # seconds a hook sleeps: long beside a Python start on a busy runner, so parallel and serial stay apart; shorter locally
SLEEP = "import time; time.sleep(%s)" % NAP
RECORD = "import json, sys; d = json.load(sys.stdin); open(%r, 'a').write(d['tool_name'] + ' ' + d['tool_input']['command'] + ' ' + d['tool_use_id'] + chr(10))" % seen
settings = {"hooks": {"PreToolUse": [
    {"matcher": "Bash|PowerShell", "hooks": [hook(SLEEP), hook(SLEEP), hook(RECORD)]},
    {"matcher": "Read", "hooks": [hook("import time; time.sleep(%s)" % (3 * NAP))]}],
    "SessionStart": [{"hooks": [hook(SLEEP)]}]}}
path = os.path.join(tmp, "settings.json")
with open(path, "w") as f:
    json.dump(settings, f)


def run(*args):
    p = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout + p.stderr


rc, out = run(path, "--runs", "3", "--command", "git status", "--id", "repl_1")
m = re.search(r"median (\d+) ms", out)
ms = int(m.group(1)) if m else -1
check("exit 0 and a median", rc == 0 and m, out)
check("the event's hooks start together: two hooks of NAP take about NAP, not 2 NAP", 950 * NAP <= ms < 1800 * NAP, out)
check("a hook under another matcher does not run (it sleeps 3 NAP)", ms < 2500 * NAP, out)
check("the line names the file and its hook count", path in out and "3 hooks" in out, out)
lines = open(seen).read().splitlines() if os.path.exists(seen) else []
check("each run hands the hooks the payload (warm-up + 3 runs)", len(lines) == 4 and set(lines) == {"Bash git status repl_1"}, lines)
rc, out = run(path, "--event", "SessionStart", "--runs", "2")
check("an event with no matcher runs its hooks", rc == 0 and "1 hooks" in out, out)
rc, out = run(path, path, "--runs", "2")
check("several files: one line each", rc == 0 and out.count("median") == 2, out)
rc, out = run(os.path.join(tmp, "nope.json"))
check("a missing file exits 2", rc == 2 and "hook-bench:" in out, (rc, out))
with open(os.path.join(tmp, "badre.json"), "w") as f:
    json.dump({"hooks": {"PreToolUse": [{"matcher": "Bash(", "hooks": [hook("pass")]}]}}, f)
rc, out = run(os.path.join(tmp, "badre.json"))
check("a matcher that is no regex exits 2 with its name", rc == 2 and "Bash(" in out and "Traceback" not in out, (rc, out))
rc, out = run(path, "--tool", "Write")
check("no hook for the tool exits 2", rc == 2 and "no PreToolUse hook" in out, (rc, out))
if shutil.which("bash"):
    with open(os.path.join(tmp, "shell.json"), "w") as f:
        json.dump({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "cat > /dev/null; exit 0"}]}]}}, f)
    rc, out = run(os.path.join(tmp, "shell.json"), "--runs", "2")
    check("a command string runs under bash", rc == 0 and "1 hooks" in out, out)
shutil.rmtree(tmp, ignore_errors=True)
print("FAILS", fails)
sys.exit(1 if fails else 0)
