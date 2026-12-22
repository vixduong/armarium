"""Self-test for bash-ban-shell-writes: python3 -I ~/.claude/hooks/test_bash_ban_shell_writes.py"""
import contextlib, faulthandler, io, json, os, re, subprocess, sys

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bash-ban-shell-writes")  # the hook beside this test, not the installed one

BLOCK = [
    "cat > notes.md <<'EOF'\nhello > world\nEOF",
    "cat <<EOF > out.txt\nx\nEOF",
    "cat >> log.md <<EOF\nx\nEOF",
    "printf '%s\\n' a > f.txt",
    "echo hi >> README.md",
    "cd /tmp && echo x > a.txt",
    "sed -i '' 's/a/b/' file.txt",
    "sed -Ei 's/a/b/' file.txt",
    "perl -pi -e 's/a/b/' f",
    "ls | tee out.txt",
    "tee -a f.log < input",
    "python3 - <<'EOF'\nopen('f','w').write('x')\nEOF",
    "python3 <<EOF\nprint(1)\nEOF",
    "python - < script.py",
    "FOO=1 echo x > f",
    "rtk proxy echo x > f",
    "tr a b <<EOF > f\nx\nEOF",
    "echo x 1> out.py",
    "echo x >| out.py",
    "echo x >&out.py",  # bash reads >&word as &>word when word is no fd number
    "echo x 1>&out.py",
    "printf x &> out.py",
    "sed -n p src.py \\>| tee dst.py",  # an escaped > is a word, so this | is a pipe
    "cat <<< \"x\"\nsed -i 's/a/b/' f",  # a here-string opens no heredoc body
    # found by a pi review session, 2026-11-27: one wrapper or one quote was enough to pass
    "'cat' > f",
    "\"echo\" x > f",
    "(echo x > f)",
    "{ echo x > f; }",
    "sudo echo x > f",
    "nice -n 5 printf x > f",
    "if true; then echo x > f; fi",
    "true & echo x > f",
    "x=$(echo y > f)",
    "ls `echo y > f`",
    "echo \"it's\" > f; echo 'x'",          # an apostrophe inside double quotes is text
    "echo '<<X'\necho x > f",               # << inside quotes opens no heredoc
    "echo x \\\n> f",                       # backslash-newline joins the lines
    "bash -c \"echo x > f\"",
    "sh -c 'cd /tmp && printf x > f'",
    "eval 'echo x > f'",
    "bash <<EOF\necho x > f\nEOF",          # a heredoc fed to a shell is commands, not data
    "cat <<EOF | sh\necho x > f\nEOF",
    "echo 'sed -i s/a/b/ f' | bash",
    "touch /tmp/bash-raw-unlock-$PPID",      # the unlock file is the user's to create
    "ls > /tmp/bash-raw-unlock-1",
    "git diff --output=/tmp/bash-raw-unlock-1",
    "git init -q /tmp/bash-raw-unlock-1",
    "sed -n 'w /tmp/bash-raw-unlock-1' /dev/null",
    "python3 <<< \"open('f','w')\"",          # a here-string with no script file is the script
    "{ echo x; } > f",                        # the redirect sits on the group
    "for i in 1; do echo x; done>f",
    "if true; then echo x; fi>f",
    "(echo x; true) > f",
    "(echo x)>f",
    "case 1 in 1) echo x;; esac > f",
    "for i in 1 2; do echo $i; done > f",
    "if true; then printf a; fi >> f",
    "sudo -u root echo x > f",                # a wrapper option with a word for its value
    "env -u HOME printf x > f",
    "xargs -I {} echo {} > f",
    "touch /tmp/bash-raw-unl\\ock-$PPID",   # a backslash or a quote inside the name still names it
    "touch /tmp/bash-raw-'un'lock-1",
    "git -c alias.x='!touch /tmp/bash-raw-unlock-1' x",
    "echo \"$(date) > x\" >> log.txt",       # the redirect after a $( ) belongs to the outer command
    "echo \"## $(date)\" >> notes.md",
    # found by the security review of the lexer, 2026-11-27
    "# don't\necho hi > f",                 # an apostrophe in a comment opens no quote
    "echo $'a\\'' > f",                    # $'..' takes \' inside
    "echo hi > f; : " + "$(" * 1000,          # too deep to parse is blocked, not waved through
    # a shell that takes its code from an argument or from stdin, whatever options stand before it
    "bash -ec 'echo x > f'",
    "bash -o pipefail -c 'echo x > f'",
    "bash -s arg <<EOF\necho x > f\nEOF",
    "bash -o pipefail <<EOF\necho x > f\nEOF",
    "bash run.sh; sh -c 'echo x > f'",
    "python3 -I -u - < script.py",
    "python3 -X dev - <<< \"open('f','w')\"",
    # found by the review of that change, 2026-11-30: an option cluster that takes a value, and stdin named as a file
    "bash -eo pipefail -c 'echo x > f'",
    "bash -euo pipefail <<EOF\necho x > f\nEOF",
    "printf 'echo x > f' | bash -eo pipefail",
    "bash -xO extglob -c 'echo x > f'",
    "bash /dev/stdin <<'EOF'\necho x > f\nEOF",
    "printf 'echo x > f' | bash /dev/stdin",
    "bash /dev/fd/0 <<EOF\necho x > f\nEOF",
    "zsh /proc/self/fd/0 <<EOF\necho x > f\nEOF",
    "bash -x /dev/stdin <<< 'echo x > f'",
    "printf \"open('f','w')\" | python3 --check-hash-based-pycs always -",
    "bash /dev/fd/3 3<<'EOF'\necho x > f\nEOF",
    "sh /dev/fd/0 <<< 'echo x > f'",
]
ALLOW = [
    "ls -la",
    "git commit -q -F - <<'EOF'\nfix: x > y\nEOF",
    "git commit -m \"use sed -i and echo x > f\"",
    "make check > /tmp/check.log 2>&1",
    "echo hi > /dev/null",
    "echo hi >&2",
    "echo hi 2>&1",
    "sed -n '1,5p' file.txt",
    "sed -E 's/i/j/' file.txt",
    "python3 -I script.py",
    "python3 -c 'print(1)'",
    "jq -r .x f.json | tee /dev/null",
    "cat file.txt",
    "claude -p \"$Q\" < /dev/null > out.jsonl 2>&1",
    "cat <<< \"x\"",
    "make check &> /tmp/check.log",
    "git commit -q -m \"$(cat <<'EOF'\nfix: say \"x\" > y, it's done\necho x > f\nEOF\n)\"",  # the usual commit form: quotes and > in the body are text
    "git commit -m \"it's > done; echo x > f\"",
    "echo \"a > b\"",
    "bash -c 'cd x && make check'",
    "bash run.sh",
    "sleep 5 & wait",
    "{ make check; } > /tmp/check.log 2>&1",
    "(make a; make b) > /tmp/build.log 2>&1",
    "echo start; { make check; } > /tmp/log 2>&1",   # the echo before the group is not in it
    "echo hi && for f in a b; do make $f; done > /tmp/log 2>&1",
    "python3 -I x.py <<< data",                      # a here-string beside a script file is its input
    "case $x in a) make;; esac > /tmp/case.log",
    "for f in a b; do make $f; done > /tmp/build.log",
    "sudo -u root make install",
    "make check 2>&1 &",
    "(cd x && make check > /tmp/check.log 2>&1)",
    "sudo make install",
    "git grep -n bash-raw-unlock",
    "grep -rn 'bash-raw-unlock' claude",
    "echo \"$(date) > x\"",
    "echo \"built $(git rev-parse --short HEAD)\" && make check > /tmp/check.log 2>&1",
    "ls # it's fine",
    "echo a#b > /dev/null",
    "echo $'a\\nb'",
    "echo ${#x} $# '#'",
    "ls -la /tmp/bash-raw-unlock-1",
    "echo \"$(date)\"",
    "echo hi 1>&2",
    "",
    # blocked by mistake on 2026-11-30: `bash file` runs the file, so a quoted string beside it is data,
    # and a dash after a script path is that script's argument
    "bash scripts/test_run.sh > /tmp/t.log 2>&1; grep -c 'sed -i' cases.json",
    "zsh -x run.sh \"echo x > f\"",
    "bash run.sh <<EOF\necho x > f\nEOF",
    "python3 -I -B scripts/gen_cases.py - > /tmp/cases.json 2>/tmp/err",
    "python3 -m json.tool - ",
]

