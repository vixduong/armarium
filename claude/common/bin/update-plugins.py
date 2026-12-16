#!/usr/bin/env python3
"""Update the Claude plugins, then make context-mode leave Code Mode (repl_) calls alone, only while upstream does not.

update-plugins.py [--no-update] [--plugins-dir DIR]     DIR defaults to $CLAUDE_CONFIG_DIR/plugins, else ~/.claude/plugins

context-mode denies a big Read and folds big output into a search pointer, also for the Bash and Read calls a Code Mode
script makes (tool_use_id "repl_..."), where the output goes to the script. Each update replaces the plugin directory,
so this probes the installed hook: if it already skips repl_ ids, it only prints a NOTICE; if not, and the pass is on
(ARMARIUM_CTX_REPL_PASS=1 in this process's env, else in the env of settings.json beside the plugins dir), it routes the hook
commands in hooks/claude-code.json through ctx-repl-pass.mjs (beside this file). With the pass off it puts the plugin's own
command back, since the wrapper would only forward at the cost of a second node per call; after turning the pass on or off,
run this again. Every tool-event hook gets a timeout of at least 30 s (the plugin ships 5 s, which a busy Windows machine
overruns; a PreToolUse timeout refuses the call). Exit 1 if an update failed or the probe or the patch could not be done. Last, it deletes the old cached plugin versions (cache/<marketplace>/<plugin>/<version>) that
no install uses and no live process holds in .in_use."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

WRAPPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ctx-repl-pass.mjs").replace(os.sep, "/")
HOOK_CMD = 'node "${CLAUDE_PLUGIN_ROOT}/hook.mjs"'
TOOL_EVENTS = ("PreToolUse", "PostToolUse", "PostToolUseFailure")
WRAPPED = re.compile(r'^node "[^"]*ctx-repl-pass\.mjs" ')  # any wrapper path: a macOS symlink and a Windows copy differ
TIMEOUT = 30  # s, as the Python hooks (settings.example.json)


def last_line(text):
    lines = text.strip().splitlines()
    return lines[-1] if lines else "no output"


def installed(plugins_dir):
    with open(os.path.join(plugins_dir, "installed_plugins.json"), encoding="utf-8") as f:
        return json.load(f)["plugins"]


def version_of(plugins_dir, plugin_id):
    return (installed(plugins_dir).get(plugin_id) or [{}])[0].get("version", "?")


def update_plugins(plugins_dir):
    """Returns True when every update succeeded."""
    claude = shutil.which("claude")
    if not claude:
        print("WARNING: claude not found on PATH; nothing updated")
        return False
    def run_claude(*args):
        """Returns None on success, else the failure's last output line. No stdin: a prompt must fail, not hang."""
        try:
            p = subprocess.run([claude, *args], capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return "timed out after 300 s"
        return None if p.returncode == 0 else last_line(p.stdout + p.stderr)

    failure = run_claude("plugin", "marketplace", "update")
    print("marketplace: " + ("updated" if failure is None else "FAILED " + failure))
    ok = failure is None
    for plugin_id in list(installed(plugins_dir)):
        before = version_of(plugins_dir, plugin_id)
        failure = run_claude("plugin", "update", plugin_id)
        if failure is None:
            print("%s: %s -> %s" % (plugin_id, before, version_of(plugins_dir, plugin_id)))
        else:
            ok = False
            print("%s: FAILED %s" % (plugin_id, failure))
    return ok


def probe(root, node):
    """Runs the installed hook on a ~20 KB Read with a toolu_ and a repl_ id. Returns ({(event, id kind): hook acted}, problem):
    problem is set (and nothing can be told) when a run exits non-zero, times out, or prints JSON that is not an object."""
    work = tempfile.mkdtemp()
    try:
        big = os.path.join(work, "big.txt")
        content = "".join("line %d of the probe file\n" % i for i in range(800))
        with open(big, "w", newline="\n") as f:
            f.write(content)
        env = dict(os.environ, CONTEXT_MODE_DATA_DIR=work, CLAUDE_PLUGIN_ROOT=root)
        acted = {}
        for kind in ("toolu", "repl"):
            for event in ("PreToolUse", "PostToolUse"):
                call = {"session_id": "probe", "transcript_path": "", "cwd": work, "hook_event_name": event, "tool_name": "Read",
                        "tool_input": {"file_path": big}, "tool_use_id": kind + "_probe"}
                if event == "PostToolUse":
                    call["tool_response"] = {"type": "text", "file": {"filePath": big, "content": content, "numLines": 800, "startLine": 1, "totalLines": 800}}
                label = "%s of %s_ id" % (event, kind)
                try:
                    p = subprocess.run([node, os.path.join(root, "hook.mjs"), "--agent", "claude-code"], input=json.dumps(call),
                                       capture_output=True, text=True, env=env, timeout=30)
                except subprocess.TimeoutExpired:
                    return acted, "%s timed out" % label
                if p.returncode != 0:
                    return acted, "%s exited %d" % (label, p.returncode)
                try:
                    parsed = json.loads(p.stdout) if p.stdout.strip() else {}
                except ValueError:
                    parsed = {}
                if not isinstance(parsed, dict):
                    return acted, "%s printed JSON that is not an object" % label
                out = parsed.get("hookSpecificOutput") or {}
                acted[(event, kind)] = out.get("permissionDecision") == "deny" if event == "PreToolUse" else "updatedToolOutput" in out
        return acted, None
    finally:
        shutil.rmtree(work, ignore_errors=True)


def pass_on(plugins_dir):
    """True when ARMARIUM_CTX_REPL_PASS is "1": this process's env first, else the env of settings.json beside plugins_dir."""
    value = os.environ.get("ARMARIUM_CTX_REPL_PASS")
    if value is None:
        settings = os.path.join(os.path.dirname(os.path.abspath(plugins_dir)), "settings.json")
        try:
            with open(settings, encoding="utf-8") as f:
                value = (json.load(f).get("env") or {}).get("ARMARIUM_CTX_REPL_PASS")
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as e:
            print("WARNING: %s unreadable (%s); the pass counts as off" % (settings, type(e).__name__))
    return value == "1"


def patch(hooks_file, wrap):
    """wrap True: route each tool-event command through the wrapper; False: put the plugin's own command back; None: leave
    the commands. Every tool-event hook gets timeout >= TIMEOUT. Returns True unless a command has a shape this script
    does not know, in which case nothing is written."""
    with open(hooks_file, encoding="utf-8", newline="") as f:
        text = f.read()
    config = json.loads(text)
    wrapped = unwrapped = timed = 0
    for event in TOOL_EVENTS:
        for group in config.get("hooks", {}).get(event, []):
            for hook in group.get("hooks", []):
                cmd = hook.get("command", "")
                m = WRAPPED.match(cmd)
                if not m and not cmd.startswith(HOOK_CMD):
                    print("WARNING: %s: %s command %r has an unknown shape; nothing changed" % (hooks_file, event, cmd))
                    return False
                if m and wrap is False:
                    hook["command"], unwrapped = "node " + cmd[m.end():], unwrapped + 1
                elif not m and wrap:
                    hook["command"], wrapped = 'node "%s" ' % WRAPPER + cmd[len("node "):], wrapped + 1
                if not isinstance(hook.get("timeout"), (int, float)) or hook["timeout"] < TIMEOUT:
                    hook["timeout"], timed = TIMEOUT, timed + 1
    if wrapped or unwrapped or timed:
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(hooks_file))  # same directory, so os.replace is atomic
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(config, indent=2, ensure_ascii=False) + ("\n" if text.endswith("\n") else ""))
        shutil.copymode(hooks_file, tmp)
        os.replace(tmp, hooks_file)
        print("patched %s: %d wrapped, %d unwrapped, timeout %d s on %d" % (hooks_file, wrapped, unwrapped, TIMEOUT, timed))
    else:
        print("unchanged %s" % hooks_file)
    return True


