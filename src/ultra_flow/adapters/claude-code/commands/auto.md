---
description: Turn ultra_flow autonomous mode on or off
disable-model-invocation: true
---
The ultra_flow prompt hook records autonomous mode when the human runs
`{{CMD:auto}}` (this session), `{{CMD:auto}} <change>` (one change) or
`{{CMD:auto}} off`. In autonomous mode a PASS verdict of the adversarial review
in `.ultra_flow/changes/<change>/review.md` approves the change through
`uf approve --auto <change>`. Do not edit any file under `.ultra_flow/`
yourself. Show the human the context the hook added; if it added nothing, say
that autonomous mode did not change.
