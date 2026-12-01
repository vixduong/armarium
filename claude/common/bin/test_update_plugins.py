"""Self-test for ctx-repl-pass.mjs and update-plugins.py: python3 -I test_update_plugins.py
Each case runs the script as a process against a throwaway plugin dir with fixture hooks; the real ~/.claude/plugins is never read."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WRAPPER = os.path.join(HERE, "ctx-repl-pass.mjs")
UPDATE = os.path.join(HERE, "update-plugins.py")
NODE = shutil.which("node")
if not NODE:  # both scripts run context-mode's hooks with node; without it there is nothing to run them on
    print("skip: node not on PATH"); sys.exit(0)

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


# ctx-repl-pass.mjs: the fixture hook logs each run to $MARKER, prints $HOOK_OUT $HOOK_REPEAT times and exits $HOOK_EXIT
tmp = tmpdir()
HOOK = os.path.join(tmp, "hook.mjs")
MARKER = os.path.join(tmp, "marker")
with open(HOOK, "w", newline="\n") as f:
    f.write(r'''import { appendFileSync } from "node:fs";
appendFileSync(process.env.MARKER, "ran " + process.argv.slice(2).join(" ") + "\n");
process.stdout.write((process.env.HOOK_OUT ?? "").repeat(Number(process.env.HOOK_REPEAT ?? 1)));
process.stderr.write("hook-err");
process.exitCode = Number(process.env.HOOK_EXIT ?? 0);
''')


def wrap(stdin, *args, **extra):
    if os.path.exists(MARKER):
        os.remove(MARKER)
    env = dict(os.environ, MARKER=MARKER, **{"HOOK_OUT": "HOOKOUT", "HOOK_EXIT": "3", "ARMARIUM_CTX_REPL_PASS": "1", **extra})
    env = {k: v for k, v in env.items() if v is not None}  # an extra set to None is removed
    p = subprocess.run([NODE, WRAPPER, HOOK, *args], input=stdin, capture_output=True, text=True, env=env)
    ran = open(MARKER).read() if os.path.exists(MARKER) else ""
    return p.returncode, p.stdout, p.stderr, ran


def event(name, tool, tool_id):
    return json.dumps({"hook_event_name": name, "tool_name": tool, "tool_use_id": tool_id})


check("W1 repl_ PreToolUse Read: silent, hook not run", wrap(event("PreToolUse", "Read", "repl_1")), (0, "", "", ""))
check("W2 repl_ PostToolUse: hook ran, stdout dropped", wrap(event("PostToolUse", "Read", "repl_1"), "--agent", "x"), (0, "", "", "ran --agent x\n"))
check("W3 toolu id: hook output and exit pass through", wrap(event("PreToolUse", "Read", "toolu_1")), (3, "HOOKOUT", "hook-err", "ran \n"))
check("W4 repl_ PreToolUse Bash passes through", wrap(event("PreToolUse", "Bash", "repl_1"))[:2], (3, "HOOKOUT"))
check("W5 stdin not JSON passes through", wrap("not json")[:2], (3, "HOOKOUT"))
check("W6 repl_ PostToolUseFailure: hook ran, stdout dropped", wrap(event("PostToolUseFailure", "Read", "repl_1")), (0, "", "", "ran \n"))
check("W8 pass env unset: a repl_ Read goes to the hook", wrap(event("PreToolUse", "Read", "repl_1"), ARMARIUM_CTX_REPL_PASS=None), (3, "HOOKOUT", "hook-err", "ran \n"))
check("W9 pass env 0: a repl_ Read goes to the hook", wrap(event("PreToolUse", "Read", "repl_1"), ARMARIUM_CTX_REPL_PASS="0"), (3, "HOOKOUT", "hook-err", "ran \n"))
big = wrap(event("PreToolUse", "Read", "toolu_1"), HOOK_OUT="0123456789", HOOK_REPEAT="200000")  # 2 MB, past spawnSync's 1 MB default
check("W7 a big hook output passes through whole", (big[0], len(big[1])), (3, 2000000))

# update-plugins.py: a throwaway plugins dir holding one context-mode install whose fixture hook acts as MODES says
ROOT_VAR = "$" + "{CLAUDE_PLUGIN_ROOT}"
CMD = 'node "%s/hook.mjs" --agent claude-code' % ROOT_VAR
HOOKS_JSON = {"hooks": {ev: [{"matcher": "^(Read)$", "hooks": [{"type": "command", "command": CMD, "timeout": 5}]}]
                        for ev in ("PreToolUse", "PostToolUse", "PostToolUseFailure", "SessionStart")}}
FIXTURE_HOOK = '''import { readFileSync } from "node:fs";
const call = JSON.parse(readFileSync(0, "utf8"));
%s
const acts = %s;
if (!acts) process.exit(0);
const out = call.hook_event_name === "PreToolUse"
  ? { permissionDecision: "deny", permissionDecisionReason: "big" }
  : { updatedToolOutput: "pointer" };
process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: call.hook_event_name, ...out } }));
'''
TOOLU = 'call.tool_use_id.startsWith("toolu_")'
MODES = {"all": ("", "true"), "toolu-only": ("", TOOLU), "none": ("", "false"),
         "repl-fails": ('if (call.tool_use_id.startsWith("repl_")) process.exit(1);', TOOLU),
         "repl-pre-only": ("", TOOLU + ' || call.hook_event_name === "PreToolUse"')}


def plugins_dir(mode, hooks=HOOKS_JSON, extra=(), settings=None):
    d = os.path.join(tmpdir(), "plugins")  # update-plugins.py reads settings.json beside the plugins dir
    if settings is not None:
        with open(os.path.join(os.path.dirname(d), "settings.json"), "w") as f:
            f.write(settings)
    root = os.path.join(d, "cache", "context-mode", "context-mode", "9.9.9")
    os.makedirs(os.path.join(root, "hooks"))
    with open(os.path.join(root, "hook.mjs"), "w", newline="\n") as f:
        f.write(FIXTURE_HOOK % MODES[mode])
    with open(os.path.join(root, "hooks", "claude-code.json"), "w", newline="\n") as f:
        json.dump(hooks, f, indent=2)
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
    if env is None:  # the caller's session may have the pass on: each case sets it, or it is off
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

d, hj = plugins_dir("all")
rc, out = update(d, "--no-update", pass_env="1")
want = 'node "%s" "%s/hook.mjs" --agent claude-code' % (WRAPPER.replace(os.sep, "/"), ROOT_VAR)
check("U1 pass on: three tool events wrapped with timeout 30, SessionStart untouched",
      (rc, "patched" in out, hooks_of(hj)), (0, True, ([want] * 3, [30] * 3, CMD, 5)))
once = read(hj)
rc, out = update(d, "--no-update", pass_env="1")
check("U1 second run: unchanged, bytes unchanged", (rc, "unchanged" in out, read(hj) == once), (0, True, True))
rc, out = update(d, "--no-update")
check("U10 pass off: a wrapped file goes back to the plugin's own command", (rc, "patched" in out, hooks_of(hj)), (0, True, ([CMD] * 3, [30] * 3, CMD, 5)))

d, hj = plugins_dir("all")
rc, out = update(d, "--no-update")
check("U9 pass off: commands stay the plugin's own, timeout 30", (rc, hooks_of(hj)), (0, ([CMD] * 3, [30] * 3, CMD, 5)))

d, hj = plugins_dir("all", settings=json.dumps({"env": {"ARMARIUM_CTX_REPL_PASS": "1"}}))
rc, out = update(d, "--no-update")
check("U11 pass on in settings.json env: wrapped", (rc, hooks_of(hj)[0]), (0, [want] * 3))

d, hj = plugins_dir("all", settings="{not json")
rc, out = update(d, "--no-update")
check("U12 settings.json that does not parse: WARNING, pass off", (rc, "WARNING" in out, hooks_of(hj)[0]), (0, True, [CMD] * 3))

d, hj = plugins_dir("all")
os.remove(hj)
rc, out = update(d, "--no-update")
check("U13 an install without hooks/claude-code.json: WARNING, exit 1, no traceback", (rc, "WARNING" in out, "Traceback" in out), (1, True, False))

d, hj = plugins_dir("toolu-only")
rc, out = update(d, "--no-update", pass_env="1")
check("U2 upstream passes repl_ itself: NOTICE, commands unchanged, timeout 30", (rc, "NOTICE" in out, hooks_of(hj)), (0, True, ([CMD] * 3, [30] * 3, CMD, 5)))

d, hj = plugins_dir("none")
rc, out = update(d, "--no-update", pass_env="1")
check("U3 hook never acts: WARNING, commands unchanged, timeout 30", (rc, "WARNING" in out, hooks_of(hj)), (1, True, ([CMD] * 3, [30] * 3, CMD, 5)))

odd = json.loads(json.dumps(HOOKS_JSON))
odd["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = 'node "%s/other.mjs"' % ROOT_VAR
d, hj = plugins_dir("all", odd)
before = read(hj)
rc, out = update(d, "--no-update", pass_env="1")
check("U4 unknown command shape: WARNING, file unchanged", (rc, "WARNING" in out, read(hj) == before), (1, True, True))

d, hj = plugins_dir("repl-fails")
rc, out = update(d, "--no-update", pass_env="1")
check("U7 hook exits 1 on repl_ ids: WARNING, commands unchanged", (rc, "WARNING" in out, "NOTICE" in out, hooks_of(hj)[0]), (1, True, False, [CMD] * 3))

d, hj = plugins_dir("repl-pre-only")
before = read(hj)
rc, out = update(d, "--no-update", pass_env="1")
check("U8 partial support (Pre only): patched", (rc, "patched" in out, "NOTICE" in out, read(hj) != before), (0, True, False, True))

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

    d, hj = plugins_dir("toolu-only", extra=("other@x",))
    env = stub_claude()
    rc, out = run_with_open_stdin(d, env)
    check("U5 marketplace update first, then one update per installed id, no stdin",
          (logged(env, "ARGV_LOG"), logged(env, "STDIN_LOG")),
          (["plugin marketplace update", "plugin update context-mode@context-mode", "plugin update other@x", ""], []))

    d, hj = plugins_dir("toolu-only", extra=("other@x",))
    env = stub_claude(fail_id="context-mode@context-mode")
    rc, out = run_with_open_stdin(d, env)
    check("U6 one failed update: the rest still run, context-mode step runs, exit 1",
          (rc, logged(env, "ARGV_LOG")[-2], "FAILED" in out, "NOTICE" in out), (1, "plugin update other@x", True, True))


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
    d, _ = plugins_dir("toolu-only")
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
