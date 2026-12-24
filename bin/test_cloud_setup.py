"""Self-test for claude/cloud/setup.sh: python3 -I bin/test_cloud_setup.py
Runs the script on a throwaway HOME with a stub `claude` first on PATH, so nothing is installed and no network is used.
Run 1, a settings.json already there and a claude that works: common/ and unix/ land in ~/.claude; settings.json gets only the
example's PreToolUse hooks and ponytail level and keeps its other key; each plugin the example turns on is added from its
marketplace repo, and one it turns off is not; the two ponytail flags are written: band hidden, no statusline offer.
Run 2, no settings.json and a claude that reads stdin and fails: still exit 0, the hooks are there, every plugin was tried."""
import json, os, shutil, subprocess, sys, tempfile

if sys.platform == "win32":  # a cloud VM is Linux; Windows installs with claude/windows/install.ps1
    print("skip on Windows"); sys.exit(0)
if not shutil.which("jq"):
    print("skip: no jq"); sys.exit(0)
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "claude", "cloud", "setup.sh")
EXAMPLE = json.load(open(os.path.join(REPO, "claude", "unix", "settings.example.json"), encoding="utf-8"))
HOOKS = {"PreToolUse": EXAMPLE["hooks"]["PreToolUse"]}
ADDS, CALLS = [], []
for key, on in EXAMPLE["enabledPlugins"].items():
    if on:
        ADDS.append("plugin marketplace add " + EXAMPLE["extraKnownMarketplaces"][key.split("@")[1]]["source"]["repo"])
        CALLS += [ADDS[-1], "plugin install " + key]


def run(stub, files):
    """files: {path under ~/.claude: text}, written before the script runs. -> exit code, ~/.claude, the stub's calls"""
    home = tempfile.mkdtemp()
    dot, stubs, calls = os.path.join(home, ".claude"), os.path.join(home, "stubs"), os.path.join(home, "calls")
    os.makedirs(stubs)
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(dot, rel)), exist_ok=True)
        with open(os.path.join(dot, rel), "w") as f:
            f.write(text.replace("{DOT}", dot))
    with open(os.path.join(stubs, "claude"), "w") as f:
        f.write('#!/bin/sh\necho "$*" >> "%s"\n%s\n' % (calls, stub))
    os.chmod(os.path.join(stubs, "claude"), 0o755)
    p = subprocess.run(["bash", SCRIPT], input="", capture_output=True, text=True, env={"HOME": home, "PATH": stubs + os.pathsep + os.environ["PATH"]})
    return p.returncode, dot, open(calls).read().splitlines() if os.path.exists(calls) else []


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

rc, dot, ran = run("", {"settings.json": '{"kept": 1}'})
got = load(dot, "settings.json")
check("exit 0", rc == 0, rc)
check("common/ is copied", os.path.isfile(os.path.join(dot, "CLAUDE.md")) and os.path.isdir(os.path.join(dot, "agents")))
check("unix/ is copied", os.path.isfile(os.path.join(dot, "statusline-command.sh")))
check("a copied hook is executable", os.access(os.path.join(dot, "hooks", "agent-no-downgrade"), os.X_OK))
check("settings.json: the example's PreToolUse hooks and nothing else under hooks", got.get("hooks") == HOOKS, got.get("hooks"))
check("settings.json: the example's ponytail level and nothing else under env", got.get("env") == {"PONYTAIL_DEFAULT_MODE": EXAMPLE["env"]["PONYTAIL_DEFAULT_MODE"]}, got.get("env"))
check("settings.json: its other key is kept, and no other example key comes in", sorted(got) == ["env", "hooks", "kept"], sorted(got))
check("each plugin the example turns on: marketplace added, then installed; none that it turns off", CALLS and ran == CALLS, ran)
flag = os.path.join(dot, ".ponytail-band")
check("ponytail's band is hidden: .ponytail-band reads off", os.path.isfile(flag) and open(flag).read().strip() == "off")
check("the flag that stops ponytail's statusline offer exists", os.path.isfile(os.path.join(dot, ".ponytail-statusline-nudged")))
shutil.rmtree(os.path.dirname(dot), ignore_errors=True)

rc, dot, ran = run("cat >/dev/null\nexit 1", {})
check("no settings.json, claude fails: exit 0", rc == 0, rc)
check("no settings.json, claude fails: the hooks are still written", load(dot, "settings.json").get("hooks") == HOOKS, load(dot, "settings.json"))
check("no settings.json, claude fails: every plugin is tried, though the stub reads stdin", ran == ADDS, ran)
shutil.rmtree(os.path.dirname(dot), ignore_errors=True)
sys.exit(1 if fails else 0)
