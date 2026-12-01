"""Self-test for bash_gate.py, the one process for the Bash (and on Windows PowerShell) PreToolUse bans: python -I test_bash_gate.py
Runs the gate as Claude Code does (JSON on stdin; exit code, stdout, stderr) from a temp folder holding it and the hooks it runs.
Windows passes the CLI to run (rtk hook claude, through run_cli_hook.py); unix calls it with no argv, the two bans only."""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.path.join(HERE, "..", "..", "windows", "hooks")  # repo layout: run_cli_hook.py is Windows-only; installed, every hook sits in HERE
hooks = tempfile.mkdtemp()
for name in ("bash_gate.py", "bash-ban-raw-tools.py", "run_cli_hook.py", "bash-ban-shell-writes", "path_only.py"):
    src = os.path.join(HERE, name)
    shutil.copy(src if os.path.exists(src) else os.path.join(WINDOWS, name), hooks)
GATE = os.path.join(hooks, "bash_gate.py")
bare = tempfile.mkdtemp()  # a unix install: no run_cli_hook.py, and the bans' rtk probe is run-cli-hook beside them
for name in ("bash_gate.py", "bash-ban-raw-tools.py", "bash-ban-shell-writes", "path_only.py"):
    shutil.copy(os.path.join(hooks, name), bare)
BARE = os.path.join(bare, "bash_gate.py")
full = tempfile.mkdtemp()  # an untouched Windows install for the no-argv cases (the fail-open cases below overwrite a ban in hooks)
for name in ("bash_gate.py", "bash-ban-raw-tools.py", "run_cli_hook.py", "bash-ban-shell-writes", "path_only.py"):
    shutil.copy(os.path.join(hooks, name), full)