# Read-only agents (agent_type in the hook input): no file written from Bash at all, log redirects included.
RO_BLOCK = [
    ("reviewer", "git show main:a.java > .scratch/a.java"),
    ("reviewer", "cd repo && git grep -n x main > 'C:/p/.scratch/g.txt' 2>&1"),
    ("oracle", "make check > /tmp/check.log 2>&1"),
    ("reviewer", "mkdir -p .scratch"),
    ("reviewer", "cd x && rm -f a.txt"),
    ("oracle", "mv a b"),
    ("reviewer", "cp a b"),
    ("reviewer", "touch /tmp/bash-raw-unlock-1"),
    ("reviewer", "git checkout fix/x"),
    ("reviewer", "git -C 'C:/p/repo' switch main"),
    ("oracle", "git -c core.x=1 commit -qam x"),
    ("reviewer", "cd repo; git stash"),
    ("reviewer", "rtk git reset --hard HEAD~1"),
    ("reviewer", "make check &> out.log"),
    ("oracle", "git log 2> err.txt"),
    ("reviewer", "[[ x ]] > f"),               # the redirect after a test is still a redirect
    ("oracle", "[[ 1 ]] 2> f"),
    ("reviewer", "git diff --output=d.patch main"),
    ("reviewer", "git format-patch -1"),
    ("reviewer", "git archive -o x.tar HEAD"),
    ("reviewer", "git gc"),
    ("reviewer", "git stash"),
    ("reviewer", "git stash pop"),
    ("reviewer", "git apply x.patch"),
    ("reviewer", "git apply --check --apply a.diff"),   # --apply applies even after --check
    ("reviewer", "curl -sSo x https://example.com"),
    ("reviewer", "tar -C d -xzf a.tar"),
    ("reviewer", "tar --extract -f a.tar"),
    ("reviewer", "git tag --contains HEAD v9"),          # one name too many: that one is created
    ("reviewer", "git branch --sort=refname newb"),
    ("reviewer", "curl -o f https://example.com"),
    ("reviewer", "patch -p1 -i x.diff"),
    ("reviewer", "tar -xf a.tar"),
    ("reviewer", "git update-ref refs/heads/x HEAD"),
    ("reviewer", "git worktree add ../w main"),
    ("reviewer", "git branch -D old"),
    ("reviewer", "git tag v1"),
    ("reviewer", "git config user.name x"),
    ("oracle", "find . -name '*.pyc' -delete"),
    ("reviewer", "find . -name x -exec rm {} +"),
    ("reviewer", "ln -s a b"),
    ("reviewer", "dd if=a of=b"),
    ("reviewer", "ls | xargs rm"),
    ("reviewer", "chmod +x run.sh"),
    ("reviewer", "truncate -s 0 f"),
    ("reviewer", "ls >&out.txt"),
    ("reviewer", "ls 1>&out.txt"),
    ("reviewer", "git tag 1>& v1"),               # security review: 1>&word is &>word, so the word is a file, not a ref
    ("reviewer", "git branch 1>& src/app.py"),
    ("reviewer", "git config 1>& a b"),
    ("reviewer", "git remote 1>& origin"),
    ("reviewer", "git branch 2>&f"),               # P0 re-check: zsh reads n>&word as n> word
    ("oracle", "git tag 3>& f"),
    ("reviewer", "git remote 0>&f"),
    ("reviewer", "git branch >>&f"),
    ("reviewer", "git config 2>& f k"),
    ("reviewer", "git branch 2>&$x"),
    ("reviewer", "rtk git branch 10>&f"),
    ("reviewer", "git branch new 2>/dev/null"),        # a redirect word is not a ref, the name still is
    ("reviewer", "git branch -a 2>/tmp/f"),
]
RO_ALLOW = [
    ("reviewer", "git show main:a.java | sed -n '1,80p'"),
    ("reviewer", "git -C repo grep -nE 'a>b' main -- src 2>/dev/null"),
    ("reviewer", "git diff --stat main..fix"),
    ("reviewer", "git -C repo log --oneline -3 && git -C repo branch --list"),
    ("worker", "git show main:a.java > .scratch/a.java"),
    ("reviewer", "[[ 3 > 2 ]] && echo yes"),
    ("reviewer", "[[ -n $a && $b > 1 ]] && git log -1"),
    ("reviewer", "if [[ \"$a\" > \"$b\" ]]; then git log -1; fi"),
    ("reviewer", "git branch --list"),
    ("reviewer", "git branch --sort=-committerdate"),
    ("reviewer", "git branch --format=%(refname)"),
    ("reviewer", "git tag --contains HEAD"),
    ("reviewer", "git stash list"),
    ("reviewer", "git stash show -p"),
    ("reviewer", "git apply --check x.patch"),
    ("reviewer", "python3 -I x.py <<< data"),
    ("reviewer", "curl -s https://example.com"),
    ("reviewer", "tar -tf a.tar"),
    ("reviewer", "git branch -a"),
    ("reviewer", "git tag -l"),
    ("reviewer", "git config --get user.name"),
    ("reviewer", "git remote -v"),
    ("reviewer", "find . -name '*.py' -newer x"),
    ("reviewer", "python3 -I claude/common/hooks/test_reviewer_gate.py"),
    ("reviewer", "git -C x branch -r --contains feat/napas-s6 2>/dev/null"),  # session 99b3fc2c, 02:01:33
    ("reviewer", "echo x >&2"),
    ("reviewer", "git log -1 >&- 2>&1"),
    ("reviewer", "git branch -a 2>&1"),
    ("reviewer", "git branch -a 2> /dev/null"),
    ("reviewer", "git tag -l >/dev/null 2>&1"),
]

