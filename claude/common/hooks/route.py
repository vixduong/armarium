"""Route rows for the Stop hooks (issue #41, K2), read from the Route table of the CLAUDE.md beside hooks/.
rows(): {id: kind}. A row's id is the first word of its Task cell (Code, Git, Plan, UI, Report, Agent, Question, ...). Its
kind comes from its Flow cell: 'code' (the Code flow), 'chat' (answer directly), 'prose' (Deliverable flow, or Code flow
steps only), '' (anything else: the Git row). ids(rest, table): the row ids of a Flow line in the closed form,
`Flow: Writing, Code (free text)`: ids as the table spells them, joined by , + · ; or |, then the end of the line, or
( : → or a spaced dash and free text. Any other line gives [], and the caller judges it by the old row names. A file that
is missing or cannot be decoded gives {} and so []. playbooks(): {id: file name} for the rows whose Flow cell names a
file under playbooks/ (`read `~/.claude/playbooks/unlisted.md` first`): the row's steps live in that file (issue #46).
exit_ids(name): the ids of that playbook's Exit items, its bullets that open with `id`: (HK9)."""
import os, re

RULES = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "CLAUDE.md")  # repo and ~/.claude alike
CODE = re.compile(r"\bcode flow\b(?! steps)", re.I)  # the Plan row's "Code flow steps 1, 3, 4" is not the Code flow


def _table(path):
    """(id, Flow cell) of every row of the Route table."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, ValueError):  # ValueError: not UTF-8
        return
    for line in text.splitlines():
        if line.startswith("|") and line.count("|") >= 5:  # a row of the Route table, as bin/check finds them
            cells = [c.strip() for c in line.split("|")]
            m = re.match(r"[A-Za-z]+", cells[1])
            if m and m.group(0) != "Task":
                yield m.group(0), cells[2]


def rows(path=RULES):
    return {i: ("code" if CODE.search(flow) else "chat" if "answer directly" in flow.lower()
                else "prose" if re.search(r"deliverable flow|code flow steps", flow, re.I) else "") for i, flow in _table(path)}


def playbooks(path=RULES):
    return {i: m.group(1) for i, flow in _table(path) for m in [re.search(r"playbooks/([\w.-]+\.md)", flow)] if m}


def exit_ids(name, path=RULES):
    try:
        with open(os.path.join(os.path.dirname(path), "playbooks", name), encoding="utf-8") as f:
            return re.findall(r"^\s*[-*] `([a-z][a-z0-9-]*)`:", f.read(), re.M)
    except (OSError, ValueError):
        return []


def ids(rest, table):
    if not table:
        return []
    one = r"[`*]*(%s)[`*]*" % "|".join(sorted(map(re.escape, table), key=len, reverse=True))
    m = re.match(r"\s*%s(?:\s*[,+·;|]\s*%s)*(?:\s*(?:$|[(:→])|\s+[—–-])" % (one, one.replace("(", "(?:", 1)), rest)
    return re.findall(one, m.group(0)) if m else []