tmp = tempfile.mkdtemp()
# rtk must not resolve: empty PATH, every probe dir under tmp. The stand-in CLI is python itself (CCT_PY_BIN).
BASE = {"PATH": "", "USERPROFILE": tmp, "APPDATA": tmp, "LOCALAPPDATA": tmp, "TEMP": tmp, "TMP": tmp,
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
CLI_ENV = dict(BASE, CCT_PY_BIN=sys.executable)
CLI = ["py", "-c", "import sys; d = sys.stdin.read(); sys.stdout.write('ran:' + d); sys.exit(3 if 'exit3' in d else 0)"]


def gate(cmd, tool="Bash", env=CLI_ENV, raw=None, tid="toolu_01", agent=None, cli=CLI):
    d = {"tool_name": tool, "tool_use_id": tid, "tool_input": {"command": cmd}}
    if agent:
        d["agent_type"] = agent
    data = raw if raw is not None else json.dumps(d).encode()
    p = subprocess.run([sys.executable, GATE] + cli, input=data, capture_output=True, env=env, cwd=tmp, timeout=30)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


fails = 0
def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print("FAIL", name, "got", repr(got)[:300], "want", repr(want)[:300])


# rtk absent: the raw-tools ban blocks readers
rc, out, err = gate("cat a.txt", env=BASE, cli=["rtk", "hook", "claude"])
check("reader blocked when rtk is absent", (rc, "BLOCKED 'cat'" in err, out), (2, True, ""))
rc, out, err = gate("git status", env=BASE, cli=["rtk", "hook", "claude"])
check("rtk absent: allowed, nothing printed", (rc, out), (0, ""))
# the shell-writes ban
rc, out, err = gate("echo hi > f.txt")
check("shell write blocked, CLI not run", (rc, "writes a file from Bash" in err, out), (2, True, ""))
rc, out, err = gate("ls > out.txt", agent="reviewer")
check("read-only agent: its own message", (rc, "reviewer is read-only" in err), (2, True))
# both ban: both messages, as two parallel hooks gave
rc, out, err = gate("cat a > b.txt", env=BASE, cli=["rtk", "hook", "claude"])
check("both bans block: both messages", (rc, "BLOCKED 'cat'" in err, "writes a file from Bash" in err), (2, True, True))
check("shell-writes runs first: it does no I/O, so a stalled PATH probe cannot hold it up", err.index("writes a file") < err.index("BLOCKED 'cat'"), True)
# nothing blocks: the CLI gets the same stdin; its stdout and exit code pass through
rc, out, err = gate("git status")
check("allowed: CLI ran with the whole input", (rc, out.startswith("ran:{") and '"git status"' in out), (0, True))
rc, out, err = gate("exit3")
check("CLI exit code passes through", (rc, out.startswith("ran:")), (3, True))
rc, out, err = gate("git status", tid="repl_6f1c2d")
check("REPL call skips the CLI", (rc, out), (0, ""))
fake_rtk = os.path.join(tmp, "rtk-fake.exe")
open(fake_rtk, "w").close()
if os.name == "nt":  # unix resolves rtk with run-cli-hook: its cases are at the end
    rc, out, err = gate("cat a.txt", env=dict(CLI_ENV, CCT_RTK_BIN=fake_rtk))
    check("rtk resolves: a reader goes to the CLI", (rc, out.startswith("ran:")), (0, True))
# traceback is imported only when a ban crashes: on Python 3.14 it pulls in _colorize, dataclasses and inspect, ~40 ms a call
p = subprocess.run([sys.executable, "-X", "importtime", GATE] + CLI, input=json.dumps({"tool_name": "Bash", "tool_use_id": "repl_1",
                   "tool_input": {"command": "git status"}}).encode(), capture_output=True, env=CLI_ENV, cwd=tmp, timeout=30)
check("allowed call: traceback not imported", (p.returncode, bool(re.search(rb"\|\s+traceback\s*$", p.stderr, re.M))), (0, False))
# PowerShell: raw-tools applies, shell-writes does not (Bash only)
rc, out, err = gate("Get-Content f", tool="PowerShell", env=BASE, cli=["rtk", "hook", "claude"])
check("PowerShell reader blocked", rc, 2)
rc, out, err = gate("echo hi > f.txt", tool="PowerShell")
check("PowerShell write is not shell-writes' call", (rc, out.startswith("ran:")), (0, True))
# unlock file: named by the gate's parent PID, as each hook did on its own
rc, out, err = gate("touch bash-raw-unlock-1")
check("naming the unlock file blocks", (rc, "names the unlock file" in err), (2, True))
# fail open
rc, out, err = gate("", raw=b"{nope")
check("bad JSON: no block", rc in (0,), True)
with open(os.path.join(hooks, "bash-ban-raw-tools.py"), "w") as f:
    f.write("raise RuntimeError('boom')\n")
rc, out, err = gate("git status")
check("a ban that crashes lets the call through to the CLI", (rc, out.startswith("ran:")), (0, True))
check("a crashed ban says so on stderr, as its own failing hook did", "RuntimeError: boom" in err, True)
rc, out, err = gate("echo hi > f.txt")
check("the other ban still blocks", rc, 2)
with open(os.path.join(hooks, "bash-ban-raw-tools.py"), "w") as f:
    f.write("print('noise')\n")
rc, out, err = gate("git status")
check("a ban's stdout does not reach Claude Code", out.startswith("ran:"), True)

# No argv (the unix settings): the two bans only, and no run_cli_hook.py needed
def run_at(path, cmd, env, argv=()):
    d = {"tool_name": "Bash", "tool_use_id": "toolu_01", "tool_input": {"command": cmd}}
    p = subprocess.run([sys.executable, path] + list(argv), input=json.dumps(d).encode(), capture_output=True, env=env, cwd=tmp, timeout=30)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


POSIX_ENV = {"PATH": "/usr/bin:/bin", "HOME": tmp}
NOARGV_ENV = POSIX_ENV if os.name != "nt" else dict(BASE, CCT_RTK_BIN=fake_rtk)  # rtk resolves on Windows
stub = os.path.join(bare, "run-cli-hook")
def set_stub(code):
    with open(stub, "w", newline="\n") as f:
        f.write("#!/bin/sh\nexit %d\n" % code)
    os.chmod(stub, 0o755)
if os.name != "nt":
    set_stub(0)  # rtk resolves
rc, out, err = run_at(BARE, "git status", NOARGV_ENV)
check("no argv: allowed, nothing printed, no CLI module needed", (rc, out, err), (0, "", ""))
rc, out, err = run_at(BARE, "echo hi > f.txt", NOARGV_ENV)
check("no argv: shell write blocked", (rc, "writes a file from Bash" in err), (2, True))
# the pipe rule (cases of the bash hook this replaces on unix), rtk resolving
for cmd, want in (("grep x f | head -5", 2), ("cat f |head", 2), ("rg x | tail", 2), ("grep x f | head-foo", 0),
                  ("grep x f | headx", 0), ("grep x f | head_x", 0), ("cat f", 0), ("git log | head -5\ncat notes.txt", 0),
                  ("\n  grep x f | head -5", 2)):
    rc, out, err = run_at(BARE if os.name != "nt" else os.path.join(full, "bash_gate.py"), cmd, NOARGV_ENV)  # Windows resolves rtk with run_cli_hook.py
    check("no argv, pipe rule: %r" % cmd, rc, want)
    if rc == 2:
        check("pipe message names the replacement on its first line: %r" % cmd, err.splitlines()[0].startswith("BLOCKED") and "ctx_execute" in err.splitlines()[0], True)
crash = tempfile.mkdtemp()
for name in ("bash_gate.py", "bash-ban-shell-writes", "path_only.py"):
    shutil.copy(os.path.join(bare, name), crash)
with open(os.path.join(crash, "bash-ban-raw-tools.py"), "w") as f:
    f.write("raise RuntimeError('boom')\n")
rc, out, err = run_at(os.path.join(crash, "bash_gate.py"), "git status", NOARGV_ENV)
check("no argv, a ban that crashes: allowed, its traceback on stderr", (rc, "RuntimeError: boom" in err), (0, True))

if os.name != "nt":  # the unix paths of bash-ban-raw-tools.py
    set_stub(1)
    rc, out, err = run_at(BARE, "cat a.txt", POSIX_ENV)
    check("posix: rtk does not resolve (run-cli-hook --which exits 1): reader blocked", (rc, "BLOCKED 'cat'" in err), (2, True))
    os.chmod(stub, 0o644)
    rc, out, err = run_at(BARE, "cat a.txt", POSIX_ENV)
    check("posix: run-cli-hook cannot start: reader blocked, as the bash hook did", rc, 2)
    os.remove(stub)
    rc, out, err = run_at(BARE, "cat a.txt", POSIX_ENV)
    check("posix: no run-cli-hook beside the ban: reader blocked", rc, 2)
    unlock = "/tmp/bash-raw-unlock-%d" % os.getpid()  # the gate's parent is this test, as Claude Code is the hook's
    open(unlock, "w").close()
    try:
        rc, out, err = run_at(BARE, "cat a.txt", POSIX_ENV)
        check("posix: the unlock file in /tmp lets a reader through", rc, 0)
    finally:
        os.remove(unlock)
    # the 2-line shim that keeps an install whose settings still call ~/.claude/hooks/bash-ban-raw-tools
    shim = os.path.join(bare, "bash-ban-raw-tools")
    shutil.copy(os.path.join(HERE, "..", "..", "unix", "hooks", "bash-ban-raw-tools"), shim)
    p = subprocess.run(["/bin/sh", shim], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "cat a.txt"}}).encode(),
                       capture_output=True, env=POSIX_ENV, timeout=30)
    check("posix: the bash-ban-raw-tools shim runs the Python ban", (p.returncode, b"BLOCKED 'cat'" in p.stderr), (2, True))
    # an armarium-links install: the shim is a link into the repo, and the .py may not be linked yet (next SessionStart)
    linked = tempfile.mkdtemp()
    os.symlink(os.path.realpath(os.path.join(HERE, "..", "..", "unix", "hooks", "bash-ban-raw-tools")), os.path.join(linked, "bash-ban-raw-tools"))
    p = subprocess.run(["/bin/sh", os.path.join(linked, "bash-ban-raw-tools")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "cat a.txt"}}).encode(),
                       capture_output=True, env=POSIX_ENV, timeout=30)
    check("posix: shim linked into the repo, no .py beside the link: the repo's ban runs", (p.returncode, b"BLOCKED 'cat'" in p.stderr), (2, True))
    alone = tempfile.mkdtemp()
    shutil.copy(os.path.join(HERE, "..", "..", "unix", "hooks", "bash-ban-raw-tools"), alone)
    p = subprocess.run(["/bin/sh", os.path.join(alone, "bash-ban-raw-tools")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git status"}}).encode(),
                       capture_output=True, env=POSIX_ENV, timeout=30)
    check("posix: shim with no ban to run: exit 0, never a block of every call", p.returncode, 0)
print("ok" if not fails else "%d failed" % fails)
sys.exit(1 if fails else 0)