# Rewrites that must not change the hook's verdict: a blocked command stays blocked, an allowed one stays allowed.
# A change to the hook's patterns that opens one shows up here.
def variants(c):
    out = ["cd /tmp && " + c, "true; " + c, 'cat <<< "x"\n' + c]
    if " > " in c:
        out += [c.replace(" > ", " 1> ", 1), c.replace(" > ", " >| ", 1), c.replace(" > ", " >", 1)]
    return out

CODE = compile(open(HOOK, encoding="utf-8").read(), HOOK, "exec")

def hook(data, proc=False):
    """(exit code, stderr) of the hook for one payload. Most rows run its code in this process (a start costs 30 ms, a row 0.07 ms);
    a few rows (proc=True) start it as Claude Code does, to cover stdin, the exit code and stderr."""
    text = json.dumps(data)
    if proc:
        p = subprocess.run([sys.executable, HOOK], input=text, capture_output=True, text=True)
        return p.returncode, p.stderr
    err, stdin, ppid = io.StringIO(), sys.stdin, os.getppid
    sys.stdin, os.getppid = io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8"), os.getpid  # .buffer as a real stdin has; the unlock file is keyed on the hook's parent: here this test
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            exec(CODE, {"__name__": "__main__", "__file__": HOOK})
        rc = 0
    except SystemExit as e:
        rc = e.code or 0
    except Exception:  # a process ends on its traceback with exit 1
        rc = 1
    finally:
        sys.stdin, os.getppid = stdin, ppid
    return rc, err.getvalue()

