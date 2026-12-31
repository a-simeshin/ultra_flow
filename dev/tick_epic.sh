#!/bin/sh
# Tick closed issues in their epic tracking issue: dev/tick_epic.sh <epic-issue>
set -e
body=$(gh issue view "$1" --json body -q .body)
for n in $(printf '%s\n' "$body" | sed -n 's/^- \[ \] #\([0-9]*\).*/\1/p'); do
  [ "$(gh issue view "$n" --json state -q .state)" = CLOSED ] && body=$(printf '%s\n' "$body" | sed "s/^- \[ \] #$n\$/- [x] #$n/")
done
gh issue edit "$1" --body "$body" >/dev/null
printf '%s\n' "$body" | grep -c '^- \[x\]'
