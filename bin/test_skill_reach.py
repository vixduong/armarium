"""Self-test for bin/skill-reach: python3 -I bin/test_skill_reach.py
Each case builds a settings file and a root of .md files in a temp dir, then expects the exit code and the printed lines."""
import json, os, subprocess, sys, tempfile, time

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skill-reach")
fails = total = 0


def no_symlink():
    probe = os.path.join(tempfile.mkdtemp(), "l")
    try:
        os.symlink(probe + "x", probe)
    except OSError:
        return "Windows allows symlinks only with Developer Mode or elevated"


NO_LINK = no_symlink()
NO_FIFO = None if hasattr(os, "mkfifo") else "no named pipes (os.mkfifo) on this OS"
NO_CTRL = "Windows file names cannot hold control characters" if os.name == "nt" else None


def run(files, overrides=None, settings_text=None, links=None, fifos=(), more_settings=(), missing=None, defaults=False):
    """files: {root-relative path: text}. links: {root-relative path: outside target}. fifos: root-relative names of named pipes.
    more_settings: override dicts for SETTINGS2, SETTINGS3. missing: "root" or "settings" passes a path that does not exist (shown as NODIR).
    defaults: no --settings or --roots, HOME is an empty dir."""
    tmp = tempfile.mkdtemp()
    root = os.path.join(tmp, "root")
    for rel, text in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    for rel, target in (links or {}).items():
        os.symlink(target, os.path.join(root, rel))
    for rel in fifos:
        os.mkfifo(os.path.join(root, rel))
    st = os.path.join(tmp, "settings.json")
    names = {st: "SETTINGS"}
    with open(st, "w", encoding="utf-8") as f:
        f.write(settings_text if settings_text is not None else json.dumps({"skillOverrides": overrides or {"proto": "off"}}))
    for k, o in enumerate(more_settings, 2):
        names[os.path.join(tmp, "settings%d.json" % k)] = "SETTINGS%d" % k
        with open(list(names)[-1], "w", encoding="utf-8") as f:
            json.dump({"skillOverrides": o}, f)
    nodir = os.path.join(tmp, "NODIR")
    args = ["--settings", *([nodir] if missing == "settings" else names), "--roots", nodir if missing == "root" else root]
    env = dict(os.environ)
    if defaults:
        args, env["HOME"], env["USERPROFILE"] = [], tmp, tmp  # Windows reads ~ from USERPROFILE
    try:
        p = subprocess.run([sys.executable, "-I", TOOL, *args], capture_output=True, text=True, timeout=10, env=env)
    except subprocess.TimeoutExpired:
        return -1, "timeout after 10 s"
    out = (p.stdout + p.stderr).replace(root + os.sep, "").replace(nodir, "NODIR")
    for path, label in names.items():
        out = out.replace(path, label)
    return p.returncode, out


def case(label, want_rc, want, files=(), nothing_else=False, exact=None, n_lines=None, max_secs=None, skip=None, **kw):
    """want_rc: an int or a tuple of ints. exact: the whole output. n_lines: the number of output lines. max_secs: the run's time limit.
    skip: the reason this OS cannot build the case; it prints a "skip" line, which bin/check counts."""
    global fails, total
    if skip:
        print("skip %s: %s" % (label, skip))
        return
    total += 1
    start = time.time()
    rc, out = run(dict(files), **kw)
    took = time.time() - start
    if (rc not in (want_rc if isinstance(want_rc, tuple) else (want_rc,)) or not all(w in out for w in want) or (nothing_else and out)
            or (exact is not None and out != exact) or (n_lines is not None and len(out.splitlines()) != n_lines)
            or (max_secs is not None and took > max_secs)):
        fails += 1
        print("FAIL %s: rc %d, want %s, %r in %r (%.1f s)" % (label, rc, want_rc, want, out[:300], took))


HIT = lambda path, value="off": ["%s  proto  %s  SETTINGS" % (path.replace("/", os.sep), value)]
case("Skill tool call: hit", 1, HIT("a.md:2"), {"a.md": 'x\nCall the Skill tool with "proto" now.\n'})
case("Skill tool names another skill: no hit", 0, [], {"a.md": 'Call the Skill tool with "other"; proto is nice.\n'}, nothing_else=True)
case("/name command: hit", 1, HIT("a.md:1"), {"a.md": "Run /proto first.\n"})
case("/name inside a path or longer name: no hit", 0, [], {"a.md": "See ~/.claude/skills/proto/x and /proto-two and /proto/y.\n"}, nothing_else=True)
case("skill: name: hit", 1, HIT("a.md:1"), {"a.md": "skill: proto\n"})
case("skill: another name: no hit", 0, [], {"a.md": "skill: proto-two\nskills: proto\n"}, nothing_else=True)
case("bare mention: no hit", 0, [], {"a.md": "The proto skill is hidden. Use proto here.\n"}, nothing_else=True)
case("user-invocable-only: hit", 1, HIT("a.md:1", "user-invocable-only"), {"a.md": "/proto\n"}, overrides={"proto": "user-invocable-only"})
case("name-only: no hit", 0, [], {"a.md": "/proto\n"}, overrides={"proto": "name-only"}, nothing_else=True)
case("the skill's own file: no hit", 0, [], {"proto/SKILL.md": "/proto\n", "agents/proto.md": "/proto\n"}, nothing_else=True)
case("a non-.md file: no hit", 0, [], {"a.txt": "/proto\n"}, nothing_else=True)
outside = tempfile.mkdtemp()
with open(os.path.join(outside, "b.md"), "w") as f:
    f.write("/proto\n")