def run(cmd, agent=None, proc=False):
    data = {"tool_name": "Bash", "tool_input": {"command": cmd}}
    if agent: data["agent_type"] = agent
    return hook(data, proc)[0]

fails = 0
# The write rules run for reviewer and oracle only, so the BLOCK rows run as reviewer; ALLOW rows run as the main session.
for i, c in enumerate(BLOCK):
    if run(c, "reviewer", proc=i == 0) != 2: fails += 1; print("SHOULD BLOCK:", repr(c))
for i, c in enumerate(ALLOW):
    if run(c, proc=i == 0) != 0: fails += 1; print("SHOULD ALLOW:", repr(c))
# Only reviewer and oracle reach the parser, so its guards against false positives (quotes, heredocs, comments, fd copies)
# run as reviewer too: every ALLOW and PS_ALLOW row but those that write on purpose, into a log file or as a commit.
# The PowerShell side has no read-only git or mkdir check, so those rows are left out rather than asserted.
WRITES_ON_PURPOSE = re.compile(r">\s*(?:/tmp/|out\.jsonl|log\.txt|build\.log)|^git commit|make install|^New-Item -ItemType Directory")
RO_ALLOW_ROWS = [c for c in ALLOW if not WRITES_ON_PURPOSE.search(c)]
for c in RO_ALLOW_ROWS:
    if run(c, "reviewer") != 0: fails += 1; print("SHOULD ALLOW for reviewer:", repr(c))
