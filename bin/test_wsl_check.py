"""Self-test for bin/wsl-check: python3 -I bin/test_wsl_check.py
Runs it with --print on a throwaway repo, so no WSL is needed: the script it would run and the patch it would apply."""
import os, re, subprocess, sys, tempfile

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wsl-check")
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}  # under pre-commit, GIT_INDEX_FILE names the real index
fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name, "" if ok else str(detail)[:300])


def git(repo, *a):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True,
                          text=True, env=ENV).stdout


repo = os.path.realpath(tempfile.mkdtemp())  # the long form git prints: mkdtemp can return an 8.3 name (RUNNER~1) on Windows
with open(os.path.join(repo, "a.txt"), "w", newline="\n") as f:
    f.write("one\n")
git(repo, "init", "-q"); git(repo, "add", "."); git(repo, "commit", "-q", "-m", "base")
with open(os.path.join(repo, "a.txt"), "w", newline="\n") as f:
    f.write("two\n")
with open(os.path.join(repo, "new.py"), "w", newline="\n") as f:
    f.write("print(1)\n")
with open(os.path.join(repo, "hook"), "w", newline="\n") as f:
    f.write("#!/bin/sh\n")
os.chmod(os.path.join(repo, "hook"), 0o755)  # Linux and macOS read the bit from the file
git(repo, "add", "--chmod=+x", "hook")  # Windows (core.filemode false) keeps it only in the index
status = git(repo, "status", "--porcelain")
p = subprocess.run([sys.executable, TOOL, "--repo", repo, "--print"], capture_output=True, text=True, env=ENV)
out = p.stdout
check("--print exits 0", p.returncode == 0, p.stdout + p.stderr)
m = re.search(r"^# patch: (.+)$", out, re.M)
patch = open(m.group(1), encoding="utf-8").read() if m and os.path.isfile(m.group(1)) else ""
check("the patch holds the tracked edit", "-one" in patch and "+two" in patch, patch)
check("the patch holds the untracked file", "new.py" in patch and "+print(1)" in patch, patch)
check("a file staged executable stays executable", re.search(r"b/hook\nnew file mode 100755", patch), patch)
check("the index and work tree are as they were", git(repo, "status", "--porcelain") == status, git(repo, "status", "--porcelain"))
check("the script fetches HEAD of the checkout into a native clone", "fetch" in out and "HEAD" in out and "clone" in out, out)
check("the script applies the patch, then runs bin/check --repo-only", out.find("git apply") < out.find("bin/check --repo-only") and "git apply" in out, out)
check("the script warns when jq is missing", "command -v jq" in out, out)
drive = "/mnt/" + repo[0].lower() + repo[2:].replace("\\", "/") if re.match(r"^[A-Za-z]:", repo) else repo
check("a Windows path is given as its /mnt path", drive in out, (drive, out))
if m:
    os.remove(m.group(1))
p = subprocess.run([sys.executable, TOOL, "--repo", os.path.join(repo, "nope"), "--print"], capture_output=True, text=True, env=ENV)
check("not a git repo: exit 2 with a message", p.returncode == 2 and "wsl-check:" in p.stderr, (p.returncode, p.stderr))
print("FAILS", fails)
sys.exit(1 if fails else 0)