def adapt_context_mode(plugins_dir):
    """Returns True when every context-mode install is settled (patched, already patched, or supported upstream)."""
    installs = [e for pid, entries in installed(plugins_dir).items() if pid.startswith("context-mode@") for e in entries]
    if not installs:
        print("context-mode: not installed")
        return True
    node = shutil.which("node")
    ok, on = True, pass_on(plugins_dir)
    for entry in installs:
        root, version = entry["installPath"], entry.get("version", "?")
        wrap = None  # the probe cannot tell: leave the commands, still raise the timeouts
        if not node:
            print("WARNING: node not found on PATH; context-mode %s not probed; commands left as they are" % version)
            ok = False
        else:
            acted, problem = probe(root, node)
            if problem:
                print("WARNING: context-mode %s: the probe cannot tell (%s); commands left as they are" % (version, problem))
                ok = False
            elif not (acted[("PreToolUse", "toolu")] or acted[("PostToolUse", "toolu")]):
                print("WARNING: context-mode %s: the hook acted on no toolu_ call, so the probe cannot tell; commands left as they are. Seen: %s" % (version, acted))
                ok = False
            elif not (acted[("PreToolUse", "repl")] or acted[("PostToolUse", "repl")]):
                print("NOTICE: context-mode %s passes repl_ calls itself; no wrapper. Confirm with the owner, "
                      "then remove step 2 of update-plugins.py and ctx-repl-pass.mjs." % version)
                wrap = False
            else:
                wrap = on
        hooks_file = os.path.join(root, "hooks", "claude-code.json")
        if not os.path.isfile(hooks_file):
            print("WARNING: context-mode %s has no %s; nothing changed" % (version, hooks_file))
            ok = False
            continue
        ok = patch(hooks_file, wrap) and ok
    return ok


