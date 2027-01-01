---
description: Approve the pending ultra_flow change
disable-model-invocation: true
---
The ultra_flow prompt hook records the approval of the pending change when the
human types `approve <nonce>` or runs `/ultra_flow:approve`; `/ultra_flow:approve setup`
approves the pending setup proposal. Do not edit any file
under `.ultra_flow/` yourself. Show the human the context the hook added (the
change name and that building may start); if the hook added nothing, say that
no approval request is pending and that the next step is
`uf approve --request <change>`.
