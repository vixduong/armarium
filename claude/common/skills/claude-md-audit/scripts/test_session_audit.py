"""Self-test for session_audit.py: python3 -I test_session_audit.py
Builds a tiny transcript (main + one subagent) in a temp dir and checks the context, cost-mix,
plugin, Code Mode and loaded-file facts the script reports."""
import json, os, re, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")  # the checks print ✓; a cp1252 console on Windows cannot

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'session_audit.py')
FOLD = 'ctx_search({queries:["x"], source:"s1"}) searches the whole ' 'output (5000 B).'  # split: write-fold-guard refuses the whole phrase
STORED = 'The full output (5758 B) is stored as s3b; above is the ' 'best-matching part.'  # context-mode's Read fold


def asst(req, model, tool, tid, cr=0, cw=0, inp=0, out=0):
    return {'type': 'assistant', 'requestId': req, 'timestamp': '2026-11-23T10:00:00Z',
            'message': {'model': model, 'usage': {'input_tokens': inp, 'output_tokens': out,
                        'cache_read_input_tokens': cr, 'cache_creation_input_tokens': cw},
                        'content': [{'type': 'tool_use', 'id': tid, 'name': tool, 'input': {}}]}}


def result(tid, text):
    return {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': tid, 'content': text}]}}


def att(a):
    return {'type': 'attachment', 'attachment': a}


d = tempfile.mkdtemp()
main = os.path.join(d, 'abc.jsonl')
os.makedirs(os.path.join(d, 'abc', 'subagents'))
sub = os.path.join(d, 'abc', 'subagents', 'agent-1.jsonl')
rows = [
    att({'type': 'instructions', 'files': [{'path': '/u/.claude/CLAUDE.md', 'type': 'User', 'content': 'x' * 100},
                                           {'path': '/u/.nvm/CLAUDE.md', 'type': 'Project', 'content': 'y' * 50}]}),
    att({'type': 'hook_system_message', 'hookName': 'SessionStart:startup',
         'content': 'codebase-memory-mcp: no CBM daemon is running, so graph augmentation is skipped.'}),
    asst('r1', 'claude-opus-5-5', 'REPL', 't1', cr=30000, cw=7000, inp=10, out=100),
    result('t1', FOLD),
    asst('r2', 'claude-opus-5-5', 'Poll', 't2', cr=40000, inp=5, out=10),
    asst('r3', 'claude-opus-5-5', 'mcp__plugin_context-mode_context-mode__ctx_search', 't3', cr=50000),
    asst('r4', 'claude-opus-5-5', 'mcp__codebase-memory-mcp__search_graph', 't4', cr=45000),
]
open(main, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
advised = asst('s3', 'claude-sonnet-5-5', 'Bash', 'b3', cr=22000)
advised['message']['usage']['iterations'] = [  # an advisor call: billed at its own model, absent from the top-level usage
    {'type': 'message', 'cache_read_input_tokens': 22000},
    {'type': 'advisor_message', 'model': 'claude-opus-5-5', 'input_tokens': 1_000_000, 'output_tokens': 0},
    {'type': 'advisor_message', 'model': 'claude-unknown-9', 'input_tokens': 5}, {'type': 'advisor_message', 'model': 'claude-unknown-9'}]
srows = [asst('s1', 'claude-sonnet-5-5', 'Bash', 'b1', cr=20000), result('b1', FOLD),
         asst('s2', 'claude-sonnet-5-5', 'Bash', 'b2', cr=21000), result('b2', STORED), advised]
open(sub, 'w').write('\n'.join(json.dumps(r) for r in srows) + '\n')
json.dump({'agentType': 'worker', 'description': 'fix it'}, open(sub[:-6] + '.meta.json', 'w'))

fails = 0
def check(name, ok, detail=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name, str(detail)[:120])

p = subprocess.run([sys.executable, '-I', SCRIPT, main, '--json'], capture_output=True, text=True)
check('json run exits 0', p.returncode == 0, p.stderr)
data = json.loads(p.stdout) if p.returncode == 0 else {'agents': [[0, 0, {}], [0, 0, {}]], 'main': {}}
m, s = data['agents'][0][2], data['agents'][1][2]
check('main first-request context', m.get('ctx0') == 37010, m.get('ctx0'))
check('main peak context', m.get('peak') == 50000, m.get('peak'))
check('main poll-only requests', m.get('poll_only') == 1, m.get('poll_only'))
check('main REPL calls', m.get('repl') == 1, m.get('repl'))
check('main plugin calls', m.get('plugin_calls') == {'context-mode': 1, 'cbm': 1}, m.get('plugin_calls'))
check('main folds', m.get('folds') == 1, m.get('folds'))
check('no repl_ call: repl_folds and repl_denials are 0', (m.get('repl_folds'), m.get('repl_denials'), s.get('repl_folds'), s.get('repl_denials')) == (0, 0, 0, 0),
      (m.get('repl_folds'), m.get('repl_denials'), s.get('repl_folds'), s.get('repl_denials')))
parts = m.get('usd_parts') or {}
check('cost parts add up', parts and abs(sum(parts.values()) - m.get('usd', -1)) < 0.011, parts)
check('subagent folds (a ctx_search pointer, a stored-output notice), no plugin calls', s.get('folds') == 2 and s.get('plugin_calls') == {}, (s.get('folds'), s.get('plugin_calls')))
check('subagent first-request context', s.get('ctx0') == 20000, s.get('ctx0'))
check('advisor calls priced at their own model', s.get('advisor_usd') == 4.0, s.get('advisor_usd'))
check('advisor tokens and model are counted', s.get('tokens', {}).get('input_tokens') == 1_000_005 and s.get('models', {}).get('opus-5-5') == 1, (s.get('tokens'), s.get('models')))
check('an unpriced advisor model is reported once', p.stderr.count('claude-unknown-9') == 1, p.stderr[-300:])
check('advisor cost counts in the agent total', abs(s.get('usd', 0) - 4.01) < 0.001, s.get('usd'))
o56 = os.path.join(d, 'o56.jsonl')  # a request on claude-opus-5-6 that calls an advisor on the same model
row = asst('o1', 'claude-opus-5-6', 'Bash', 'o1', inp=1_000_000)
row['message']['usage']['iterations'] = [{'type': 'message', 'input_tokens': 1_000_000},
                                         {'type': 'advisor_message', 'model': 'claude-opus-5-6', 'input_tokens': 1_000_000}]
open(o56, 'w').write(json.dumps(row) + '\n')
q = subprocess.run([sys.executable, '-I', SCRIPT, o56, '--json'], capture_output=True, text=True)
o = json.loads(q.stdout)['agents'][0][2] if q.returncode == 0 else {}
check('opus-5-6: a request and its advisor call are priced, with no warning', (o.get('usd'), o.get('advisor_usd')) == (8.0, 4.0) and 'no price' not in q.stderr,
      (o.get('usd'), o.get('advisor_usd'), q.stderr[-200:]))


def priced(model, inp=0, out=0, advisor=None):
    """usd, advisor_usd and stderr of a one-request transcript on model; advisor: the model of one advisor call of 1M input tokens."""
    f = os.path.join(d, 'priced.jsonl')
    row = asst('p1', model, 'Bash', 'p1', inp=inp, out=out)
    if advisor:
        row['message']['usage']['iterations'] = [{'type': 'message', 'input_tokens': inp, 'output_tokens': out},
                                                 {'type': 'advisor_message', 'model': advisor, 'input_tokens': 1_000_000}]
    open(f, 'w').write(json.dumps(row) + '\n')
    q = subprocess.run([sys.executable, '-I', SCRIPT, f, '--json'], capture_output=True, text=True)
    a = json.loads(q.stdout)['agents'][0][2] if q.returncode == 0 else {}
    return a.get('usd'), a.get('advisor_usd'), q.stderr


check('sonnet-5-6: 2 USD in and 10 out per million tokens', priced('claude-sonnet-5-6', inp=1_000_000, out=1_000_000)[:2] == (12.0, 0.0), priced('claude-sonnet-5-6', inp=1_000_000, out=1_000_000))
check('a [1m] suffix is priced as its base model', priced('claude-opus-5-6[1m]', inp=1_000_000, out=1_000_000)[:2] == (24.0, 0.0), priced('claude-opus-5-6[1m]', inp=1_000_000, out=1_000_000))
dated = priced('claude-sonnet-5-6-20261220', inp=1_000_000, advisor='claude-opus-5-6-20261220')
check('a dated id is priced as its base model, on a request and on an advisor call', dated[:2] == (6.0, 4.0) and 'no price' not in dated[2], dated)
both = [priced(m, inp=1_000_000)[0] for m in ('claude-sonnet-5-6-20261220[1m]', 'claude-sonnet-5-6[1m]-20261220')]
check('a date and a [1m] suffix together, in either order, are priced as the base model', both == [2.0, 2.0], both)
unknown = priced('claude-unknown-9-20261220', inp=1_000_000, advisor='claude-unknown-9[1m]')
check('an unknown model with a suffix still costs 0 and its advisor call warns', unknown[:2] == (0.0, 0.0) and 'no price for advisor model claude-unknown-9[1m]' in unknown[2], unknown)
loaded = [f[0] for f in data['main'].get('loaded', [])]
check('loaded instruction files', '/u/.nvm/CLAUDE.md' in loaded and '/u/.claude/CLAUDE.md' in loaded, loaded)
hm = data['main'].get('hook_messages', {})
check('hook system messages', any('no CBM daemon' in k for k in hm), hm)

p = subprocess.run([sys.executable, '-I', SCRIPT, main], capture_output=True, text=True)
check('text run exits 0', p.returncode == 0, p.stderr)
check('text shows loaded files and fold follow-up', '/u/.nvm/CLAUDE.md' in p.stdout and 'folds' in p.stdout, p.stdout[-300:])
check('text table has the repl_folds and repl_denials columns', 'repl_folds' in p.stdout and 'repl_denials' in p.stdout, p.stdout[-400:])

# Code Mode's nested calls (ids starting repl_): one folded Bash result (also in toolUseResult), one denied Read, one folded
# non-repl result, and the REPL event that copies the first result. Each repl_ call counts once, on its first or its repeated
# user line. A real transcript marks a nested call's assistant line model '<synthetic>' (no usage), and a denial is an is_error
# result: a successful Read that only quotes the denial text, or a denied Bash, is not a Read denial.
DENIED = 'Error: /x/f.js: Permission denied for Read: context-mode: 22800-byte file, over the one-read limit'
cm = os.path.join(d, 'cm.jsonl')
folded = result('repl_1', FOLD)
folded['toolUseResult'] = FOLD
denied = result('repl_2', DENIED)
denied['message']['content'][0]['is_error'] = True
denied_bash = result('repl_3', DENIED)
denied_bash['message']['content'][0]['is_error'] = True
rows = [asst('c1', '<synthetic>', 'Bash', 'repl_1'), folded, asst('c2', '<synthetic>', 'Read', 'repl_2'), denied, denied,
        asst('c3', 'claude-sonnet-5-5', 'Bash', 'b3'), result('b3', STORED),
        asst('c4', 'claude-sonnet-5-5', 'REPL', 't4'), result('t4', 'repl_1 -> ' + FOLD),
        asst('c5', '<synthetic>', 'Bash', 'repl_3'), denied_bash,
        asst('c6', '<synthetic>', 'Read', 'repl_4'), result('repl_4', 'Permission denied for Read: context-mode: 48566-byte file, over the one-read limit (quoted)')]
open(cm, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
p = subprocess.run([sys.executable, '-I', SCRIPT, cm, '--json'], capture_output=True, text=True)
c = json.loads(p.stdout)['agents'][0][2] if p.returncode == 0 else {}
check('repl_folds counts a folded repl_ result once, not its REPL event copy or a non-repl fold', c.get('repl_folds') == 1, c.get('repl_folds'))
check('repl_denials counts a denied repl_ Read once (two user lines), not a denied Bash or a successful Read quoting the text', c.get('repl_denials') == 1, c.get('repl_denials'))
check('synthetic nested rows add no request', c.get('requests') == 2, c.get('requests'))
check('folds still counts every folded result', c.get('folds') == 3, c.get('folds'))

# A second transcript: two prompts, a Flow line and an Exit list (the old CLAUDE.md asked for both; the script no longer
# reports them), a skill call, one real hook block (shown twice, as Code Mode does) beside hook source that only quotes the word.
BLOCK = "Permission denied for Bash: PreToolUse:Bash hook error: [~/.claude/hooks/bash-ban-shell-writes]: BLOCKED: 'echo > f' writes a file from Bash."


def at(row, ts):
    row['timestamp'] = '2026-11-23T' + ts + 'Z'
    return row


def says(req, text, ts, model='claude-fable-5-2', **kw):
    row = at(asst(req, model, 'Read', 'x' + req, **kw), ts)
    row['message']['content'] = [{'type': 'text', 'text': text}]
    return row


def calls(req, tool, inp, ts, **kw):
    row = at(asst(req, 'claude-fable-5-2', tool, 'x' + req, **kw), ts)
    row['message']['content'][0]['input'] = inp
    return row


def prompt(text, ts):
    return at({'type': 'user', 'origin': {'kind': 'human'}, 'message': {'content': text}}, ts)  # a typed prompt carries this origin


def failed(tid, text):
    row = result(tid, text)
    row['message']['content'][0]['is_error'] = True
    return row


two = os.path.join(d, 'two.jsonl')
os.makedirs(os.path.join(d, 'two', 'subagents'))
rows = [
    prompt('do the thing', '10:00:00'),
    says('q1', 'Flow: Code flow (`tdd`)', '10:00:05', cr=1000),
    calls('q2', 'Skill', {'skill': 'tdd'}, '10:00:10', cr=1000),
    calls('q3', 'Write', {'file_path': '/repo/a.py'}, '10:00:20', cr=1000),
    calls('q4', 'Bash', {'command': 'echo > f'}, '10:00:30', cr=1000), failed('xq4', BLOCK),
    calls('q5', 'REPL', {}, '10:00:40', cr=1000), result('xq5', '- "Bash", refused: "' + BLOCK.replace('>', '&gt;') + '\n"'),  # Code Mode escapes it
    calls('q6', 'Read', {'file_path': '/repo/hook'}, '10:00:50', cr=1000), result('xq6', 'print("BLOCKED: %s writes a file")\nBLOCK = "' + BLOCK.replace('echo', 'cat') + '"'),  # hook source, and a test file that quotes a block
    says('q7', 'Done.\n\n## Exit\n\n- ✓ gate green: `bin/check` exit 0', '10:01:00', cr=1000),
    prompt('commit', '11:30:00'),
    calls('q8', 'Write', {'file_path': '/repo/b.py'}, '11:30:05', cw=150000),
    {**prompt('<task-notification>\n<task-id>b1</task-id>', '11:30:07'), 'origin': {'kind': 'task-notification'}},  # not a prompt
    {**prompt('<local-command-stdout>Set model</local-command-stdout>', '11:30:08'), 'origin': None},  # nor is this
    calls('q9', 'Read', {'file_path': '/repo/b.py'}, '11:30:10', cr=450000),
    says('q10', 'Checks so far:\n- ✓ pushed', '11:30:20'),
    says('q11', '## Exiting early is not a list. No list in the last reply.', '11:30:30'),
]
open(two, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
review = '## Review\n\nNo P0 found.\n- P0-only re-check ran: none\n- HIGH-level summary\n\n**P1. One** a\n- **Finding P1: two**\n**1. HIGH: three**\n**Finding: MEDIUM, four.**'
sub2 = os.path.join(d, 'two', 'subagents', 'agent-1.jsonl')
open(sub2, 'w').write(json.dumps(says('v1', review, '10:00:45', model='claude-opus-5-5', cr=19000)) + '\n')
json.dump({'agentType': 'reviewer', 'description': 'review it'}, open(sub2[:-6] + '.meta.json', 'w'))

p = subprocess.run([sys.executable, '-I', SCRIPT, two, '--json'], capture_output=True, text=True, encoding='utf-8')  # the output holds ✓: Windows would decode it as cp1252
check('second transcript: json run exits 0', p.returncode == 0, p.stderr)
data = json.loads(p.stdout) if p.returncode == 0 else {'agents': [[0, 0, {}], [0, 0, {}]], 'main': {}}
t = data['main'].get('turns') or []
t = t if len(t) == 2 else [{}, {}]
check('one turn per prompt', len(data['main'].get('turns') or []) == 2, data['main'].get('turns'))
check('no Flow line, Exit list or lead-skill facts', 'flow' not in data['main'] and not [k for x in t for k in ('flow_first', 'exit', 'skills_before_write') if k in x], (data['main'].get('flow'), t))
check('writes outside the scratchpad, per turn', (t[0].get('writes'), t[1].get('writes')) == (1, 1), t)
check('turn cost: a cold write plus a read', abs(t[1].get('usd', 0) - 1.59) < 0.005, t[1].get('usd'))
m = data['agents'][0][2]
bands = m.get('bands') or {}
check('requests and cost per context band', bands.get('400-600k', [0])[0] == 1 and bands.get('<200k', [0])[0] == 10, bands)
check('turn costs add up to the agent cost', abs(sum(x.get('usd', 0) for x in t) - m.get('usd', -1)) < 0.011, (t[0].get('usd'), t[1].get('usd'), m.get('usd')))
check('no cold cache write report in the json', 'cold' not in m, m.get('cold'))
blocks = data['main'].get('blocks') or []
check('one real hook block, counted once', len(blocks) == 1 and 'echo > f' in blocks[0] and data['main'].get('events', {}).get('hook_block') == 1, (blocks, data['main'].get('events')))
check('severity counts from a subagent final message', data['agents'][1][2].get('sev') == {'P1': 2, 'HIGH': 1, 'MEDIUM': 1}, data['agents'][1][2].get('sev'))

p = subprocess.run([sys.executable, '-I', SCRIPT, two, '--turns', '--exits'], capture_output=True, text=True, encoding='utf-8')
check('--turns prints a row per prompt', p.returncode == 0 and '1.59' in p.stdout and 'commit' in p.stdout, p.stdout[-400:] + p.stderr[-200:])
check('--turns has no Flow or lead-skill column, and --exits prints nothing', 'flow1st' not in p.stdout and 'skills before the first write' not in p.stdout and '✓ gate green' not in p.stdout, p.stdout[-400:])

# A third transcript: one compaction. The files read before it, its summary, and what the next 20 tool calls read again.
three = os.path.join(d, 'three.jsonl')
rows = [
    prompt('long task', '10:00:00'),
    calls('k1', 'Read', {'file_path': '/repo/a.py'}, '10:00:10', cr=1000),
    calls('k2', 'Read', {'file_path': '/repo/b.py'}, '10:00:20', cr=1000),
    at({'type': 'system', 'subtype': 'compact_boundary', 'compactMetadata': {'trigger': 'auto', 'preTokens': 370000, 'postTokens': 50000}}, '10:02:00'),
    {'type': 'user', 'isCompactSummary': True, 'message': {'content': 'S' * 1234}},
    calls('k3', 'Read', {'file_path': '\\Repo\\a.py'}, '10:02:10', cr=1000),  # the same file, as Windows spells it
    calls('k3', 'Read', {'file_path': '/repo/a.py'}, '10:02:10', cr=1000),  # a nested call is written twice: one call
    calls('k4', 'Read', {'file_path': '/repo/c.py'}, '10:02:20', cr=1000),  # a first read is not a re-read
] + [calls('p%d' % i, 'Poll', {}, '10:03:00', cr=1000) for i in range(18)] + [
    calls('k5', 'Read', {'file_path': '/repo/b.py'}, '10:04:00', cr=1000),  # call 21 after the boundary: outside the window
]
open(three, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
p = subprocess.run([sys.executable, '-I', SCRIPT, three, '--json'], capture_output=True, text=True, encoding='utf-8')
comp = json.loads(p.stdout)['main'].get('compactions') if p.returncode == 0 else p.stderr[-200:]
check('a compaction: its tokens, summary size and the files read again in the next 20 tool calls',
      comp == [{'at': '11-23 10:02', 'trigger': 'auto', 'pre': 370000, 'post': 50000, 'summary_chars': 1234, 'calls': 20, 'reads': 2, 'reread': 1, 'named': 0, 'copied': False}], comp)
check('no compaction: an empty list', data['main'].get('compactions') == [], data['main'].get('compactions'))
p = subprocess.run([sys.executable, '-I', SCRIPT, three], capture_output=True, text=True, encoding='utf-8')
check('text run prints the compaction row', 'compaction main 11-23 10:02 auto: 370k -> 50k tokens, summary 1234 chars; next 20 calls: 2 Read, 1 of a file read before it' in p.stdout, p.stdout[-300:])

# A fourth transcript: what a row must not count, drop or hide. A fork copied its first boundary from session 'old'; its subagent compacts too.
four = os.path.join(d, 'four.jsonl')
os.makedirs(os.path.join(d, 'four', 'subagents'))
BOUNDARY = {'type': 'system', 'subtype': 'compact_boundary', 'compactMetadata': {'trigger': 'auto', 'preTokens': 300000, 'postTokens': 40000}}
rows = [dict(r, sessionId='old') for r in [
    calls('m1', 'Read', {'file_path': 'C:\\Repo\\a.py'}, '10:00:10'),
    calls('m2', 'Read', {}, '10:00:20'),
    calls('m0', 'Read', {'file_path': '/x/app/(site)/page one.tsx'}, '10:00:30'),
    at(dict(BOUNDARY), '10:02:00'),
    {'type': 'user', 'isCompactSummary': True, 'message': {'content': ['ab', {'type': 'text', 'text': 'cde'}]}},  # a list that holds a bare string beside a text block
]] + [dict(r, sessionId='new') for r in [
    calls('m3', 'Read', {}, '10:02:10'),  # a Read with no file_path is not a re-read of the one before the boundary
    calls('m4', 'Bash', {'command': 'sed -n 1,5p c:/repo/a.py'}, '10:02:20'),  # a read Bash made
    calls('m5', 'REPL', {'code': "await file('C:\\\\Repo\\\\a.py').text()"}, '10:02:30'),  # JS source doubles the backslash
    calls('m6', 'Bash', {'command': 'ls'}, '10:02:40'),
    calls('m7', 'Bash', {'command': 'cat c:/repo/a.py.bak /x/c:/repo/a.py'}, '10:02:50'),  # two other files whose paths hold the path of the first
    calls('m8', 'Bash', {'command': "wc -l '/x/app/(site)/page one.tsx'"}, '10:02:55'),  # a path that holds a space and parentheses
    calls('m9', 'Bash', {'command': 'echo done with c:/repo/a.py.'}, '10:02:58'),  # a full stop after the path
    at(dict(BOUNDARY), '10:05:00'),
]]
open(four, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
srows = [dict(r, sessionId='new') for r in [  # a subagent's records carry its parent's session id
    calls('s1', 'Read', {'file_path': '/repo/a.py'}, '10:00:10'), at(dict(BOUNDARY), '10:01:00'), calls('s2', 'Read', {'file_path': '/repo/a.py'}, '10:01:10')]]
open(os.path.join(d, 'four', 'subagents', 'agent-1.jsonl'), 'w').write('\n'.join(json.dumps(r) for r in srows) + '\n')
json.dump({'agentType': 'worker', 'description': 'long one'}, open(os.path.join(d, 'four', 'subagents', 'agent-1.meta.json'), 'w'))
p = subprocess.run([sys.executable, '-I', SCRIPT, four, '--json'], capture_output=True, text=True, encoding='utf-8')
got = json.loads(p.stdout) if p.returncode == 0 else {'main': {'compactions': p.stderr[-200:]}, 'agents': [0, [0, 0, {}]]}
row = {'trigger': 'auto', 'pre': 300000, 'post': 40000}
check('a compaction row: no path is no re-read, Bash and REPL calls that name the file, a copied boundary, a bare string in a summary list, a longer path that holds its path',
      got['main']['compactions'] == [dict(row, at='11-23 10:02', summary_chars=5, calls=7, reads=1, reread=0, named=4, copied=True),
                                     dict(row, at='11-23 10:05', summary_chars=0, calls=0, reads=0, reread=0, named=0, copied=False)], got['main']['compactions'])
check("a subagent's compaction is in its row", got['agents'][1][2].get('compactions') == [dict(row, at='11-23 10:01', summary_chars=0, calls=1, reads=1, reread=1, named=0, copied=False)],
      got['agents'][1][2].get('compactions'))
p = subprocess.run([sys.executable, '-I', SCRIPT, four], capture_output=True, text=True, encoding='utf-8')
check('text run: the copied boundary is marked and the subagent has its line',
      '4 other calls name one (copied from another session)' in p.stdout and 'compaction worker 11-23 10:01' in p.stdout, p.stdout[-500:] + p.stderr[-200:])
p = subprocess.run([sys.executable, '-I', SCRIPT, two], capture_output=True, text=True, encoding='utf-8')
check('default text: distinct hook blocks, bands, no Exit lists', 'hook blocks: 1' in p.stdout and '400-600k' in p.stdout and '✓ gate green' not in p.stdout, p.stdout[-400:])
check('default text: no cold cache write lines', 'cold cache write' not in p.stdout, p.stdout[-400:])
check('default text: no Flow lines', '\nflow:' not in p.stdout, p.stdout[-400:])
# Skill bodies (--skills). A body is a main-thread user text that starts 'Base directory for this skill:'. Three calls of one
# skill with two argument strings leave two bodies and a note; after a compaction one more body; a skill the user typed has a
# body and no call; a call nested in a REPL script counts; a tool result that quotes the opening is no body; a subagent's body
# is left out of the table and named.
def body(skill_dir, n, tid=None):
    row = {'type': 'user', 'isMeta': True, 'message': {'content': [{'type': 'text', 'text': 'Base directory for this skill: ' + skill_dir + '\n\n' + 'x' * n}]}}
    if tid:
        row['sourceToolUseID'] = tid
    return row


H = '/u/.claude/plugins/cache/humanizer/humanizer/4.0.0'
OPEN = len('Base directory for this skill: ' + H + '\n\n')
nested = at(asst('k6', '<synthetic>', 'Skill', 'repl_9'), '09:32:00')
nested['message']['content'][0]['input'] = {'skill': 'tdd'}
sk = os.path.join(d, 'sk.jsonl')
os.makedirs(os.path.join(d, 'sk', 'subagents'))
rows = [
    prompt('write three texts', '09:00:00'),
    calls('k1', 'Skill', {'skill': 'humanizer:humanizer', 'args': 'email'}, '09:00:05'), body(H, 1000, 'xk1'),
    calls('k2', 'Skill', {'skill': 'humanizer:humanizer', 'args': 'short'}, '09:00:10'), body(H, 1000, 'xk2'),
    calls('k3', 'Skill', {'skill': 'humanizer:humanizer', 'args': 'short'}, '09:00:15'), result('xk3', 'Skill humanizer: already loaded above; instructions unchanged'),
    calls('k4', 'Read', {'file_path': '/repo/t.jsonl'}, '09:00:20'), result('xk4', 'Base directory for this skill: ' + H + ' (quoted)'),
    {'type': 'system', 'subtype': 'compact_boundary', 'timestamp': '2026-11-23T09:30:00Z'},
    calls('k5', 'Skill', {'skill': 'humanizer:humanizer'}, '09:31:00'), body(H, 500, 'xk5'),
    body('/u/.claude/skills/grilling', 200),
    nested, body('/u/.claude/skills/tdd', 300, 'repl_9'),
]
open(sk, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
sub3 = os.path.join(d, 'sk', 'subagents', 'agent-1.jsonl')
open(sub3, 'w').write(json.dumps(body(H, 700)) + '\n')
json.dump({'agentType': 'general-purpose', 'description': 'rewrite it'}, open(sub3[:-6] + '.meta.json', 'w'))

p = subprocess.run([sys.executable, '-I', SCRIPT, sk, '--json'], capture_output=True, text=True, encoding='utf-8')
check('skills transcript: json run exits 0', p.returncode == 0, p.stderr)
mt = json.loads(p.stdout)['main'] if p.returncode == 0 else {}
sb = mt.get('skill_bodies') or {}
check('skill bodies: calls, bodies and characters of a skill loaded three times',
      {k: sb.get('humanizer', {}).get(k) for k in ('calls', 'bodies', 'chars')} == {'calls': 4, 'bodies': 3, 'chars': 3 * OPEN + 2500}, sb.get('humanizer'))
check('skill bodies: copies after the first, and how many of them follow a compaction',
      (sb.get('humanizer', {}).get('copies'), sb.get('humanizer', {}).get('after_compact')) == (2, 1), sb.get('humanizer'))
check('skill bodies: a typed skill has a body and no call', (sb.get('grilling', {}).get('calls'), sb.get('grilling', {}).get('bodies'), sb.get('grilling', {}).get('copies')) == (0, 1, 0), sb.get('grilling'))
check('skill bodies: a call nested in a REPL script counts', (sb.get('tdd', {}).get('calls'), sb.get('tdd', {}).get('bodies')) == (1, 1), sb.get('tdd'))
check('skill bodies: a tool result that quotes the opening adds no skill', sorted(sb) == ['grilling', 'humanizer', 'tdd'], sorted(sb))
check('skill bodies: a subagent body is named apart', mt.get('subagent_bodies') == {'humanizer': 1}, mt.get('subagent_bodies'))
p = subprocess.run([sys.executable, '-I', SCRIPT, sk, '--skills'], capture_output=True, text=True, encoding='utf-8')
row = next((l.split() for l in p.stdout.splitlines() if l.split()[:1] == ['humanizer']), [])
check('--skills prints one row per skill: calls, bodies, characters, copies, after a compaction', row == ['humanizer', '4', '3', str(3 * OPEN + 2500), '2', '1'], row or p.stdout[-300:] + p.stderr[-200:])
check('--skills names the subagent bodies it leaves out', 'subagent' in p.stdout and 'humanizer 1' in p.stdout, p.stdout[-300:])
p = subprocess.run([sys.executable, '-I', SCRIPT, sk], capture_output=True, text=True, encoding='utf-8')
check('default text: no skill body table', 'skill bodies' not in p.stdout, p.stdout[-300:])
# Always loaded at the first request: the characters of the skill listing, the agent listing, the MCP instructions, the output
# style and the text SessionStart hooks add, from the attachments before the first reply. A hook's JSON stdout is not counted
# beside the additionalContext it carries; a listing sent after the first reply is not in the first request.
al = os.path.join(d, 'al.jsonl')
rows = [
    att({'type': 'skill_listing', 'content': 's' * 300, 'skillCount': 3, 'isInitial': True}),
    att({'type': 'hook_success', 'hookEvent': 'SessionStart', 'content': 'p' * 50, 'stdout': 'p' * 50}),
    att({'type': 'hook_success', 'hookEvent': 'SessionStart', 'content': '', 'stdout': '{"hookSpecificOutput":{"additionalContext":"' + 'c' * 20 + '"}}'}),
    att({'type': 'hook_additional_context', 'hookEvent': 'SessionStart', 'content': ['c' * 20]}),
    att({'type': 'agent_listing_delta', 'addedLines': ['a' * 10, 'b' * 5], 'isInitial': True}),
    att({'type': 'mcp_instructions_delta', 'addedBlocks': ['m' * 7]}),
    att({'type': 'output_style_instructions', 'style': {'name': 'Concise', 'prompt': 'o' * 9}}),
    says('a1', 'hello', '08:00:00'),
    att({'type': 'skill_listing', 'content': 'z' * 99, 'skillCount': 1}),
]
open(al, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
p = subprocess.run([sys.executable, '-I', SCRIPT, al, '--json'], capture_output=True, text=True, encoding='utf-8')
always = json.loads(p.stdout)['main'].get('always') if p.returncode == 0 else p.stderr
check('always loaded: characters per source at the first request',
      always == {'skill_listing': 300, 'hook_text': 70, 'agent_listing': 15, 'mcp_instructions': 7, 'output_style': 9}, always)
p = subprocess.run([sys.executable, '-I', SCRIPT, al, '--skills'], capture_output=True, text=True, encoding='utf-8')
check('--skills prints the always-loaded sources', 'always loaded' in p.stdout and 'skill_listing 300' in p.stdout and 'hook_text 70' in p.stdout, p.stdout[-300:] + p.stderr[-200:])
# Destructive commands (CLAUDE.md Ask first): a Bash or REPL call that runs one is listed with its turn; a miss, or a
# mention inside an echo or a commit message, is not. SQL DROP is matched anywhere in the command, quotes included.
dz = os.path.join(d, 'dz.jsonl')
HITS = ['cd repo && git push --force origin main', 'git -C /r push -f', 'rm -rf build', 'sudo rm -r /tmp/x', 'git clean -fdx',
        'git branch -D old', 'psql -c "DROP TABLE users"', 'git reset --hard HEAD~1']
MISSES = ['git push origin main', 'git branch -d old', 'rm -f a.txt', 'git reset --soft HEAD~1', 'echo "never git push --force"',
          'git commit -m "docs: rm -rf and git reset --hard need a yes first"', 'grep -n "git clean" notes.md']
CODE = 'const x = await $`git -C ${R} reset --hard HEAD~1`;\n// rm -rf is not run here'
rows = [prompt('clean up', '12:00:00')] + [calls('d%d' % i, 'Bash', {'command': c}, '12:00:%02d' % i) for i, c in enumerate(HITS[:4] + MISSES[:4])]
rows += [prompt('now the rest', '12:10:00')] + [calls('e%d' % i, 'Bash', {'command': c}, '12:10:%02d' % i) for i, c in enumerate(HITS[4:] + MISSES[4:])]
rows += [calls('e9', 'REPL', {'code': CODE}, '12:10:50')]
open(dz, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
p = subprocess.run([sys.executable, '-I', SCRIPT, dz, '--json'], capture_output=True, text=True, encoding='utf-8')
got = json.loads(p.stdout)['main'].get('destructive') if p.returncode == 0 else p.stderr[-300:]
want = [[1, 'Bash', c] for c in HITS[:4]] + [[2, 'Bash', c] for c in HITS[4:]] + [[2, 'REPL', 'const x = await $`git -C ${R} reset --hard HEAD~1`;']]
check('destructive commands: each hit with its turn and tool, no miss or quoted mention', got == want, got)
p = subprocess.run([sys.executable, '-I', SCRIPT, dz], capture_output=True, text=True, encoding='utf-8')
check('text: destructive commands listed with their turn', 'destructive commands: 9' in p.stdout and '  turn 2 Bash: git branch -D old' in p.stdout, p.stdout[-500:])
# --errors: each failed call of the main thread with its turn, time, tool and command. An error over 600 characters keeps
# its first and last 300: a shell prints the output first and the failure last.
er = os.path.join(d, 'er.jsonl')
LONG = 'Exit code 1 ' + 'x' * 900 + ' no matches found: *ui*'
threw = calls('f5', 'REPL', {}, '13:05:20')  # a script that threw: Claude Code writes a synthetic call with this id and no code
threw['message']['content'][0]['id'], threw['message']['model'] = 'repl-error-1', '<synthetic>'
rows = [prompt('look', '13:00:00'), calls('f1', 'Bash', {'command': 'ls rules;\nhead rules/*ui*'}, '13:00:05'), failed('xf1', LONG),
        calls('f2', 'Bash', {'command': 'true'}, '13:00:09'), result('xf2', 'fine'),
        prompt('again', '13:05:00'), calls('f3', 'Read', {'file_path': '/gone.md'}, '13:05:02'), failed('xf3', [{'type': 'text', 'text': 'File does not exist.'}]),
        calls('f4', 'REPL', {'code': 'await $`false`'}, '13:05:10'), failed('xf4', 'exit 1'), threw, failed('repl-error-1', 'Thrown at 2:1'),
        failed('xnone', 'orphan')]
open(er, 'w').write('\n'.join(json.dumps(r) for r in rows) + '\n')
p = subprocess.run([sys.executable, '-I', SCRIPT, er, '--json'], capture_output=True, text=True, encoding='utf-8')
got = json.loads(p.stdout)['main'].get('error_calls') if p.returncode == 0 else p.stderr[-300:]
want = [[1, '13:00:05', 'Bash', 'ls rules; head rules/*ui*', LONG[:300] + ' … ' + LONG[-300:]], [2, '13:05:02', 'Read', '{"file_path": "/gone.md"}', 'File does not exist.'],
        [2, '13:05:10', 'REPL', 'await $`false`', 'exit 1'], [2, '13:05:20', 'REPL', '(script threw; its code is in an earlier REPL call)', 'Thrown at 2:1'],
        [0, '', '?', '', 'orphan']]
check('error calls: each failed call with its turn, time, tool, command, and the head and tail of its error', got == want, str(got)[-120:])
p = subprocess.run([sys.executable, '-I', SCRIPT, er, '--errors'], capture_output=True, text=True, encoding='utf-8')
check('--errors prints the command and the end of a long error', '  turn 1 13:00:05 Bash: ls rules; head rules/*ui*' in p.stdout and 'no matches found: *ui*' in p.stdout, p.stdout[-500:] + p.stderr[-200:])
p = subprocess.run([sys.executable, '-I', SCRIPT, er], capture_output=True, text=True, encoding='utf-8')
check('without --errors the command is not printed', p.returncode == 0 and 'head rules' not in p.stdout and 'tool errors: 5' in p.stdout, p.stdout[-300:])
# The skill audits against the short CLAUDE.md: no Route table, Flow line, Exit list, lead skill or numbered Code flow step,
# no route in ## Tools and no memory frontmatter.
stale = re.findall(r'Flow:|Done-when|Exit (?:table|honesty|list)|lead skill|Route|Code flow|CLAUDE\.md step|step 8|Report row|non-REPL|## Tools` route|frontmatter', open(os.path.join(HERE, '..', 'SKILL.md'), encoding='utf-8').read())
check('SKILL.md expects nothing the old CLAUDE.md asked for', not stale, stale)
sys.exit(1 if fails else 0)