case("symlink out of the root: not followed", 0, [], {"a.md": "none\n"}, links={"out": outside}, nothing_else=True, skip=NO_LINK)
case("settings not JSON: exit 2", 2, ["skill-reach: SETTINGS"], {"a.md": "/proto\n"}, settings_text="{oops")
case("settings not an object: exit 2", 2, ["skill-reach: SETTINGS"], settings_text="[]")
# item 1: a backticked name after invoke or call
case("invoke ... `name`: hit", 1, HIT("a.md:1"), {"a.md": "Invoke the toolchain skill FIRST: Remotion project -> `proto` + `lean-build`.\n"})
case("it was called `name`: hit", 1, HIT("a.md:2"), {"a.md": "x\nOnce the helper called `proto` returns.\n"})
case("`name` with no verb: no hit", 0, [], {"a.md": "Use `proto` here.\n"}, nothing_else=True)
case("verb after the name only: no hit", 0, [], {"a.md": "`proto` is a skill; invoke it later, call it too.\n"}, nothing_else=True)
case("recall is not call, other backticked name: no hit", 0, [], {"a.md": "Recall `proto`. Invoke `proto-two`.\n"}, nothing_else=True)
case("100 KB line of invoke: finishes", 0, [], {"a.md": "Invoke " * 15000 + "\n"}, nothing_else=True, max_secs=2)
# item 2: no quadratic time on a long line
case("100 KB line of Skill tool: finishes", 0, [], {"a.md": "Skill tool " * 9300 + "\n"}, nothing_else=True, max_secs=2)
# item 3: a deeply nested settings file
case("settings of 200000 [: exit 2, one line", 2, ["skill-reach: SETTINGS"], settings_text="[" * 200000, n_lines=1)
# item 4: line numbers count \n only
case("form feed, FS, NEL, LS and a lone CR before the call: right line", 1, HIT("a.md:2"),
     {"a.md": "a\x0cb\x1cc\x85d" + chr(0x2028) + "e\rf\nRun /proto\n"})
# item 5: only regular files up to 2 MB
case("a named pipe called x.md: skipped", 0, [], {"a.md": "none\n"}, fifos=["x.md"], nothing_else=True, skip=NO_FIFO)
case("a file over 2 MB: skipped", 0, [], {"big.md": "/proto\n" + "x" * (2 * 1024 * 1024)}, nothing_else=True)
# item 6: one line per call site, settings joined, sorted by path then numeric line
case("two settings hide it: one line per call site, sorted", 1, [],
     {"b.md": "/proto\n", "a.md": "x\n/proto\n" + "y\n" * 7 + "/proto\n"}, more_settings=[{"proto": "off"}],
     exact="a.md:2  proto  off  SETTINGS,SETTINGS2\na.md:10  proto  off  SETTINGS,SETTINGS2\nb.md:1  proto  off  SETTINGS,SETTINGS2\n")
# item 7: a path given but missing exits 2; missing defaults are skipped
case("--roots path missing: exit 2, one line", 2, ["skill-reach: NODIR"], {"a.md": "/proto\n"}, missing="root", n_lines=1)
case("--settings path missing: exit 2, one line", 2, ["skill-reach: NODIR"], {"a.md": "/proto\n"}, missing="settings", n_lines=1)
case("default paths missing: skipped, not exit 2", (0, 1), [], defaults=True)
# item 8: only the skill's own directory and agents/<name>.md are exempt
case("a file about the skill in another skill's directory: hit", 1, HIT("other/references/proto.md:1"), {"other/references/proto.md": "/proto\n"})
case("the skill's own directory under skills/: no hit", 0, [], {"plugin/skills/proto/references/x.md": "/proto\n"}, nothing_else=True)
# item 9: control characters in a path do not forge a line
case("control characters in a file name are escaped", 1, [], {"a\nb.md": "/proto\n", "c\x1b[31m.md": "/proto\n"},
     exact="a\\u000ab.md:1  proto  off  SETTINGS\nc\\u001b[31m.md:1  proto  off  SETTINGS\n", skip=NO_CTRL)
# item 10: mutations nothing caught
case("/name after a path character: no hit", 0, [], {"a.md": "x/proto  ./proto  ~/proto  a-/proto\n"}, nothing_else=True)
case("quoted name continues past proto: no hit", 0, [], {"a.md": 'the Skill tool with "proto-two"\n'}, nothing_else=True)
case("linked .md file that leads out of the root: no hit", 0, [], {"a.md": "none\n"}, links={"c.md": os.path.join(outside, "b.md")}, nothing_else=True, skip=NO_LINK)
print("skill-reach test: %d of %d failed" % (fails, total) if fails else "skill-reach test: ok (%d cases)" % total)
sys.exit(1 if fails else 0)
