"""Self-test for update-skills.py: python3 -I test_update_skills.py
Each case runs the script as a process with a stub npx first on PATH and HOME in a throwaway dir; nothing is installed."""
import importlib.util, json, os, subprocess, sys, tempfile

if os.name == "nt":  # the stub npx is a script with a shebang; Windows would find the real npx.cmd and install for real
    print("skip: the stub npx needs a unix shell"); sys.exit(0)

HERE = os.path.dirname(os.path.abspath(__file__))
UPDATE = os.path.join(HERE, "update-skills.py")
spec = importlib.util.spec_from_file_location("update_skills", UPDATE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)  # main() runs only as __main__
SKILLS = mod.SKILLS
ALL = [n for names in SKILLS.values() for n in names]
# The stub writes the lock as skills@1.11.0 does: one entry per added skill, commit and updatedAt fresh on every add,
# and a -s name the source lacks is skipped with exit 0 (seen in a sandbox run of npx skills@latest add).
STUB = r'''#!/usr/bin/env python3
import json, os, sys, time
a = sys.argv[1:]
open(os.path.join(os.environ["HOME"], "args"), "a").write(" ".join(a) + "\n")
src, names = a[3], a[a.index("-s") + 1:a.index("-a")]
if src == os.environ["FAIL_SRC"]:
    print("Installation failed"); sys.exit(1)
lock = os.path.join(os.environ["HOME"], ".agents", ".skill-lock.json")
data = json.load(open(lock)) if os.path.exists(lock) else {"skills": {}, "version": 3}
for n in names:
    if n != os.environ["DROPPED"]:
        data["skills"][n] = {"commit": "new1234aaaa", "source": src, "updatedAt": str(time.time_ns())}
os.makedirs(os.path.dirname(lock), exist_ok=True)
json.dump(data, open(lock, "w"))
'''

fails = 0
def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print("FAIL", name, "got", repr(got)[:300], "want", repr(want)[:300])


def run(fail_src="", dropped="", installed=False):
    """installed: a lock from an earlier run holds every skill, commit old1234, so a skipped skill keeps its old entry."""
    home = tempfile.mkdtemp()
    stub = os.path.join(home, "bin")
    os.mkdir(stub)
    with open(os.path.join(stub, "npx"), "w") as f:
        f.write(STUB)
    os.chmod(os.path.join(stub, "npx"), 0o755)
    if installed:
        os.makedirs(os.path.join(home, ".agents"))
        with open(os.path.join(home, ".agents", ".skill-lock.json"), "w") as f:
            json.dump({"skills": {n: {"commit": "old1234aaaa", "updatedAt": "1"} for n in ALL}, "version": 3}, f)
    env = dict(os.environ, HOME=home, FAIL_SRC=fail_src or "-none-", DROPPED=dropped or "-none-",
               PATH=stub + os.pathsep + os.environ["PATH"])
    p = subprocess.run([sys.executable, "-I", UPDATE], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=60)
    args = open(os.path.join(home, "args")).read().splitlines() if os.path.exists(os.path.join(home, "args")) else []
    return p.returncode, p.stdout, args


src = "mattpocock/skills"
code, out, args = run()
check("S1 fresh install: exit 0", code, 0)
check("S1 one add per source", len(args), len(SKILLS))
check("S1 add command for a source", ("-y skills@latest add %s -g -y -s %s -a claude-code github-copilot opencode pi --no-telemetry" % (src, " ".join(SKILLS[src]))) in args, True)
check("S1 source line shows the commits", "%s: %d skills, ? -> new1234" % (src, len(SKILLS[src])) in out, True)

code, out, args = run(installed=True)
check("S4 update of an install: exit 0", code, 0)
check("S4 source line shows old -> new", "%s: %d skills, old1234 -> new1234" % (src, len(SKILLS[src])) in out, True)

code, out, args = run(fail_src=src)
check("S2 one source fails: exit 1", code, 1)
check("S2 FAILED line names the source", "%s: FAILED Installation failed" % src in out, True)
check("S2 the other sources still ran", len(args), len(SKILLS))

code, out, args = run(dropped=ALL[0])
check("S3 a skill the add skipped on a fresh install: exit 1", code, 1)
check("S3 missing line names it", ("missing: " + ALL[0]) in out, True)

code, out, args = run(dropped=ALL[0], installed=True)
check("S5 a skill the add skipped on an install (old entry stays): exit 1", code, 1)
check("S5 missing line names it", ("missing: " + ALL[0]) in out, True)

print("%d failures" % fails if fails else "ok")
sys.exit(1 if fails else 0)
