#!/usr/bin/env python3
"""Install or update the skills listed in SKILLS with npx skills@latest, then check the lock got each of them.

update-skills.py     no options; a run against another home: HOME=<dir> update-skills.py

One `npx skills@latest add <source> -g -y -s <names> -a <AGENTS>` per source: add fetches the newest commit, so it installs on a
fresh machine and updates on this one. AGENTS keeps the current layout: the files in ~/.agents/skills, a symlink in
~/.claude/skills. add exits 0 and skips a -s name its source no longer has, so every name must get a new updatedAt in
~/.agents/.skill-lock.json, else it prints "missing". Exit 1 if an add failed or a skill is missing. Not here: rex
(`rex skill`), the armarium skills (claude-md-audit, eval-kit, video-ref: symlinks), codebase-memory (its MCP install)
and plugin skills (update-plugins.py)."""
import json, os, shutil, subprocess, sys

SKILLS = {
    "mattpocock/skills": ["code-review", "codebase-design", "diagnosing-bugs", "domain-modeling", "grill-me", "grill-with-docs", "grilling", "implement", "implement-spec", "pr", "prototype", "research", "retro", "setup-matt-pocock-skills", "tdd", "teach", "to-questionnaire", "to-spec", "to-tickets", "triage", "wayfinder", "writing-for-agents"],
    "nutlope/hallmark": ["hallmark"],
    "JuliusBrussee/caveman": ["investigate-first", "lean-build", "migration", "safe-refactor", "surgical-patch"],
    "remotion-dev/skills": ["remotion-best-practices"],
    "emilkowalski/skills": ["review-animations"],
    "cloudflare/security-audit-skill": ["security-audit"],
    "nextlevelbuilder/ui-ux-pro-max-skill": ["ui-ux-pro-max"],
}
AGENTS = ["claude-code", "github-copilot", "opencode", "pi"]
LOCK = os.path.expanduser("~/.agents/.skill-lock.json")


def last_line(text):
    lines = text.strip().splitlines()
    return lines[-1] if lines else "no output"


def locked():
    """The lock's skills by name; {} when there is no lock yet."""
    try:
        with open(LOCK, encoding="utf-8") as f:
            return json.load(f).get("skills", {})
    except (OSError, ValueError):
        return {}


def commits(skills, names):
    return ",".join(sorted({str(skills[n].get("commit", "?"))[:7] for n in names if n in skills})) or "?"


def add(npx_path, source, names):
    """Returns None on success, else the failure's last output line. No stdin: a prompt must fail, not hang."""
    try:
        p = subprocess.run([npx_path, "-y", "skills@latest", "add", source, "-g", "-y", "-s", *names, "-a", *AGENTS,
                            "--no-telemetry"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=300, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "timed out after 300 s"
    return None if p.returncode == 0 else last_line(p.stdout + p.stderr)


def main():
    npx_path = shutil.which("npx")
    if not npx_path:
        print("WARNING: npx not found on PATH; nothing installed")
        sys.exit(1)
    ok = True
    for source, names in SKILLS.items():
        before = locked()
        failure = add(npx_path, source, names)
        if failure is not None:
            ok = False
            print("%s: FAILED %s" % (source, failure))
            continue
        after = locked()
        print("%s: %d skills, %s -> %s" % (source, len(names), commits(before, names), commits(after, names)))
        for n in names:
            if n not in after or after[n].get("updatedAt") == before.get(n, {}).get("updatedAt"):
                ok = False
                print("missing: %s (the add neither installed nor refreshed it; renamed or dropped upstream?)" % n)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
