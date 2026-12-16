"""Self-test for update-plugins.py: python3 -I test_update_plugins.py
Each case runs the script as a process against a throwaway plugin dir with a fixture hooks file; the real ~/.claude/plugins is never read."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UPDATE = os.path.join(HERE, "update-plugins.py")

fails = 0
TMPS = []
def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print("FAIL", name, "got", repr(got)[:300], "want", repr(want)[:300])


def tmpdir():
    d = tempfile.mkdtemp()
    TMPS.append(d)
    return d


# a throwaway plugins dir holding one context-mode install
ROOT_VAR = "$" + "{CLAUDE_PLUGIN_ROOT}"
CMD = 'node "%s/hook.mjs" --agent claude-code' % ROOT_VAR
WRAPPED_CMD = 'node "/old/bin/ctx-repl-pass.mjs" "%s/hook.mjs" --agent claude-code' % ROOT_VAR  # left by the removed pass
def hooks_json(cmd=CMD):
    return {"hooks": {ev: [{"matcher": "^(Read)$", "hooks": [{"type": "command", "command": cmd if ev != "SessionStart" else CMD, "timeout": 5}]}]
                      for ev in ("PreToolUse", "PostToolUse", "PostToolUseFailure", "SessionStart")}}


def plugins_dir(hooks=None, extra=()):
    d = os.path.join(tmpdir(), "plugins")
    root = os.path.join(d, "cache", "context-mode", "context-mode", "9.9.9")
    os.makedirs(os.path.join(root, "hooks"))
    with open(os.path.join(root, "hooks", "claude-code.json"), "w", newline="\n") as f:
        json.dump(hooks or hooks_json(), f, indent=2)
        f.write("\n")
    plugins = {"context-mode@context-mode": [{"installPath": root, "version": "9.9.9"}]}
    plugins.update({i: [{"installPath": os.path.join(d, i), "version": "1"}] for i in extra})
    write_installed(d, plugins)
    return d, os.path.join(root, "hooks", "claude-code.json")


def write_installed(d, plugins):
    with open(os.path.join(d, "installed_plugins.json"), "w") as f:
        json.dump({"version": 2, "plugins": plugins}, f)


def add_installs(d, plugin_id, *paths):
    with open(os.path.join(d, "installed_plugins.json")) as f:
        data = json.load(f)
    data["plugins"][plugin_id] = [{"installPath": p, "version": "v"} for p in paths]
    write_installed(d, data["plugins"])


def update(d, *args, env=None, stdin=None, pass_env=None):
    if env is None:
        env = {k: v for k, v in os.environ.items() if k != "ARMARIUM_CTX_REPL_PASS"}
        if pass_env is not None:
            env["ARMARIUM_CTX_REPL_PASS"] = pass_env
    p = subprocess.run([sys.executable, "-I", UPDATE, "--plugins-dir", d, *args], capture_output=True, text=True, env=env, stdin=stdin)
    return p.returncode, p.stdout + p.stderr


def read(path):
    with open(path, "rb") as f:
        return f.read()


TOOL = ("PreToolUse", "PostToolUse", "PostToolUseFailure")
def hooks_of(hj):
    got = json.loads(read(hj))["hooks"]
    return ([got[e][0]["hooks"][0]["command"] for e in TOOL], [got[e][0]["hooks"][0]["timeout"] for e in TOOL],
            got["SessionStart"][0]["hooks"][0]["command"], got["SessionStart"][0]["hooks"][0]["timeout"])

d, hj = plugins_dir()
rc, out = update(d, "--no-update")
check("U9 commands stay the plugin's own, tool events timeout 30, SessionStart untouched",
      (rc, "patched" in out, hooks_of(hj)), (0, True, ([CMD] * 3, [30] * 3, CMD, 5)))
once = read(hj)
rc, out = update(d, "--no-update")
check("U9 second run: unchanged, bytes unchanged", (rc, "unchanged" in out, read(hj) == once), (0, True, True))

d, hj = plugins_dir()
rc, out = update(d, "--no-update", pass_env="1")
check("U14 ARMARIUM_CTX_REPL_PASS=1 no longer wraps", (rc, hooks_of(hj)[0]), (0, [CMD] * 3))

d, hj = plugins_dir(hooks_json(WRAPPED_CMD))
rc, out = update(d, "--no-update")
check("U10 a command left wrapped goes back to the plugin's own", (rc, "patched" in out, hooks_of(hj)), (0, True, ([CMD] * 3, [30] * 3, CMD, 5)))

wrapped30 = hooks_json(WRAPPED_CMD)
for ev in TOOL:
    wrapped30["hooks"][ev][0]["hooks"][0]["timeout"] = 30  # as the old script left it: only the unwrap is owed
d, hj = plugins_dir(wrapped30)
rc, out = update(d, "--no-update")
check("U10b wrapped with timeout 30 already: still unwrapped", (rc, "patched" in out, hooks_of(hj)[0]), (0, True, [CMD] * 3))

d, hj = plugins_dir()
os.remove(hj)
rc, out = update(d, "--no-update")
check("U13 an install without hooks/claude-code.json: WARNING, exit 1, no traceback", (rc, "WARNING" in out, "Traceback" in out), (1, True, False))

odd = hooks_json()
odd["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = 'node "%s/other.mjs"' % ROOT_VAR
d, hj = plugins_dir(odd)
before = read(hj)
rc, out = update(d, "--no-update")
check("U4 unknown command shape: WARNING, exit 1, file unchanged", (rc, "WARNING" in out, read(hj) == before), (1, True, True))

if os.name != "nt":
    def stub_claude(fail_id=None):
        """A claude on PATH that logs its argv to $ARGV_LOG, logs 'pipe' to $STDIN_LOG when its stdin is a pipe, and fails for fail_id."""
        bindir = tmpdir()
        with open(os.path.join(bindir, "claude"), "w", newline="\n") as f:
            f.write('#!/bin/sh\n[ -p /dev/stdin ] && echo pipe >> "$STDIN_LOG"\necho "$@" >> "$ARGV_LOG"\n'
                    + ('[ "$*" = "plugin update %s" ] && exit 1\n' % fail_id if fail_id else "") + "exit 0\n")
        os.chmod(os.path.join(bindir, "claude"), 0o755)
        logs = tmpdir()
        return dict(os.environ, PATH=bindir + os.pathsep + os.environ["PATH"], ARGV_LOG=os.path.join(logs, "argv"), STDIN_LOG=os.path.join(logs, "stdin"))

    def run_with_open_stdin(d, env):
        r, w = os.pipe()  # a stdin that never reaches EOF: a claude that reads it would hang
        try:
            return update(d, env=env, stdin=r)
        finally:
            os.close(r); os.close(w)

    def logged(env, name):
        return open(env[name]).read().split("\n") if os.path.exists(env[name]) else []

    d, hj = plugins_dir(extra=("other@x",))
    env = stub_claude()
    rc, out = run_with_open_stdin(d, env)
    check("U5 marketplace update first, then one update per installed id, no stdin",
          (logged(env, "ARGV_LOG"), logged(env, "STDIN_LOG")),
          (["plugin marketplace update", "plugin update context-mode@context-mode", "plugin update other@x", ""], []))

    d, hj = plugins_dir(extra=("other@x",))
    env = stub_claude(fail_id="context-mode@context-mode")
    rc, out = run_with_open_stdin(d, env)
    check("U6 one failed update: the rest still run, context-mode step runs, exit 1",
          (rc, logged(env, "ARGV_LOG")[-2], "FAILED" in out, "patched" in out), (1, "plugin update other@x", True, True))


# step 3: old cached versions. cache/<marketplace>/<plugin>/<version>; .in_use/<pid> holds {"pid": N}
def version_dir(path, pid=None):
    os.makedirs(path)
    with open(os.path.join(path, "file"), "w") as f:
        f.write("x" * 1000)
    if pid is not None:
        os.makedirs(os.path.join(path, ".in_use"))
        with open(os.path.join(path, ".in_use", str(pid)), "w") as f:
            json.dump({"pid": pid}, f)
    return path


def cleanup_case():
    d, _ = plugins_dir()
    return d, os.path.join(d, "cache", "context-mode", "context-mode")


d, cd = cleanup_case()
old = version_dir(os.path.join(cd, "0.0.1"))
rc, out = update(d, "--no-update")
check("P1 old sibling removed, installed one stays", (rc, os.path.exists(old), os.path.exists(os.path.join(cd, "9.9.9")), "removed" in out), (0, False, True, True))

d, cd = cleanup_case()
live, dead = version_dir(os.path.join(cd, "0.0.2"), os.getpid()), version_dir(os.path.join(cd, "0.0.1"))
rc, out = update(d, "--no-update")
check("P2 sibling in use by a live pid stays, the other goes", (rc, os.path.exists(live), os.path.exists(dead)), (0, True, False))

if os.name != "nt":
    d, cd = cleanup_case()
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    finished = version_dir(os.path.join(cd, "0.0.1"), child.pid)
    rc, out = update(d, "--no-update")
    check("P3 sibling whose pid has finished is removed", (rc, os.path.exists(finished)), (0, False))

d, cd = cleanup_case()
old = version_dir(os.path.join(cd, "0.0.1"))
outside = version_dir(os.path.join(d, "elsewhere", "1"))  # ../elsewhere/2 from cache: three parts, like a cached version
add_installs(d, "other@x", version_dir(os.path.join(d, "elsewhere", "2")))
rc, out = update(d, "--no-update")
check("P4 an installPath outside cache: its siblings stay; cache siblings go", (rc, os.path.exists(outside), os.path.exists(old)), (0, True, False))

d, cd = cleanup_case()
mp = os.path.join(d, "cache", "m", "multi")
one, two, three = version_dir(os.path.join(mp, "1")), version_dir(os.path.join(mp, "2")), version_dir(os.path.join(mp, "3"))
add_installs(d, "multi@m", one, two)
rc, out = update(d, "--no-update")
check("P5 an id with two installPaths: both stay, a third goes", (rc, os.path.exists(one), os.path.exists(two), os.path.exists(three)), (0, True, True, False))

if os.name != "nt":
    d, cd = cleanup_case()
    target = version_dir(os.path.join(tmpdir(), "target"))
    link, dead = os.path.join(cd, "link"), version_dir(os.path.join(cd, "0.0.1"))
    os.symlink(target, link)
    rc, out = update(d, "--no-update")
    check("P6 a symlink sibling and its target stay, a plain sibling goes",
          (rc, os.path.islink(link), os.path.exists(os.path.join(target, "file")), os.path.exists(dead)), (0, True, True, False))

for t in TMPS:
    shutil.rmtree(t, ignore_errors=True)
print("ok" if not fails else "%d failed" % fails)
sys.exit(1 if fails else 0)
