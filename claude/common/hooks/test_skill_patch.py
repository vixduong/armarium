"""Self-test for skill-patch: python3 -I ~/.claude/hooks/test_skill_patch.py
Copies the hook beside a test skill_patches.json and builds a fake HOME with skills in it, so the real ~/.claude/skills is never read or changed."""
import json, os, shutil, subprocess, sys, tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skill-patch")  # the hook beside this test, not the installed one
SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skill_patches.json")

ANCHOR = "- Define forward path and rollback path."
ADD = "- State the rollback path in the final reply."
PATCH = [{"skill": "migration", "after": ANCHOR, "add": ADD}]
SKILL = "---\nname: migration\n---\n\n# Steps\n" + ANCHOR + "\n- Run the dry run.\n"
PATCHED = "---\nname: migration\n---\n\n# Steps\n" + ANCHOR + "\n" + ADD + "\n- Run the dry run.\n"


def env(home):
    e = {"HOME": home, "PATH": os.environ["PATH"]}
    if sys.platform == "win32":  # expanduser reads USERPROFILE there, and Python needs SystemRoot to start
        e.update(USERPROFILE=home, SystemRoot=os.environ["SystemRoot"])
    return e


def setup(files, patches):
    """files: {skill name: SKILL.md text}; patches: the patch file's text. Returns (home, hook path)."""
    home, hooks = tempfile.mkdtemp(), tempfile.mkdtemp()
    for name, text in files.items():
        d = os.path.join(home, ".claude", "skills", name)
        os.makedirs(d)
        with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8", newline="") as f:
            f.write(text)
    hook = os.path.join(hooks, "skill-patch")
    shutil.copy(HOOK, hook)
    if patches is not None:
        with open(os.path.join(hooks, "skill_patches.json"), "w", encoding="utf-8") as f:
            f.write(patches)
    return home, hook


def skill_bytes(home, name):
    with open(os.path.join(home, ".claude", "skills", name, "SKILL.md"), "rb") as f:
        return f.read().decode("utf-8", "replace")


def go(home, hook):
    p = subprocess.run([sys.executable, hook], input="{}", capture_output=True, text=True, env=env(home))
    return p.returncode, p.stdout.strip(), p.stderr


def run(files, patches=None):
    """Returns (exit code, stdout, {name: text after the run})."""
    home, hook = setup(files, json.dumps(PATCH) if patches is None else patches)
    rc, out, _ = go(home, hook)
    return rc, out, {name: skill_bytes(home, name) for name in files}


def message(out):
    return json.loads(out or "{}").get("systemMessage", "")


fails = total = 0


def check(label, ok, detail=""):
    global fails, total
    total += 1
    fails += not ok
    print(("ok   " if ok else "FAIL ") + label, detail if not ok else "")


rc, out, after = run({"migration": SKILL})
check("patch applied right after the anchor line", rc == 0 and after["migration"] == PATCHED, repr(after["migration"]))
check("reports the patched skill", message(out) == "Patched migration.", out)

home, hook = setup({"migration": SKILL}, json.dumps(PATCH))
go(home, hook)
rc, out, _ = go(home, hook)
check("second run: file bytes unchanged and silent", rc == 0 and out == "" and skill_bytes(home, "migration") == PATCHED, out)

rc, out, after = run({})
check("skill not installed: exit 0, silent", rc == 0 and out == "", out)

gone = SKILL.replace(ANCHOR, "- Define the forward path only.")
rc, out, after = run({"migration": gone})
check("anchor absent: file unchanged", rc == 0 and after["migration"] == gone, repr(after["migration"]))
check("anchor absent: message names the skill and the patch file",
      "migration" in message(out) and "no longer fits" in message(out) and "skill_patches.json" in message(out), out)
check("anchor absent: nothing reported as patched", "Patched" not in message(out), out)

partial = SKILL.replace(ANCHOR, ANCHOR + " Then stop.")
rc, out, after = run({"migration": partial})
check("anchor only as the start of a longer line: stale, unchanged", after["migration"] == partial and "no longer fits" in message(out), out)

done_but_moved = gone + ADD + "\n"
rc, out, after = run({"migration": done_but_moved})
check("add already present, anchor gone: silent, unchanged", rc == 0 and out == "" and after["migration"] == done_but_moved, out)