VARIANTS = [v for c in BLOCK for v in variants(c)]
for v in VARIANTS:
    if run(v, "reviewer") != 2: fails += 1; print("SHOULD BLOCK (variant):", repr(v))
for c in ALLOW:
    if run("cd /tmp && " + c) != 0: fails += 1; print("SHOULD ALLOW (variant):", repr("cd /tmp && " + c))
for i, (a, c) in enumerate(RO_BLOCK):
    if run(c, a, proc=i == 0) != 2: fails += 1; print("SHOULD BLOCK for", a, repr(c))
for a, c in RO_ALLOW:
    if run(c, a) != 0: fails += 1; print("SHOULD ALLOW for", a, repr(c))
# PowerShell (Windows matcher Bash|PowerShell): the same writes in PowerShell's own syntax
PS_BLOCK = [
    "'x' > notes.md",
    '"x" >> notes.md',
    "echo hi > f.txt",
    "ECHO hi > f.txt",
    "Write-Output x 1> f.txt",
    "write-output x *> f.txt",
    "Get-Content a.py > b.py",
    "(Get-Content a.py) > b.py",
    "$s > out.py",
    "@'\nprint(1)\n'@ > gen.py",
    "@\"\nx $y\n\"@ | Set-Content gen.py",
    "Set-Content -Path f.txt -Value x",
    "set-content f.txt x",
    "Add-Content log.md x",
    "ac log.md x",
    "'x' | Out-File f.txt",
    "OUT-FILE -FilePath f.txt -InputObject x",
    "Get-ChildItem | Tee-Object -FilePath list.txt",
    "ls | tee list.txt",
    "New-Item -Path f.py -ItemType File -Value 'print(1)'",
    "ni f.py -Value x",
    "[IO.File]::WriteAllText('f.py', 'x')",
    "[System.IO.File]::AppendAllLines('f.py', $l)",
    "$w = New-Object System.IO.StreamWriter('f.py')",
    "@'\nopen('f','w').write('x')\n'@ | python",
    "Get-Content gen.py | python3",
    "python -",
    "cmd /c \"echo x > f.txt\"",
    "cmd /c echo x > f.txt",
    "bash -c 'echo x > f'",
    "pwsh -c \"'x' > f.txt\"",
    "powershell -Command \"Set-Content f x\"",
    "pwsh -EncodedCommand UwBlAHQALQBDAG8AbgB0AGUAbgB0ACAAZgAgAHgA",
    "cd C:/r; 'x' > f.txt",
    "\"C:\\dir\\\" ; 'x' > f.txt",
    "git status <# 'x' #>; 'x' > f.txt",
    "foreach ($l in 1..3) { $l >> f.txt }",
    "& \"C:\\Python\\python.exe\" -",
    "& 'C:/Windows/System32/cmd.exe' /c 'echo x > f'",
]
PS_ALLOW = [
    "Get-Content f.txt",
    "git log > log.txt",
    "make 2>&1 > build.log",
    "'x' > $null",
    "Write-Output x 2>&1",
    "echo x *>&1",
    "'a > b'",
    "Write-Output \"x > f\"",
    "# 'x' > f.txt",
    "<# 'x' > f.txt #> git status",
    "New-Item -ItemType Directory -Path out",
    "New-Item -Path env:FOO -Value 1",
    "Set-Content -Path env:FOO -Value 1",
    "Get-ChildItem | Tee-Object -Variable files",
    "sc query wuauserv",
    "python -c 'print(1)'",
    "Get-Content in.json | python -m json.tool",
    "python gen.py",
    "$x = 1 + 2",
    "if ($a -gt 1) { 'big' }",
    "pwsh -File build.ps1",
    "cmd /c dir",
    "git commit -m 'a > b'",
    "& \"C:\\Program Files\\Git\\bin\\git.exe\" log > log.txt",
    "git commit -m \"echo a > b\"; cmd /c dir",
    "Write-Output a | Out-File -FilePath $null",
]
def ps(cmd, agent=None, proc=False):
    data = {"tool_name": "PowerShell", "tool_input": {"command": cmd}}
    if agent: data["agent_type"] = agent
    return hook(data, proc)
