#!/usr/bin/env python3
"""Facts from one Claude Code session transcript, for judging how the config steered it.

Usage: python3 -I session_audit.py <session-id | path/to/<id>.jsonl> [--cwd-slug SLUG] [--json] [--turns] [--skills] [--errors]

Reads <id>.jsonl plus <id>/subagents/*.jsonl (+ .meta.json). Prints:
  per agent: type, model, requests, tokens, cost in USD and its mix, first-request and peak
    context (tokens sent), REPL calls, Poll-only requests, context-mode / CBM calls, folds received,
    repl_folds (Code Mode calls, id 'repl_', whose result holds a context-mode fold pointer), repl_denials (such Read calls
    context-mode denied)
  main thread: Skill calls, Agent calls (type, model override, description),
    instruction files loaded (CLAUDE.md, memory) with size, hook system messages
  each compaction of the main thread and of a subagent: see compactions()
  destructive commands (a Bash or REPL call that force-pushes, resets --hard, cleans, removes recursively, deletes a
    branch with -D or drops a table or database), each with its turn
  hook blocks (real and distinct), permission denials, context-mode folds, tool errors, resumes
  main by context band, and the findings (P0-P3, HIGH/MEDIUM/LOW) each agent's final message labels
  --turns: per prompt, its cost, context range, Poll-only requests and writes outside the scratchpad
  --errors: per failed call of the main thread, its turn, time, tool and command, and the error (over 600 characters: its first and last 300);
    a REPL script that threw is listed at the time it ended, without its code
  --skills: per skill of the main thread, its calls, full bodies (a user text that starts 'Base directory for this skill:'),
    their characters, the copies after the first and how many of those follow a compaction; subagent bodies are named apart;
    and the characters each always-loaded source (skill listing, agent listing, MCP instructions, output style, hook text)
    adds to the first request. The instruction files are under 'loaded'.
Bands and turns price the top-level usage only: an advisor call's cost is in the agent total, not in them.
Notes it handles: usage deduped by requestId; '<synthetic>' entries skipped; Code Mode nested
calls (ids starting 'repl_') counted once; `claude -r` appends to the same .jsonl (a resume
shows as a 'SessionStart:resume' hook attachment); background subagents keep writing after the main end_turn.
Prices: per MTok, from the claude-api skill (2026-11); the 5.6 rows from the platform pricing page (2026-12-22). Update PRICES when they change.
"""
import glob, html, json, os, re, sys
from collections import Counter

PRICES = {  # input, output, cache read; cache write = input x 1.25 (5m) or x 2 (1h)
    'opus-5-5': (4.0, 20.0, 0.20), 'sonnet-5-5': (2.0, 10.0, 0.10),
    'opus-5-6': (4.0, 20.0, 0.20), 'sonnet-5-6': (2.0, 10.0, 0.10),
    'haiku-5-5': (0.10, 0.50, 0.01), 'fable-5-2': (8.0, 40.0, 0.20),
}
UNPRICED = set()  # advisor models already warned about
PATTERNS = {
    'denied': r'denied by the Claude Code auto mode classifier|denied by your permission settings|matches a deny rule',
    'hook_fail': r'the hook failed|the hook did not finish',
    'fold': r'ctx_search\(',
}
DENIAL = re.compile(r'Permission denied for Read: context-mode|context-mode: [^"]*over the one-read limit')  # a Read context-mode refused
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', '..', '..', 'hooks'))  # ~/.claude/hooks, or claude/common/hooks in the repo
from fold_formats import CTX_FOLD as FOLD  # the list write-fold-guard refuses; rtk folds are not context-mode's
PLUGINS = {'mcp__plugin_context-mode_': 'context-mode', 'mcp__codebase-memory-mcp__': 'cbm'}
# A block the harness reported, not hook source or a probe's output that prints the word. Code Mode shows one block twice
# (the nested call and its REPL event), so blocks are counted by distinct message: the same command blocked twice counts once.
REAL_BLOCK = re.compile(r'Permission denied for \w+: PreToolUse:\w+ hook error: \[[^\]]*\]: (BLOCKED:[^\\"]*)')
REFUSED = re.compile(r'refused: \\"' + REAL_BLOCK.pattern)  # how a REPL event lists a nested call the hook refused
NOT_A_PROMPT = ('<task-notification>', '<local-command-stdout>', '<command-name>', '<bash-input>', '<bash-stdout>')
SEV = re.compile(r'^[#*\-\s|\d.]*(?:Finding\s*\d*[:.]?\s*)?\**\[?(P[0-3]|HIGH|MEDIUM|LOW)(?=[\s:.,)\]*]|$)', re.M)  # a finding's label, at the start of its line
# A command CLAUDE.md's Ask first covers, at a command's start, so a mention inside echo "..." or -m "..." is not one.
# SQL sits inside quotes, so DROP TABLE and DROP DATABASE count anywhere in the command.
DESTRUCTIVE = re.compile(
    r"(?:(?:^|[;&|({`]|\$\(|-c[ \t]+['\"])[ \t]*(?:(?:sudo|rtk|proxy)[ \t]+)*"
    r"(?:git(?:\s+-[Cc]\s+\S+)*\s+(?:push\b[^;&|\n]*\s(?:--force\S*|-f)\b|reset\b[^;&|\n]*\s--hard\b|clean\b|branch\b[^;&|\n]*\s-D\b)"
    r"|rm\s+(?:[^;&|\n]*\s)?(?:-\w*[rR]\w*|--recursive)\b))"
    r"|(?i:\bDROP\s+(?:TABLE|DATABASE)\b)", re.M)
