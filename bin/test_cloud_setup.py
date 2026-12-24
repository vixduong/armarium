"""Self-test for claude/cloud/setup.sh: python3 -I bin/test_cloud_setup.py
Runs the script on a throwaway HOME with stubs of `claude` and `npx` first on PATH, so nothing is installed and no network is used.
Run 1, a settings.json already there and a claude that works: common/ and unix/ land in ~/.claude; settings.json gets only the
example's PreToolUse hooks, ponytail level and skillOverrides and keeps its other key; each plugin the example turns on is added
from its marketplace repo, and one it turns off is not; update-skills.py asks npx for each of its sources, and the npx stub
"installs" review-animations and migration; after that the example's two skill hooks run, and no other SessionStart hook does
(review-animations unlocked, migration patched); the two ponytail flags are written: band hidden, no statusline offer.
Run 2, no settings.json and a claude that reads stdin and fails: still exit 0, the hooks are there, every plugin was tried."""
import json, os, re, shutil, subprocess, sys, tempfile

if sys.platform == "win32":  # a cloud VM is Linux; Windows installs with claude/windows/install.ps1
    print("skip on Windows"); sys.exit(0)
if not shutil.which("jq"):
    print("skip: no jq"); sys.exit(0)
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "claude", "cloud", "setup.sh")
EXAMPLE = json.load(open(os.path.join(REPO, "claude", "unix", "settings.example.json"), encoding="utf-8"))
SKILL_FILES = {}  # filled below, once PATCH is read
HOOKS = {"PreToolUse": EXAMPLE["hooks"]["PreToolUse"]}
SOURCES = re.findall(r'^    "([\w.-]+/[\w.-]+)": \[', open(os.path.join(REPO, "claude", "common", "bin", "update-skills.py"), encoding="utf-8").read(), re.M)
SKILL_SOURCES = (("emilkowalski/skills", "review-animations"), ("JuliusBrussee/caveman", "migration"))  # as in update-skills.py
PATCH = json.load(open(os.path.join(REPO, "claude", "common", "hooks", "skill_patches.json"), encoding="utf-8"))[0]
ADDS, CALLS = [], []
for key, on in EXAMPLE["enabledPlugins"].items():
    if on:
        ADDS.append("plugin marketplace add " + EXAMPLE["extraKnownMarketplaces"][key.split("@")[1]]["source"]["repo"])
        CALLS += [ADDS[-1], "plugin install " + key]


SKILL_FILES.update({"review-animations": "---\nname: review-animations\ndisable-model-invocation: true\n---\nbody\n",
                    "migration": "---\nname: migration\n---\n%s\n" % PATCH["after"]})


def run(stub, files):
    """files: {path under ~/.claude: text}, written before the script runs. -> exit code, ~/.claude, the calls of claude, of npx, stderr"""
    home = tempfile.mkdtemp()
    dot, stubs, calls, npx = os.path.join(home, ".claude"), os.path.join(home, "stubs"), os.path.join(home, "calls"), os.path.join(home, "npx-calls")
    os.makedirs(stubs)
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(dot, rel)), exist_ok=True)
        with open(os.path.join(dot, rel), "w") as f:
            f.write(text.replace("{DOT}", dot))
    with open(os.path.join(stubs, "claude"), "w") as f:
        f.write('#!/bin/sh\necho "$*" >> "%s"\n%s\n' % (calls, stub))
    for name, text in SKILL_FILES.items():
        os.makedirs(os.path.join(home, "upstream", name))
        with open(os.path.join(home, "upstream", name, "SKILL.md"), "w") as f:
            f.write(text)
    with open(os.path.join(stubs, "npx"), "w") as f:  # a real npx would install from the network; this one copies two skills in
        f.write('#!/bin/sh\necho "$*" >> "%s"\ncase "$*" in\n' % npx + "".join(
            '*"add %s "*) mkdir -p "$HOME/.claude/skills" && cp -R "$HOME/upstream/%s" "$HOME/.claude/skills/";;\n' % pair for pair in SKILL_SOURCES) + "esac\n")
    for name in ("claude", "npx"):
        os.chmod(os.path.join(stubs, name), 0o755)
    p = subprocess.run(["bash", SCRIPT], input="", capture_output=True, text=True, env={"HOME": home, "PATH": stubs + os.pathsep + os.environ["PATH"]})
    return p.returncode, dot, *(open(f).read().splitlines() if os.path.exists(f) else [] for f in (calls, npx)), p.stderr


def load(dot, rel):
    try:
        return json.load(open(os.path.join(dot, rel)))
    except (OSError, ValueError) as e:
        return {"unreadable": str(e)}


fails = 0
def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name, "" if ok else str(detail)[:160])

rc, dot, ran, npx, err = run("", {"settings.json": '{"kept": 1}'})
got = load(dot, "settings.json")
check("exit 0", rc == 0, rc)
check("common/ is copied", os.path.isfile(os.path.join(dot, "CLAUDE.md")) and os.path.isdir(os.path.join(dot, "agents")))
check("unix/ is copied", os.path.isfile(os.path.join(dot, "statusline-command.sh")))
check("a copied hook is executable", os.access(os.path.join(dot, "hooks", "agent-no-downgrade"), os.X_OK))
check("settings.json: the example's PreToolUse hooks and nothing else under hooks", got.get("hooks") == HOOKS, got.get("hooks"))
check("settings.json: the example's ponytail level and nothing else under env", got.get("env") == {"PONYTAIL_DEFAULT_MODE": EXAMPLE["env"]["PONYTAIL_DEFAULT_MODE"]}, got.get("env"))
check("settings.json: the example's skillOverrides", got.get("skillOverrides") == EXAMPLE["skillOverrides"], got.get("skillOverrides"))
check("settings.json: its other key is kept, and no other example key comes in", sorted(got) == ["env", "hooks", "kept", "skillOverrides"], sorted(got))
check("each plugin the example turns on: marketplace added, then installed; none that it turns off", CALLS and ran == CALLS, ran)
check("update-skills.py asks npx for each of its sources", SOURCES and all(any("skills@latest add " + s in c for c in npx) for s in SOURCES), npx)
skill = lambda name: open(os.path.join(dot, "skills", name, "SKILL.md")).read()
check("review-animations: the model may call it", "disable-model-invocation" not in skill("review-animations"), skill("review-animations"))
check("migration: the patch of skill_patches.json is in", PATCH["add"] in skill("migration"), skill("migration"))
check("of the example's SessionStart hooks, only the two skill ones run", err.count("+ bash -c ") == 2, [l for l in err.splitlines() if "bash -c" in l])
flag = os.path.join(dot, ".ponytail-band")
check("ponytail's band is hidden: .ponytail-band reads off", os.path.isfile(flag) and open(flag).read().strip() == "off")
check("the flag that stops ponytail's statusline offer exists", os.path.isfile(os.path.join(dot, ".ponytail-statusline-nudged")))
shutil.rmtree(os.path.dirname(dot), ignore_errors=True)

rc, dot, ran, npx, err = run("cat >/dev/null\nexit 1", {})
check("no settings.json, claude fails: exit 0", rc == 0, rc)
check("no settings.json, claude fails: the hooks are still written", load(dot, "settings.json").get("hooks") == HOOKS, load(dot, "settings.json"))
check("no settings.json, claude fails: every plugin is tried, though the stub reads stdin", ran == ADDS, ran)
shutil.rmtree(os.path.dirname(dot), ignore_errors=True)
sys.exit(1 if fails else 0)
