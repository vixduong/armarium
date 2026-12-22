"""Self-test for codemode-ponytail-band: python3 -I ~/.claude/hooks/test_codemode_ponytail_band.py
Builds a fake HOME with a ponytail install record, so the real plugin cache is never read or changed."""
import json, os, subprocess, sys, tempfile

# the Python hook beside this test (one hook for both OSes); on unix also the shim an older settings.json calls
here = os.path.dirname(os.path.abspath(__file__))
HOOK = [sys.executable, os.path.join(here, "codemode_ponytail_band.py")]
SHIM = next((p for p in (os.path.join(here, "codemode-ponytail-band"), os.path.join(here, "..", "..", "unix", "hooks", "codemode-ponytail-band")) if os.path.exists(p)), None)


def run(hooks_field, code_mode, registered=True, settings=None, hook=HOOK):
    home = tempfile.mkdtemp()
    plugin = os.path.join(home, "cache", "ponytail", "5.3.3")
    os.makedirs(os.path.join(plugin, ".claude-plugin"))
    os.makedirs(os.path.join(home, ".claude", "plugins"))
    with open(os.path.join(plugin, ".claude-plugin", "plugin.json"), "w") as f:
        json.dump({"name": "ponytail", "hooks": hooks_field}, f)
    reg = {"plugins": {"ponytail@ponytail": [{"installPath": plugin}]}} if registered else {"plugins": {}}
    with open(os.path.join(home, ".claude", "plugins", "installed_plugins.json"), "w") as f:
        json.dump(reg, f)
    if settings is not None:
        with open(os.path.join(home, ".claude", "settings.json"), "w") as f:
            json.dump(settings, f)
    env = {"HOME": home, "PATH": os.environ["PATH"], "CLAUDE_CODE_EXPERIMENTAL_CODE_MODE": code_mode}
    if sys.platform == "win32":  # PowerShell reads USERPROFILE, and needs SystemRoot to start
        env.update(USERPROFILE=home, SystemRoot=os.environ["SystemRoot"])
    p = subprocess.run(hook, input="{}", capture_output=True, text=True, env=env)
    return p.returncode, p.stdout.strip()


BAND = ["./hooks/claude-codex-hooks.json", "./hooks/claude-band.json"]
NO_BAND = ["./hooks/claude-codex-hooks.json"]
PONY_ON, PONY_OFF = {"enabledPlugins": {"ponytail@ponytail": True}}, {"enabledPlugins": {"ponytail@ponytail": False}}
WARN = [(BAND, "1", True), ("./hooks/claude-band.json", "1", True),          # array and single-string forms
        (BAND, "1", True, PONY_ON)]

SILENT = [(NO_BAND, "1", True), (BAND, "0", True), (BAND, "", True), (BAND, "1", False),
          (BAND, "1", True, PONY_OFF)]  # ponytail off in settings: its band cannot load

fails = 0
if sys.platform != "win32":  # a file name cannot hold a quote there
    home = tempfile.mkdtemp()
    plugin = os.path.join(home, "cache", "pony\"tail", "5.3.3")
    os.makedirs(os.path.join(plugin, ".claude-plugin")); os.makedirs(os.path.join(home, ".claude", "plugins"))
    json.dump({"name": "ponytail", "hooks": BAND}, open(os.path.join(plugin, ".claude-plugin", "plugin.json"), "w"))
    json.dump({"plugins": {"ponytail@ponytail": [{"installPath": plugin}]}}, open(os.path.join(home, ".claude", "plugins", "installed_plugins.json"), "w"))
    p = subprocess.run(HOOK, input="{}", capture_output=True, text=True, env={"HOME": home, "PATH": os.environ["PATH"], "CLAUDE_CODE_EXPERIMENTAL_CODE_MODE": "1"})
    try:
        ok = plugin in json.loads(p.stdout)["systemMessage"]
    except (ValueError, KeyError):
        ok = False
    fails += not ok
    print("quote in the path: valid JSON " + ("ok  " if ok else "FAIL"), p.stdout[:70])
for case in WARN:
    rc, out = run(*case)
    ok = rc == 0 and "claude-band.json" in json.loads(out or "{}").get("systemMessage", "")
    fails += not ok
    print("warn  " + ("ok  " if ok else "FAIL"), case[1:], out[:60])
for case in SILENT:
    rc, out = run(*case)
    ok = rc == 0 and out == ""
    fails += not ok
    print("silent" + (" ok  " if ok else " FAIL"), case[1:], out[:60])
if sys.platform != "win32" and SHIM:
    rc, out = run(BAND, "1", hook=["/bin/sh", SHIM])
    ok = rc == 0 and "claude-band.json" in json.loads(out or "{}").get("systemMessage", "")
    fails += not ok
    print("shim  " + ("ok  " if ok else "FAIL"), out[:60])
    linked = tempfile.mkdtemp()  # an armarium-links install before the .py is linked: the shim is a link into the repo
    os.symlink(os.path.realpath(SHIM), os.path.join(linked, "codemode-ponytail-band"))
    rc, out = run(BAND, "1", hook=["/bin/sh", os.path.join(linked, "codemode-ponytail-band")])
    ok = rc == 0 and "claude-band.json" in json.loads(out or "{}").get("systemMessage", "")
    fails += not ok
    print("linked shim, no .py beside the link " + ("ok  " if ok else "FAIL"), out[:60])
sys.exit(1 if fails else 0)
