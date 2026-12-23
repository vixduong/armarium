# Agent tuning

Read before changing an agent's `model`/`effort` or overriding it for one call. Current values live in each `agents/*.md` frontmatter; this file holds the why and the triggers.

## Tiers (cheapest first)
| Tier | For | Budget |
|---|---|---|
| `haiku` | recon, lookup, running known commands — a mistake is cheap to spot, loops are short | main pool |
| `sonnet` | well-scoped implementation against a spec | main pool |
| `opus` | judgment: review; work that stays hard even with a clear spec (migration, perf) | main pool |
| `fable` | one-way doors: major refactor or migration, architecture; long unattended runs; Opus at `high` still falls short | own weekly limit, ~1 call per run |

Effort (`low` → `medium` → `high` → `xhigh` → `max`) buys depth, not knowledge: `xhigh` is waste where `low` answers. Routine work stays in the main pool to protect the Fable limit.

## Result not good enough → escalate in this order
1. Give the agent a way to verify its own work: a test, a build, a script.
2. Raise effort one level.
3. Move one model up, starting at a lower effort than the smaller model used.

Checkable batch → run everything at `low`, re-run only the failures at `high`. Past `high`, one more effort level can cost as much as the next model: test the next model at a lower effort first (Opus past `high` → Fable at `high`).

**Escalate only.** A per-call `model` raises an agent's tier, never lowers it; the only drops are the "Drop when" cells, used when their condition holds and named in the report. A review moved to a cheap tier fails silently: you see it only as the bug it missed. The hook `agent-no-downgrade` blocks any other drop.

**Effort of a review.** A `reviewer` or `oracle` call from a session on opus or fable above `medium` passes that session's effort: run `printenv CLAUDE_EFFORT` in Bash to read it, and tell a subagent your level. `agent-no-downgrade` blocks a lower one.

## Per agent
| Agent | Default | Why | Raise when | Drop when |
|---|---|---|---|---|
| `explorer` | haiku / medium | recon is collection, not judgment | sonnet / high: area spans generated or vendored code and the map will be trusted for a write | low: parent already named the exact files and symbols |
| `researcher` | haiku / medium | lookup, not judgment | sonnet / high: answer decides an architecture, dependency, or migration; or sources conflict and must be weighed | — |
| `worker` | sonnet / high | only agent that writes product code | fable: parent flagged the change as architecturally risky | haiku / medium: mechanical, fully specified edits that a test or build checks |
| `general-purpose` | inherits the main model; pass `model` per call: sonnet / high for a spec or doc written against settled decisions, reviewed afterwards | built in, no frontmatter, so `agent-no-downgrade` cannot check it; writes specs, docs and other prose | opus / high: the text decides money, migration or a public contract | — |
| `reviewer` | opus / medium | review is judgment on a diff someone else wrote; the agent's evidence rule (file, line, proof) checks its own findings | the main session's effort when that session is on opus or fable above medium (a sonnet or haiku main session keeps the default). One level above that: a review at it missed a bug, or the diff is hard to undo (auth or permission, secrets, money, migration). fable / xhigh: major data migration, final pre-merge re-check | — |
| `oracle` | fable / medium | judgment with no tool output to lean on; `medium` is enough for a scoped question; the one agent that spends Fable — decisions, not lookups | the main session's effort when that session is on opus or fable above medium, as "Effort of a review" says | opus / high, else sonnet / high, or at the main session's effort when that is higher, when the Fable limit is exhausted; say so in the report |