crlf = SKILL.replace("\n", "\r\n")
rc, out, after = run({"migration": crlf})
check("CRLF file: line inserted, line endings kept", after["migration"] == PATCHED.replace("\n", "\r\n"), repr(after["migration"]))

no_nl = "# Steps\n" + ANCHOR
rc, out, after = run({"migration": no_nl})
check("anchor on the last line without a newline: still inserted", after["migration"] == "# Steps\n" + ANCHOR + "\n" + ADD, repr(after["migration"]))

two = json.dumps(PATCH + [{"skill": "other", "after": "- missing line", "add": "- x"}])
rc, out, after = run({"migration": SKILL, "other": "# Other\n"}, two)
check("one entry patched, one stale: both reported, only the first changes",
      after["migration"] == PATCHED and after["other"] == "# Other\n" and message(out).startswith("Patched migration.")
      and "other" in message(out).split("Patched migration.")[1], out)

for label, text in (("malformed patch file", "{not json"), ("patch file is not a list", '{"skill": "migration"}'),
                    ("entry missing a key", json.dumps([{"skill": "migration", "after": ANCHOR}])),
                    ("entry value not a string", json.dumps([{"skill": "migration", "after": ANCHOR, "add": 5}]))):
    rc, out, after = run({"migration": SKILL}, text)
    check(label + ": exit 0, silent, skill unchanged", rc == 0 and out == "" and after["migration"] == SKILL, out)

home, hook = setup({"migration": SKILL}, None)
rc, out, _ = go(home, hook)
check("no patch file: exit 0, silent", rc == 0 and out == "" and skill_bytes(home, "migration") == SKILL, out)

home, hook = setup({}, json.dumps(PATCH))
os.makedirs(os.path.join(home, ".claude", "skills"))
with open(os.path.join(home, ".claude", "skills", "migration"), "wb") as f:  # a file where the skill dir should be
    f.write(b"x")
rc, out, _ = go(home, hook)
check("skill path is not a directory: exit 0, silent", rc == 0 and out == "", out)

home, hook = setup({}, json.dumps(PATCH))
d = os.path.join(home, ".claude", "skills", "migration")
os.makedirs(d)
with open(os.path.join(d, "SKILL.md"), "wb") as f:
    f.write(b"\xff\xfe" + ANCHOR.encode() + b"\n")
rc, out, _ = go(home, hook)
check("non-UTF-8 file: exit 0, silent", rc == 0 and out == "", out)

# The real install: ~/.claude/skills/<name> is a symlink into ~/.agents/skills/<name>
home, hook = setup({}, json.dumps(PATCH))
real = os.path.join(home, ".agents", "skills", "migration")
os.makedirs(real)
os.makedirs(os.path.join(home, ".claude", "skills"))
try:
    os.symlink(real, os.path.join(home, ".claude", "skills", "migration"))
except OSError as e:
    if getattr(e, "winerror", None) != 1314: raise
    print("skip symlinked skill dir and hook: Windows allows symlinks only with Developer Mode or elevated")
else:
    with open(os.path.join(real, "SKILL.md"), "w") as f:
        f.write(SKILL)
    go(home, hook)
    with open(os.path.join(real, "SKILL.md")) as f:
        check("symlinked skill dir: the target file is patched", f.read() == PATCHED)
    check("symlinked skill dir stays a link", os.path.islink(os.path.join(home, ".claude", "skills", "migration")))

    # armarium-links style install: the hook is a link into the repo, the patch file sits beside the real hook
    home, hook = setup({"migration": SKILL}, json.dumps(PATCH))
    link_dir = tempfile.mkdtemp()
    os.symlink(hook, os.path.join(link_dir, "skill-patch"))
    rc, out, _ = go(home, os.path.join(link_dir, "skill-patch"))
    check("hook run through a symlink finds the patch file beside the real hook", skill_bytes(home, "migration") == PATCHED, out)

with open(SHIPPED, encoding="utf-8") as f:
    shipped = json.load(f)
check("shipped skill_patches.json: a non-empty list", isinstance(shipped, list) and len(shipped) > 0)
for entry in shipped:
    check("shipped entry %r: skill, after and add are non-empty strings" % (entry.get("skill") if isinstance(entry, dict) else entry),
          isinstance(entry, dict) and all(isinstance(entry.get(k), str) and entry[k].strip() for k in ("skill", "after", "add")))

print("FAILS %d of %d" % (fails, total))
sys.exit(1 if fails else 0)
