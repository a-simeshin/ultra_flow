---
type: Reference
title: "Doctrine and Messenger"
topic: symfony-persistence
version: 1
tags: [symfony, symfony8, php, db, messaging]
---
# Doctrine and Messenger

Keep the transaction boundary in the application service. Review generated
Doctrine migrations for destructive operations and test the upgrade from the
previous schema. Clear the entity manager before verifying a persisted value.

Send identifiers through Messenger and reload entities in the handler. Plan
for retries by recording the delivery key with the write. Exercise a duplicate
message and a failed transaction in integration tests.
