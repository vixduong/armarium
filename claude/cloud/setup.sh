#!/bin/bash
# Cloud install (docs/cloud.md): the setup script of a claude.ai/code environment clones this repo and runs this file as root,
# before Claude Code starts. Every path ends in exit 0: a setup script that fails can stop the session from starting.
set -x
R=$(cd "$(dirname "$0")/.." && pwd)
PATH=$PATH:/opt/node22/bin  # where the cloud VM keeps claude (2026-12); the setup script's own PATH is not documented
mkdir -p ~/.claude
cp -R "$R/common/." "$R/unix/." ~/.claude/ || exit 0
E=~/.claude/settings.example.json S=~/.claude/settings.json; [ -s "$S" ] || echo '{}' > "$S"
# from the example: the three blocking PreToolUse hooks, the ponytail level and skillOverrides; the rest is for a local machine
jq -s '.[0] * {hooks:{PreToolUse:.[1].hooks.PreToolUse}, env:{PONYTAIL_DEFAULT_MODE:.[1].env.PONYTAIL_DEFAULT_MODE}, skillOverrides:.[1].skillOverrides}' "$S" "$E" > "$S.new" && mv "$S.new" "$S"
echo off > ~/.claude/.ponytail-band  # hides ponytail's band above the prompt, as `/ponytail band off` does
: > ~/.claude/.ponytail-statusline-nudged  # ponytail offers its statusline badge once per machine, and every cloud VM is a new one
# the plugins the example turns on, each from its marketplace repo
jq -r '. as $s | .enabledPlugins | to_entries[] | select(.value) | "\($s.extraKnownMarketplaces[.key | split("@")[1]].source.repo) \(.key)"' "$E" |
while read -r repo plugin; do claude plugin marketplace add "$repo" </dev/null && claude plugin install "$plugin" </dev/null; done
# the skills of update-skills.py, then the example's two SessionStart hooks that fix up installed skills, run once
python3 ~/.claude/bin/update-skills.py </dev/null
jq -r '.hooks.SessionStart[].hooks[].command | select(test("/hooks/skill-"))' "$E" | while read -r cmd; do bash -c "$cmd" </dev/null; done
exit 0
