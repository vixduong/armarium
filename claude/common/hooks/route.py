"""Route rows for the Stop hooks (issue #41, K2), read from the Route table of the CLAUDE.md beside hooks/.
rows(): {id: kind}. A row's id is the first word of its Task cell (Code, Git, Plan, UI, Report, Agent, Question, ...). Its
kind comes from its Flow cell: 'code' (the Code flow), 'chat' (answer directly), 'prose' (Deliverable flow, or Code flow
steps only), '' (anything else: the Git row). ids(rest, table): the row ids of a Flow line in the closed form,
`Flow: Writing, Code (free text)`: ids as the table spells them, each with or without a detail in one pair of
parentheses (`Writing (the post) · Code (the fix)`), joined by , + · ; or |, then the end of the line, or ( : → or a
spaced dash and free text. A row id inside a detail is not a row. A row whose Task cell opens with several words before a colon (`Agent docs: ...`)
may be spelled that way too, and so may a row by the long name its Task cell opens with (`Plan or spec only`, `Report, analysis`; labels()), or by `Code flow` or `Question answered in chat` (ALIASES). Any other line gives [], and the caller judges it by the old row names. A file that
is missing or cannot be decoded gives {} and so []. playbooks(): {id: file name} for the rows whose Flow cell names a
file under playbooks/ (`read `~/.claude/playbooks/unlisted.md` first`): the row's steps live in that file (issue #46).
exit_ids(name): the ids of that playbook's Exit items, its bullets that open with `id`: (HK9)."""
import os, re

RULES = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "CLAUDE.md")  # repo and ~/.claude alike
CODE = re.compile(r"\bcode flow\b(?! steps)", re.I)  # the Plan row's "Code flow steps 1, 3, 4" is not the Code flow


def _table(path):
    """(id, Flow cell, Task cell) of every row of the Route table."""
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
                yield m.group(0), cells[2], cells[1]


def rows(path=RULES):
    return {i: ("code" if CODE.search(flow) else "chat" if "answer directly" in flow.lower()
                else "prose" if re.search(r"deliverable flow|code flow steps", flow, re.I) else "") for i, flow, _ in _table(path)}


def playbooks(path=RULES):
    return {i: m.group(1) for i, flow, _ in _table(path) for m in [re.search(r"playbooks/([\w.-]+\.md)", flow)] if m}


def labels(path=RULES):
    """{label: id} of the rows whose Task cell opens with several words before a colon, a semicolon, a parenthesis or its end: Agent docs -> Agent,
    UI in a repo -> UI, Plan or spec only -> Plan, Report, analysis -> Report."""
    return {m.group(1): i for i, _, task in _table(path) for m in [re.match(r"([A-Za-z]+(?:[ ,]+[A-Za-z]+)+?)\s*(?:[:;(]|$)", task)] if m}


def exit_ids(name, path=RULES):
    try:
        with open(os.path.join(os.path.dirname(path), "playbooks", name), encoding="utf-8") as f:
            return re.findall(r"^\s*[-*] `([a-z][a-z0-9-]*)`:", f.read(), re.M)
    except (OSError, ValueError):
        return []


ALIASES = {"Code flow": "Code", "Question answered in chat": "Question"}  # spellings the table lacks: the Flow cell's name, and the chat row's older one


def ids(rest, table, names=None):
    if not table:
        return []
    names = {a: i for a, i in ({**labels(), **ALIASES} if names is None else names).items() if i in table}
    one = r"[`*]*(%s)[`*]*" % "|".join(sorted(map(re.escape, list(table) + list(names)), key=len, reverse=True))
    row = one + r"(?:\s*\([^()\n]*\))?"  # shortcut: a detail that holds a parenthesis ends the ids there, upgrade when a kit round shows that line
    m = re.match(r"\s*%s(?:\s*[,+·;|]\s*%s)*(?:\s*(?:$|[(:→])|\s+[—–-])" % (row, row.replace("(", "(?:", 1)), rest)
    return [names.get(x, x) for x in re.findall(one, re.sub(r"\([^()\n]*\)", "", m.group(0)))] if m else []
