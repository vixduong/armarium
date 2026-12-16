#!/usr/bin/env python3
"""Update the Claude plugins, then give context-mode's tool-event hooks a timeout of at least 30 s.

update-plugins.py [--no-update] [--plugins-dir DIR]     DIR defaults to $CLAUDE_CONFIG_DIR/plugins, else ~/.claude/plugins

context-mode ships a 5 s timeout, which a busy Windows machine overruns; a PreToolUse timeout refuses the call. Each update
replaces the plugin directory, so this patches hooks/claude-code.json after every update. A command still routed through the
removed ctx-repl-pass.mjs wrapper goes back to the plugin's own command: context-mode 2.2.17 and later let Code Mode (repl_)
calls through themselves. Exit 1 if an update failed or a hooks file could not be patched. Last, it deletes the old cached
plugin versions (cache/<marketplace>/<plugin>/<version>) that no install uses and no live process holds in .in_use."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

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


def patch(hooks_file):
    """Puts the plugin's own command back where the old wrapper still sits, and gives every tool-event hook timeout >= TIMEOUT.
    Returns True unless a command has a shape this script does not know, in which case nothing is written."""
    with open(hooks_file, encoding="utf-8", newline="") as f:
        text = f.read()
    config = json.loads(text)
    unwrapped = timed = 0
    for event in TOOL_EVENTS:
        for group in config.get("hooks", {}).get(event, []):
            for hook in group.get("hooks", []):
                cmd = hook.get("command", "")
                m = WRAPPED.match(cmd)
                if m:
                    hook["command"], unwrapped = "node " + cmd[m.end():], unwrapped + 1
                elif not cmd.startswith(HOOK_CMD):
                    print("WARNING: %s: %s command %r has an unknown shape; nothing changed" % (hooks_file, event, cmd))
                    return False
                if not isinstance(hook.get("timeout"), (int, float)) or hook["timeout"] < TIMEOUT:
                    hook["timeout"], timed = TIMEOUT, timed + 1
    if unwrapped or timed:
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(hooks_file))  # same directory, so os.replace is atomic
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(config, indent=2, ensure_ascii=False) + ("\n" if text.endswith("\n") else ""))
        shutil.copymode(hooks_file, tmp)
        os.replace(tmp, hooks_file)
        print("patched %s: %d unwrapped, timeout %d s on %d" % (hooks_file, unwrapped, TIMEOUT, timed))
    else:
        print("unchanged %s" % hooks_file)
    return True


def adapt_context_mode(plugins_dir):
    """Returns True when every context-mode install has a patched (or already right) hooks file."""
    installs = [e for pid, entries in installed(plugins_dir).items() if pid.startswith("context-mode@") for e in entries]
    if not installs:
        print("context-mode: not installed")
        return True
    ok = True
    for entry in installs:
        hooks_file = os.path.join(entry["installPath"], "hooks", "claude-code.json")
        if not os.path.isfile(hooks_file):
            print("WARNING: context-mode %s has no %s; nothing changed" % (entry.get("version", "?"), hooks_file))
            ok = False
            continue
        ok = patch(hooks_file) and ok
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
    ap.add_argument("--no-update", action="store_true", help="skip the plugin updates, only patch the context-mode hooks and clean the cache")
    ap.add_argument("--plugins-dir", default=os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "plugins"))
    args = ap.parse_args()
    updated = True if args.no_update else update_plugins(args.plugins_dir)
    adapted = adapt_context_mode(args.plugins_dir)
    cleaned = remove_old_versions(args.plugins_dir)
    sys.exit(0 if updated and adapted and cleaned else 1)


main()
