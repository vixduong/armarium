---
name: search-unknown-names-as-written
description: A name in a request that I do not recognise gets searched in its exact spelling before I map it to a similar known name
metadata:
  node_type: memory
  type: feedback
  originSessionId: 9c1642ba-9bf9-48ae-bfb9-8f53c5a3812b
  modified: 2026-12-03T09:41:37.798Z
---

A project, tool or repo name I do not recognise: search it as written (`gh search repos <name>`, then WebSearch) before treating it as a misspelling, and say in the reply which match I took.

**Why:** On 2026-12-03 I read the user's "pstack" as garrytan/gstack, researched the wrong kit and filed vixduong/armarium-audits#46 citing it. The user had to name the repo, and one more turn went to fixing the issue. One `gh search repos pstack` call found it. The user asked for this to be fixed outside the rule set; the wording of the rule is my own.

**How to apply:** Before the first research call or subagent prompt that names an outside project. See [[pstack-is-cursor-plugins]].
