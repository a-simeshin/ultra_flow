# Approval

A change is built only after a human approves its plan. uf records every
approval in `.ultra_flow/changes/<change>/approval.json`, bound to the hash of
the plan and the configuration, with how it was given (`by`) and the human
message that gave it.

## Ways to approve

| `by` | How | Where uf sees it |
| --- | --- | --- |
| `phrase` | The human types a short affirmative message (`lgtm`, `approve 7f3a`, `ok add-auth`) while one change awaits approval | The prompt hook (`UserPromptSubmit`) |
| `command` | The human runs `/ultra_flow:approve <change>` | `UserPromptExpansion` on Claude Code, the raw prompt elsewhere |
| `auto` | Autonomous mode is on and the adversarial review of the current plan says `Verdict: PASS`; the agent runs `uf approve --auto <change>` | `uf approve --auto` checks the mode and `review.md` |

## Other frameworks that ask questions

Some frameworks ask the human yes or no questions (Pocock `grilling`,
Superpowers `brainstorming`, GSD discuss phases); their coexistence
descriptors list them in `question_skills`. When uf detects such a framework
in the project or among the installed plugins, a plain `yes` answers the
framework and never approves a change: the phrase must carry the nonce or the
change name (`approve 7f3a`, `ok add-auth`), and uf tells the human what to
type. `/ultra_flow:approve <change>` always works. Without such a framework, an
affirmative phrase approves the only pending change. The setting
`[approval] require_nonce = true` asks for the nonce in every project.

An empty prompt (GigaCode sends a second, empty `UserPromptSubmit`) is ignored.

## Autonomous mode

The human turns it on by typing `/ultra_flow:auto` (this session),
`/ultra_flow:auto <change>` (one change), and off with `/ultra_flow:auto off`.
Only the prompt hook reacts to the command, so text the model writes into a tool
call or a file never turns the mode on. uf protects `auto.json` from agent
writes.

`uf approve --auto <change>` approves only when:

1. autonomous mode covers the change (its `auto.json`, or a session of this
   project with the mode on);
2. `.ultra_flow/changes/<change>/review.md` starts with `Verdict: PASS`;
3. a line `Hash: <hash>` in it equals the current approval hash, so a review
   of an older plan or configuration does not count.

The record carries `by = "auto"` and the human message that turned the mode on.

## Runtimes

Only Claude Code tells typed text apart from generated prompts, and only at
session start (`source` on `SessionStart`). On other runtimes a loop or a
scheduled prompt looks like a typed message, so autonomous mode and loops
cannot be combined with approval by phrase there: use `/ultra_flow:approve`
or `uf approve --auto`.