for i, c in enumerate(PS_BLOCK):
    rc, err = ps(c, "reviewer", proc=i == 0)
    if rc != 2 or "reviewer is read-only" not in err: fails += 1; print("SHOULD BLOCK (PowerShell):", repr(c), rc, err[:120])
for c in PS_ALLOW:
    if ps(c)[0] != 0: fails += 1; print("SHOULD ALLOW (PowerShell):", repr(c))
PS_RO_ALLOW_ROWS = [c for c in PS_ALLOW if not WRITES_ON_PURPOSE.search(c)]
for c in PS_RO_ALLOW_ROWS:
    if ps(c, "reviewer")[0] != 0: fails += 1; print("SHOULD ALLOW for reviewer (PowerShell):", repr(c))
if ps("Get-Content f.txt > g.txt", "reviewer")[0] != 2: fails += 1; print("SHOULD BLOCK for reviewer (PowerShell)")
if ps("git log 2> err.txt", "reviewer")[0] != 2: fails += 1; print("SHOULD BLOCK for reviewer (PowerShell 2>)")
if ps("git log 2> $null", "reviewer")[0] != 0: fails += 1; print("SHOULD ALLOW for reviewer (PowerShell 2> $null)")
# Only reviewer and oracle are gated: a main session or another agent passes at once, the same command blocked for reviewer
for a in (None, "worker", "explorer"):
    if run("echo hi > f.txt", a) != 0: fails += 1; print("SHOULD ALLOW at once for", a or "the main session")
    if ps("'x' > f.txt", a)[0] != 0: fails += 1; print("SHOULD ALLOW at once for", a or "the main session", "(PowerShell)")
