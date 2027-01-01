---
type: Reference
title: "Ktor testing practices"
topic: ktor-testing
version: 2
tags: [kotlin, ktor, ktor3, testing]
---
# Ktor testing practices

Load modules explicitly in `testApplication`. Since Ktor 3 the test
application no longer reads modules from `application.conf`; call the
module functions inside `application { }` (or point `environment` at a test
configuration file). A test that relies on automatic loading starts an empty
application and fails with 404s.

`externalServices { hosts(...) }` mocks only requests made through the test
application's own client engine, that is the `client` property or a client
from `createClient { }`. An `HttpClient()` the application builds for itself
calls the real network, even inside the test. So the module takes its outbound
client as a parameter, production passes a real client, and the test passes
`createClient { }` configured like production (content negotiation, auth).
`hosts` matches on scheme, host and port, so write the upstream URL
exactly as the application calls it.

Do not keep the injected client in a global or `lazy` property. The test
application closes its client at the end of each test, so the second test
reuses a closed client and fails with "Parent Job is Completed". Pass it down
as a parameter instead.

Test a client-only component (an API wrapper without a server) with
`MockEngine` rather than `testApplication`. Reserve a real engine on a socket
for behaviour the test host does not exercise, such as timeouts on a real
connection.