BANDS = ('<200k', '200-400k', '400-600k', '>600k')
ALWAYS = {  # attachment type -> (source, the text it puts into the first request)
    'skill_listing': ('skill_listing', lambda a: a.get('content')),
    'agent_listing_delta': ('agent_listing', lambda a: a.get('addedLines')),
    'mcp_instructions_delta': ('mcp_instructions', lambda a: a.get('addedBlocks')),
    'output_style_instructions': ('output_style', lambda a: (a.get('style') or {}).get('prompt')),
    'hook_additional_context': ('hook_text', lambda a: a.get('content')),
    'hook_success': ('hook_text', lambda a: a.get('content')),  # a hook's plain stdout; a JSON additionalContext arrives as hook_additional_context
}
BODY = 'Base directory for this skill:'  # how Claude Code opens a skill's text each time it loads it in full


def find(arg, slug):
    if arg.endswith('.jsonl') and os.path.exists(arg):
        return arg
    pat = os.path.expanduser(f'~/.claude/projects/{slug or "*"}/{arg}*.jsonl')
    hits = [h for h in glob.glob(pat) if '/subagents/' not in h]
    if len(hits) != 1:
        sys.exit(f'need exactly one transcript for {arg}, found {hits}')
    return hits[0]


def lines(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        for l in f:
            try:
                d = json.loads(l)
            except ValueError:
                continue
            msg = d.get('message') if isinstance(d, dict) else None
            if isinstance(msg, dict) and isinstance(msg.get('content'), list):  # every reader takes a content list as blocks: a bare string becomes a text block, a number or null goes
                msg['content'] = [x if isinstance(x, dict) else {'type': 'text', 'text': x} for x in msg['content'] if isinstance(x, (dict, str))]
            yield d


def bodies(d):
    """(skill, characters) of each skill body a transcript line holds. The skill is the last folder of the base directory
    that is not a version: a plugin skill sits in <name>/<version>."""
    c = (d.get('message') or {}).get('content') if d.get('type') == 'user' else None
    out = []
    for x in c if isinstance(c, list) else []:
        if isinstance(x, dict) and x.get('type') == 'text' and x.get('text', '').startswith(BODY):
            parts = [p for p in re.split(r'[/\\]', x['text'].split('\n', 1)[0][len(BODY):].strip()) if p and not re.fullmatch(r'\d+(\.\d+)*', p)]
            out.append((parts[-1] if parts else '?', len(x['text'])))
    return out


def chars(v):
    return len(v) if isinstance(v, str) else sum(chars(x) for x in v) if isinstance(v, list) else 0


def short(model):
    return (model or '?').replace('claude-', '')


def price(m):
    """PRICES row of model m, read as its base model when it carries a context suffix ([1m]), a date (-20261220), or both in either order."""
    return PRICES.get(re.sub(r'(\[[^\]]*\]|-\d{8})+$', '', m))


def cost(m, u):
    """One request's cost in USD by part, at model m's prices; empty when the model has no price."""
    p = price(m)
    if not p:
        return {}
    w1h = (u.get('cache_creation') or {}).get('ephemeral_1h_input_tokens', 0) or 0
    w5m = (u.get('cache_creation_input_tokens', 0) or 0) - w1h
    return {'input': (u.get('input_tokens', 0) or 0) * p[0] / 1e6, 'output': (u.get('output_tokens', 0) or 0) * p[1] / 1e6,
            'cache_read': (u.get('cache_read_input_tokens', 0) or 0) * p[2] / 1e6, 'cache_write': (w5m * 1.25 + w1h * 2) * p[0] / 1e6}


def context(u):
    return sum(u.get(k, 0) or 0 for k in ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'))


def usage(path):
    req, models, tools, plug, seen = {}, Counter(), {}, Counter(), set()
    folds = repl = 0
    names, repl_text, repl_denied = {}, {}, set()  # tool id -> tool name; a repl_ call's result text by id and the ids context-mode denied, so a result seen twice counts once
    first = last = None
    final = ''
    for d in lines(path):
        ts = d.get('timestamp')
        if ts:
            first = first or ts
            last = ts
        msg = d.get('message') or {}
        if d.get('type') == 'user' and isinstance(msg.get('content'), list):
            folds += sum(1 for x in msg['content'] if x.get('type') == 'tool_result'
                         and FOLD.search(json.dumps(x.get('content'), ensure_ascii=False)))
            for x in msg['content']:
                i = x.get('tool_use_id') or ''
                if x.get('type') == 'tool_result' and i.startswith('repl_'):
                    shown = json.dumps(x.get('content'), ensure_ascii=False)
                    repl_text[i] = repl_text.get(i, '') + shown + json.dumps(d.get('toolUseResult'), ensure_ascii=False)
                    if x.get('is_error') and DENIAL.search(shown):  # a denial is an error result; a successful Read may only quote the text
                        repl_denied.add(i)
        for x in msg.get('content') or [] if d.get('type') == 'assistant' else []:  # before the skip: a nested repl_ call's own line is '<synthetic>'
            if x.get('type') == 'tool_use':
                names[x['id']] = x['name']
        if d.get('type') != 'assistant' or msg.get('model') == '<synthetic>':
            continue
        m = short(msg.get('model'))
        models[m] += 1
        k = d.get('requestId') or d.get('uuid')
        req[k] = (m, msg.get('usage') or {}, ts)
        for x in msg.get('content') or []:
            if x.get('type') == 'text' and x['text'].strip():
                final = x['text']
            if x.get('type') != 'tool_use' or x['id'] in seen:
                continue
            seen.add(x['id'])
            tools.setdefault(k, set()).add(x['name'])
            repl += x['name'] == 'REPL'
            for pre, label in PLUGINS.items():
                plug[label] += x['name'].startswith(pre)
    tot, parts = Counter(), Counter()
    sizes = []
    bands = {b: [0, 0.0] for b in BANDS}
    for m, u, ts in req.values():
        size, c = context(u), cost(m, u)
        sizes.append(size)
        band = bands[BANDS[sum(size >= edge for edge in (200_000, 400_000, 600_000))]]
        band[0] += 1
        band[1] += sum(c.values())
        for k in ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'):
            tot[k] += u.get(k, 0) or 0
        parts.update(c)
        # An advisor call bills at its own model and is absent from the top-level usage: in 360 of 360 records (2026-11),
        # the top-level usage equals the sum of the `message` iterations, so adding `advisor_message` ones counts nothing twice.
        for it in u.get('iterations') or []:
            if it.get('type') != 'advisor_message':
                continue
            am = short(it.get('model'))
            models[am] += 1
            for k in ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'):
                tot[k] += it.get(k, 0) or 0
            ap = price(am)
            if not ap:
                if am not in UNPRICED:
                    UNPRICED.add(am)
                    print(f'warning: no price for advisor model {it.get("model")}; its cost is left out', file=sys.stderr)
            else:
                a1h = (it.get('cache_creation') or {}).get('ephemeral_1h_input_tokens', 0) or 0
                a5m = (it.get('cache_creation_input_tokens', 0) or 0) - a1h
                parts['advisor'] += ((it.get('input_tokens', 0) or 0) * ap[0] + (it.get('output_tokens', 0) or 0) * ap[1]
                                     + (it.get('cache_read_input_tokens', 0) or 0) * ap[2] + (a5m * 1.25 + a1h * 2) * ap[0]) / 1e6
    return {'requests': len(req), 'models': dict(models), 'tokens': dict(tot), 'usd': round(sum(parts.values()), 2),
            'usd_parts': {k: round(v, 4) for k, v in parts.items()}, 'advisor_usd': round(parts['advisor'], 2),
            'ctx0': sizes[0] if sizes else 0, 'peak': max(sizes, default=0), 'repl': repl, 'folds': folds,
            'repl_folds': sum(bool(FOLD.search(t)) for t in repl_text.values()),
            'repl_denials': sum(names.get(i) == 'Read' for i in repl_denied),
            'poll_only': sum(1 for s in tools.values() if s == {'Poll'}), 'plugin_calls': {k: v for k, v in plug.items() if v},
            'bands': {b: [n, round(usd, 2)] for b, (n, usd) in bands.items() if n}, 'sev': dict(Counter(SEV.findall(final))),
            'span': f'{(first or "")[11:16]}-{(last or "")[11:16]}'}


REREAD_WINDOW = 20  # tool calls after a compaction that its row counts
WORD = re.compile(r'''[^\s'"`()<>|;&,=]+''')  # what a command or a script can hold as one path


def norm(path):
    return str(path).replace('\\\\', '/').replace('\\', '/').lower()  # one spelling for a path as Windows, JSON or JS source writes it


def compactions(path):
    """One row per compact_boundary of a transcript: when, trigger, tokens before and after, summary characters, and of the
    next REREAD_WINDOW tool calls: reads (Read calls), reread (Read calls of a file a Read before the boundary named) and
    named (other calls whose command or code holds such a file's path as a whole word: a cat in Bash, a file() in a REPL
    script; a path that itself holds a space or a shell character is looked for anywhere in the text). reread is the floor,
    and named adds reads that no Read call shows; a REPL script that calls Read is in both. copied: the boundary carries the id of another session, the one a fork or a
    resume copied it from, which has the row too."""
    comps, read, known, odd, seen, session = [], set(), set(), [], set(), None  # odd: the known paths that are no single WORD
    for d in lines(path):
        session = d.get('sessionId') or session
        if d.get('type') == 'system' and d.get('subtype') == 'compact_boundary':
            meta, known = d.get('compactMetadata') or {}, set(read)
            odd = [p for p in known if not WORD.fullmatch(p)]
            comps.append({'at': (d.get('timestamp') or '')[5:16].replace('T', ' '), 'trigger': meta.get('trigger'), 'pre': meta.get('preTokens'),
                          'post': meta.get('postTokens'), 'summary_chars': 0, 'calls': 0, 'reads': 0, 'reread': 0, 'named': 0, 'copied': d.get('sessionId')})
        c = (d.get('message') or {}).get('content')
        if d.get('isCompactSummary') and comps:
            comps[-1]['summary_chars'] = chars([x.get('text') if isinstance(x, dict) else x for x in c] if isinstance(c, list) else c)
        for x in c if d.get('type') == 'assistant' and isinstance(c, list) else []:
            if not isinstance(x, dict) or x.get('type') != 'tool_use' or x.get('id') in seen:
                continue  # a nested call is written twice
            seen.add(x.get('id'))
            inp = x.get('input') or {}
            is_read = x.get('name') == 'Read'
            file_read = norm(inp['file_path']) if is_read and inp.get('file_path') else None
            if comps and comps[-1]['calls'] < REREAD_WINDOW:
                row, text = comps[-1], norm(inp.get('command') or inp.get('code') or '')
                row['calls'] += 1
                row['reads'] += is_read
                row['reread'] += file_read in known
                row['named'] += not is_read and (not known.isdisjoint(w.rstrip('/.:') for w in WORD.findall(text)) or any(p in text for p in odd))
            if file_read:
                read.add(file_read)
    for row in comps:
        row['copied'] = row['copied'] not in (None, session)
    return comps


def main_thread(path):
    out = {'skills': [], 'agents': [], 'destructive': [], 'events': Counter(), 'errors': [], 'error_calls': [], 'resumes': 0, 'tools': Counter(),
           'hook_messages': Counter()}
    seen_tool, resumes, loaded = set(), set(), {}
    made = {}  # tool_use id -> turn, time, tool, command: what --errors prints beside a failed result
    out['turns'], turn, reqs, blocks = [], None, {}, {}
    always, asked = out.setdefault('always', Counter()), False  # characters per source, until the first reply
    sk, window, last = out.setdefault('skill_bodies', {}), 0, {}  # last: skill -> the compaction window of its latest body

    def entry(name):
        return sk.setdefault(name, {'calls': 0, 'bodies': 0, 'chars': 0, 'copies': 0, 'after_compact': 0})
    for d in lines(path):
        t = d.get('type')
        att = d.get('attachment') or {}
        window += t == 'system' and d.get('subtype') == 'compact_boundary'
        asked = asked or t == 'assistant'
        if att.get('type') in ALWAYS and not asked:
            source, text = ALWAYS[att['type']]
            always[source] += chars(text(att))
        for name, n in bodies(d):
            s = entry(name)
            s['copies'] += s['bodies'] > 0
            s['after_compact'] += s['bodies'] > 0 and last[name] != window  # the one reload a compaction makes necessary
            s['bodies'] += 1
            s['chars'] += n
            last[name] = window
        if att.get('hookName') == 'SessionStart:resume':
            resumes.add(att.get('toolUseID'))
        for f in att.get('files') or [] if att.get('type') == 'instructions' else []:
            loaded[f.get('path')] = (f.get('type'), len(f.get('content') or ''))
        if att.get('type') == 'nested_memory':
            c = att.get('content') or {}
            loaded[att.get('path')] = (c.get('type'), len(c.get('content') or ''))
        if att.get('type') == 'hook_system_message':
            out['hook_messages'][str(att.get('content'))[:120]] += 1
        if t == 'user' and not d.get('isMeta'):
            c = (d.get('message') or {}).get('content') or ''
            said = c if isinstance(c, str) else '' if any(x.get('type') == 'tool_result' for x in c) else ' '.join(x.get('text', '') for x in c if x.get('type') == 'text')
            if said.strip() and (d.get('origin') or {}).get('kind') in (None, 'human') and not said.lstrip().startswith(NOT_A_PROMPT):  # a prompt starts a turn; a notification or a local command's echo does not
                turn = {'n': len(out['turns']) + 1, 'at': (d.get('timestamp') or '')[11:16], 'prompt': ' '.join(said.split())[:60], 'usd': 0.0,
                        'cache_write_usd': 0.0, 'req': 0, 'ctx': [0, 0], 'poll_only': 0, 'tools': 0, 'writes': 0}
                out['turns'].append(turn)
        if t == 'assistant':
            k = d.get('requestId') or d.get('uuid')
            if turn and d['message'].get('model') != '<synthetic>':
                reqs[k] = (turn, short(d['message'].get('model')), d['message'].get('usage') or {}, reqs[k][3] if k in reqs else set())
            for x in d['message'].get('content') or []:
                if x.get('type') != 'tool_use' or x['id'] in seen_tool:
                    continue
                seen_tool.add(x['id'])
                out['tools'][x['name']] += 1
                inp = x.get('input') or {}
                made[x['id']] = [turn['n'] if turn else 0, (d.get('timestamp') or '')[11:19], x['name'],  # a script that threw gets a synthetic call with no code
                                 '(script threw; its code is in an earlier REPL call)' if x['id'].startswith('repl-error-') else
                                 ' '.join(str(inp.get('command') or inp.get('code') or json.dumps(inp, ensure_ascii=False)).split())[:300]]
                if turn:
                    turn['tools'] += 1
                    if k in reqs:
                        reqs[k][3].add(x['name'])
                    if x['name'] in ('Edit', 'Write', 'NotebookEdit') and '/scratchpad/' not in str(inp.get('file_path')):
                        turn['writes'] += 1
                if x['name'] == 'Skill':
                    out['skills'].append(inp.get('skill'))
                    entry(str(inp.get('skill') or '?').split(':')[-1])['calls'] += 1  # 'plugin:skill' is the skill's folder name
                if x['name'] in ('Bash', 'REPL'):
                    text = str(inp.get('command') or inp.get('code') or '')
                    hit = DESTRUCTIVE.search(text)
                    if hit:  # the line that holds it, with the turn it ran in (0: before the first prompt)
                        a, b = text.rfind('\n', 0, hit.end() - 1) + 1, text.find('\n', hit.end() - 1)
                        out['destructive'].append([turn['n'] if turn else 0, x['name'], text[a:b if b >= 0 else None].strip()[:160]])
                if x['name'] == 'Agent':
                    out['agents'].append((inp.get('subagent_type'), inp.get('model') or 'default', inp.get('description')))
        if t == 'user' and isinstance(d['message'].get('content'), list):
            for x in d['message']['content']:
                if x.get('type') != 'tool_result':
                    continue
                s = json.dumps(x.get('content'), ensure_ascii=False)
                for k, p in PATTERNS.items():
                    if re.search(p, s):
                        out['events'][k] += 1
                for m in (REAL_BLOCK if x.get('is_error') else REFUSED).finditer(s):  # other text may only quote a block
                    blocks[html.unescape(m.group(1))[:160]] = True  # a REPL event holds the message HTML-escaped
                if x.get('is_error'):
                    out['errors'].append(s[:160])
                    c = x.get('content')
                    said = c if isinstance(c, str) else ' '.join(str(b.get('text') or '') for b in c or [] if isinstance(b, dict))
                    said = ' '.join(said.split())  # a shell prints the output first and the failure last: keep both ends
                    out['error_calls'].append(made.get(x.get('tool_use_id'), [0, '', '?', '']) + [said if len(said) <= 600 else said[:300] + ' … ' + said[-300:]])
    for turn, m, u, used in reqs.values():
        c, size = cost(m, u), context(u)
        turn['usd'] += sum(c.values())
        turn['cache_write_usd'] += c.get('cache_write', 0)
        turn['ctx'] = [min(turn['ctx'][0] or size, size), max(turn['ctx'][1], size)]
        turn['req'] += 1
        turn['poll_only'] += used == {'Poll'}
    for turn in out['turns']:
        turn['usd'], turn['cache_write_usd'] = round(turn['usd'], 2), round(turn['cache_write_usd'], 2)
    out['blocks'] = list(blocks)
    out['events']['hook_block'] = len(blocks)
    out['resumes'] = len(resumes)
    out['loaded'] = [(p, ty, n) for p, (ty, n) in loaded.items()]
    out['skills'] = list(dict.fromkeys(s for s in out['skills'] if s))
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # prompts hold non-ASCII text; a Windows console is cp1252
    args = sys.argv[1:]
    slug = args[args.index('--cwd-slug') + 1] if '--cwd-slug' in args else None
    path = find(args[0], slug)
    base = path[:-6]
    rows = [('main', '-', usage(path))]
    sub_bodies = Counter()
    for sub in sorted(glob.glob(base + '/subagents/*.jsonl'), key=os.path.getmtime):
        sub_bodies.update(name for d in lines(sub) for name, _ in bodies(d))
        meta = json.load(open(sub[:-6] + '.meta.json')) if os.path.exists(sub[:-6] + '.meta.json') else {}
        rows.append((meta.get('agentType', '?'), meta.get('description', '')[:40], dict(usage(sub), compactions=compactions(sub))))
    mt = main_thread(path)
    mt['compactions'] = compactions(path)
    mt['subagent_bodies'] = dict(sub_bodies)
    if '--json' in args:
        print(json.dumps({'agents': rows, 'main': mt}, default=list, ensure_ascii=False, indent=1))
        return
    print(f'# {os.path.basename(path)}  resumes: {mt["resumes"]}')
    print(f'{"agent":10} {"description":40} {"model":12} {"req":>4} {"cache_read":>10} {"cache_wr":>9} {"out":>7} {"usd":>7}  span')
    total, parts = 0.0, Counter()
    for a, desc, u in rows:
        tk = u['tokens']
        total += u['usd']
        parts.update(u['usd_parts'])
        print(f'{a:10} {desc:40} {"/".join(u["models"]):12} {u["requests"]:4} {tk.get("cache_read_input_tokens", 0):10} '
              f'{tk.get("cache_creation_input_tokens", 0):9} {tk.get("output_tokens", 0):7} {u["usd"]:7.2f}  {u["span"]}')
    print(f'total usd {total:.2f}  mix: ' + ', '.join(f'{k} {v / (total or 1):.0%}' for k, v in parts.most_common()))
    print('main by context: ' + ', '.join(f'{b} {n} req {usd:.2f} usd' for b, (n, usd) in rows[0][2]['bands'].items()))
    print(f'\n{"agent":10} {"ctx0_k":>6} {"peak_k":>6} {"repl":>4} {"poll_only":>9} {"ctx_mode":>8} {"cbm":>4} {"folds":>5} {"repl_folds":>10} {"repl_denials":>12}  findings in the final message')
    for a, _, u in rows:
        pc = u['plugin_calls']
        print(f'{a:10} {u["ctx0"] // 1000:6} {u["peak"] // 1000:6} {u["repl"]:4} {u["poll_only"]:9} '
              f'{pc.get("context-mode", 0):8} {pc.get("cbm", 0):4} {u["folds"]:5} {u["repl_folds"]:10} {u["repl_denials"]:12}  ' + (' '.join(f'{k}:{v}' for k, v in u['sev'].items()) or '-'))
    print('\nloaded:')
    for p, ty, n in mt['loaded']:
        print(f'  {ty or "?":8} {n:7} chars  {p}')
    print('hook messages:', dict(mt['hook_messages']) or 'none')
    print('skills:', mt['skills'])
    print('agent calls:', mt['agents'])
    print('tool calls:', dict(mt['tools'].most_common()))
    print('events:', dict(mt['events']), ' tool errors:', len(mt['errors']))
    for a, c in [('main', c) for c in mt['compactions']] + [(a, c) for a, _, u in rows[1:] for c in u['compactions']]:
        print(f'compaction {a} {c["at"]} {c["trigger"]}: {(c["pre"] or 0) // 1000}k -> {(c["post"] or 0) // 1000}k tokens, summary {c["summary_chars"]} chars; '
              f'next {c["calls"]} calls: {c["reads"]} Read, {c["reread"]} of a file read before it, {c["named"]} other calls name one'
              + (' (copied from another session)' if c['copied'] else ''))
    print('hook blocks:', len(mt['blocks']))
    for b in mt['blocks']:
        print('  block:', b)
    for e in mt['errors']:
        print('  err:', e)
    print('destructive commands:', len(mt['destructive']))
    for n, tool, c in mt['destructive']:
        print(f'  turn {n} {tool}: {c}')
    if '--errors' in args:
        print('\ntool errors, main thread')
        for n, at, tool, cmd, e in mt['error_calls']:
            print(f'  turn {n} {at} {tool}: {cmd}\n    {e}')
    if '--turns' in args:
        print(f'\n{"turn":>4} {"at":5} {"usd":>6} {"cw_usd":>6} {"req":>3} {"ctx_k":>9} {"poll":>4} {"writes":>6} | prompt')
        for t in mt['turns']:
            print(f'{t["n"]:4} {t["at"]:5} {t["usd"]:6.2f} {t["cache_write_usd"]:6.2f} {t["req"]:3} {t["ctx"][0] // 1000:4}-{t["ctx"][1] // 1000:<4} {t["poll_only"]:4} {t["writes"]:6} | {t["prompt"]}')
    if '--skills' in args:
        print(f'\nskill bodies, main thread\n{"skill":24} {"calls":>5} {"bodies":>6} {"chars":>8} {"copies":>6} {"after_compact":>13}')
        for name, s in sorted(mt['skill_bodies'].items(), key=lambda kv: -kv[1]['chars']):
            print(f'{name:24} {s["calls"]:5} {s["bodies"]:6} {s["chars"]:8} {s["copies"]:6} {s["after_compact"]:13}')
        print('always loaded at the first request, characters:', ', '.join(f'{k} {v}' for k, v in mt['always'].most_common() if v) or 'none')
        print('subagent bodies, left out of the table:', ', '.join(f'{k} {v}' for k, v in mt['subagent_bodies'].items()) or 'none')


if __name__ == '__main__':
    main()