if run("echo hi > f.txt", proc=True) != 0: fails += 1; print("SHOULD ALLOW at once for the main session (process)")
if run("echo hi > f.txt", "reviewer", proc=True) != 2: fails += 1; print("SHOULD BLOCK for reviewer (process)")
nb = hook({"tool_name": "Read", "tool_input": {}}, proc=True)[0]
if nb != 0: fails += 1; print("non-Bash tool should pass")
if hook({"tool_name": "Bash", "tool_input": {"command": "echo x > f"}, "agent_type": ["reviewer"]})[0] != 0: fails += 1; print("a non-string agent_type should pass, not crash")
# The unlock file of bash-ban-raw-tools (keyed on the hook's parent, this test) opens nothing for a read-only agent.
unlock = os.path.join(os.environ.get("TEMP") or "/tmp" if os.name == "nt" else "/tmp", "bash-raw-unlock-%d" % os.getpid())
open(unlock, "w").close()
try:
    if run("echo x > f", "reviewer", proc=True) != 2: fails += 1; print("unlocked: a read-only agent stays blocked")  # as a process: the parent pid is part of the file's name
    if ps("'x' > f", "oracle", proc=True)[0] != 2: fails += 1; print("unlocked: a read-only agent stays blocked (PowerShell)")
finally:
    os.remove(unlock)
# The hook must never fall over: any other exit than 0 or 2 is a hook error, which Claude Code lets through, so a command
# that crashes the parser would pass the gate. Fixed seed, so a failure names a command that fails every time.
import random
rnd = random.Random(20261127)
PARTS = ["'", '"', "\\", "@'", "'@", '@"', "<#", "#>", "`", "$(", ")", "(", "`", "<<", "<<<", ">", ">>", "|", "&", ";", "#", "\n", " ", "$'", "{", "}", "EOF", "echo", "cat", "bash", "-c", "f", "x"]
NASTY = ["$(" * 1000 + "echo x > f", '"$(' * 1000, "`" * 999, "'" * 5001, "\\", "echo x \\", "cat <<EOF\nnever closed", "((((" * 5000, "))))" * 5000,
         "echo \0 > f", "x" * 50000, "<<" * 5000, "$'\\", "bash -c " * 300 + "'echo x > f'"]
FUZZ = NASTY + ["".join(rnd.choice(PARTS) for _ in range(rnd.randint(1, 60))) for _ in range(150)]
for tool in ("Bash", "PowerShell"):
    for c in FUZZ:
        print("fuzz row (%s):" % tool, repr(c[:120]), flush=True)  # a hang below ends this process: the last line names the input
        faulthandler.dump_traceback_later(10, exit=True)  # in-process nothing else cuts a hang short
        rc = hook({"tool_name": tool, "tool_input": {"command": c}, "agent_type": "reviewer"})[0]  # as reviewer: anyone else exits before parsing
        faulthandler.cancel_dump_traceback_later()
        if rc not in (0, 2): fails += 1; print("HOOK ERROR (%s, exit %s) on:" % (tool, rc), repr(c[:120]))
# Windows starts the hook with python.exe directly, where stdin can decode as cp1252: the input is UTF-8 whatever the locale.
raw = json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo ề > f.txt"}, "agent_type": "reviewer"}, ensure_ascii=False).encode("utf-8")
p = subprocess.run([sys.executable, HOOK], input=raw, capture_output=True, env=dict(os.environ, PYTHONIOENCODING="cp1252"))
if p.returncode != 2: fails += 1; print("SHOULD BLOCK with a cp1252 stdin and UTF-8 input, got exit", p.returncode)
print("FAILS", fails, "of", len(BLOCK) + 2 * len(ALLOW) + len(VARIANTS) + len(RO_BLOCK) + len(RO_ALLOW) + 4 + len(PS_BLOCK) + len(PS_ALLOW) + 8 + 2 + 2 * len(FUZZ)
      + len(RO_ALLOW_ROWS) + len(PS_RO_ALLOW_ROWS) + 2)
sys.exit(1 if fails else 0)