def in_use(version_dir):
    """True when .in_use names a live process (or cannot be read: keep the version)."""
    marks = os.path.join(version_dir, ".in_use")
    names = os.listdir(marks) if os.path.isdir(marks) else []
    if os.name == "nt":  # shortcut: Windows keeps every version with an .in_use entry, upgrade to a real pid check if they pile up
        return bool(names)
    for name in names:
        try:
            with open(os.path.join(marks, name), encoding="utf-8") as f:
                pid = json.load(f)["pid"]
        except (OSError, ValueError, KeyError, TypeError):
            return True
        if not isinstance(pid, int) or pid <= 0:
            return True
        try:
            os.kill(pid, 0)  # signal 0 only checks the process
            return True
        except ProcessLookupError:
            continue
        except PermissionError:  # alive, owned by someone else
            return True
    return False


def tree_size(path):
    return sum(os.lstat(os.path.join(root, n)).st_size for root, dirs, files in os.walk(path) for n in files + dirs)


def remove_old_versions(plugins_dir):
    """Deletes cache/<marketplace>/<plugin>/<version> directories that no install points at and no live process uses.
    Returns False when a removal failed."""
    cache = os.path.realpath(os.path.join(plugins_dir, "cache"))
    keep = {os.path.realpath(e["installPath"]) for entries in installed(plugins_dir).values() for e in entries}
    plugin_dirs = set()
    for p in keep:
        try:
            parts = os.path.relpath(p, cache).split(os.sep)  # marketplace, plugin, version
        except ValueError:  # another drive on Windows
            continue
        if len(parts) == 3 and parts[0] != "..":
            plugin_dirs.add(os.path.dirname(p))
    ok, count, total = True, 0, 0
    for plugin_dir in sorted(plugin_dirs):
        for name in sorted(os.listdir(plugin_dir)):
            path = os.path.join(plugin_dir, name)
            if os.path.islink(path) or not os.path.isdir(path) or os.path.realpath(path) in keep or in_use(path):
                continue
            size = tree_size(path)
            try:
                shutil.rmtree(path)
            except OSError as e:
                print("WARNING: could not remove %s: %s" % (path, e))
                ok = False
                continue
            count, total = count + 1, total + size
            print("removed %s (%.1f MB)" % (path, size / 1e6))
    print("old versions: removed %d (%.1f MB)" % (count, total / 1e6))
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--no-update", action="store_true", help="skip the plugin updates, only adapt context-mode")
    ap.add_argument("--plugins-dir", default=os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "plugins"))
    args = ap.parse_args()
    updated = True if args.no_update else update_plugins(args.plugins_dir)
    adapted = adapt_context_mode(args.plugins_dir)
    cleaned = remove_old_versions(args.plugins_dir)
    sys.exit(0 if updated and adapted and cleaned else 1)


main()
