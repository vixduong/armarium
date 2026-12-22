"""Self-test for bin/verify_windows_install.py: python3 -I bin/test_verify_windows_install.py
Runs the script on a throwaway HOME and reads only the lines of the checks under test: nothing is installed there, so the others fail.
With no PowerShell on PATH the script dies at its last check, the install.ps1 dry run, after it printed the lines read here."""
import os, re, shutil, subprocess, sys, tempfile

BIN = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(BIN, "verify_windows_install.py")
COMMON = os.path.join(os.path.dirname(BIN), "claude", "common")
INSTALL = os.path.join(os.path.dirname(BIN), "claude", "windows", "install.ps1")
fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name, str(detail)[:160])


home = tempfile.mkdtemp()
dot = os.path.join(home, ".claude")
for d in ("agents", "rules"):
    shutil.copytree(os.path.join(COMMON, d), os.path.join(dot, d))
for name, text in (("settings.json", "{}"), ("CLAUDE.md", ""), ("agents/tester.md", "cut from the repo, still installed\n")):
    with open(os.path.join(dot, name), "w") as f:
        f.write(text)
def verify():
    p = subprocess.run([sys.executable, "-I", TOOL], capture_output=True, text=True, env=dict(os.environ, HOME=home, USERPROFILE=home))
    return p.stdout.splitlines(), p.stderr
out, err = verify()
ships = [l for l in out if "repo ships" in l]

check("a file the repo no longer ships is named", "FAIL agents: only files the repo ships (extra: tester.md)" in ships, ships or p.stderr[-160:])
check("a folder that matches the repo passes", "ok   rules: only files the repo ships" in ships, ships)
SHELLS = "CLAUDE.md: Two shells line under ## Tools"
check("a CLAUDE.md without the Two shells line fails", "FAIL " + SHELLS in out, [l for l in out if SHELLS in l] or err[-160:])

# CLAUDE.md as install.ps1 patches it, with CRLF line endings as a Windows checkout has them
ps1 = open(INSTALL, encoding="utf-8").read()
frm = re.search(r"^\$patchFrom = '((?:[^']|'')*)'", ps1, re.M)
to = re.search(r"^\$patchTo += '((?:[^']|'')*)'", ps1, re.M)
md = open(os.path.join(COMMON, "CLAUDE.md"), encoding="utf-8").read()
ok = bool(frm and to and frm[1].replace("''", "'") in md)
check("install.ps1's patch target is in CLAUDE.md", ok, (frm and frm[1]) or "no $patchFrom = '...' line in install.ps1")
if ok:
    with open(os.path.join(dot, "CLAUDE.md"), "w", encoding="utf-8", newline="") as f:
        f.write(md.replace(frm[1].replace("''", "'"), to[1].replace("''", "'").replace("{NL}", "\n")).replace("\n", "\r\n"))
    out, err = verify()
    check("a CLAUDE.md that install.ps1 patched passes", "ok   " + SHELLS in out, [l for l in out if SHELLS in l] or err[-160:])

print("FAILS %d" % fails if fails else "all passed")
sys.exit(1 if fails else 0)
