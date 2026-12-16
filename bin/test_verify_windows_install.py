"""Self-test for bin/verify_windows_install.py: python3 -I bin/test_verify_windows_install.py
Runs the script on a throwaway HOME and reads only the lines of the checks under test: nothing is installed there, so the others fail.
Skips where no PowerShell is on PATH, since the script ends on an install.ps1 dry run."""
import os, shutil, subprocess, sys, tempfile

BIN = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(BIN, "verify_windows_install.py")
COMMON = os.path.join(os.path.dirname(BIN), "claude", "common")
fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name, str(detail)[:160])


if not (shutil.which("pwsh") or shutil.which("powershell")):
    print("skip: no PowerShell on PATH")
    sys.exit(0)

home = tempfile.mkdtemp()
dot = os.path.join(home, ".claude")
for d in ("agents", "rules"):
    shutil.copytree(os.path.join(COMMON, d), os.path.join(dot, d))
for name, text in (("settings.json", "{}"), ("CLAUDE.md", ""), ("agents/tester.md", "cut from the repo, still installed\n")):
    with open(os.path.join(dot, name), "w") as f:
        f.write(text)
p = subprocess.run([sys.executable, "-I", TOOL], capture_output=True, text=True, env=dict(os.environ, HOME=home, USERPROFILE=home))
ships = [l for l in p.stdout.splitlines() if "repo ships" in l]

check("a file the repo no longer ships is named", "FAIL agents: only files the repo ships (extra: tester.md)" in ships, ships or p.stderr[-160:])
check("a folder that matches the repo passes", "ok   rules: only files the repo ships" in ships, ships)

print("FAILS %d" % fails if fails else "all passed")
sys.exit(1 if fails else 0)
