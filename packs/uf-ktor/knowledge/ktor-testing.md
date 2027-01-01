---
type: Reference
title: "Ktor testing practices"
topic: ktor-testing
version: 3
tags: [kotlin, ktor, ktor3, testing]
---
# Ktor testing practices

Pass each outbound `HttpClient` into the module and routes as a parameter.
`externalServices { hosts(...) }` mocks only requests made through the test
application's own engine (`client` or `createClient { }`); an `HttpClient()`
the application builds for itself calls the real network, even inside
`testApplication`. Production passes a real client, and the test passes
`createClient { }` configured like production (content negotiation, auth).

Never hold that client in a global, an object or a `lazy` property. The test
application closes its client when each test ends, so the next test reuses a
closed client and fails with "Parent Job is Completed" (or "Test engine is
already completed"), while the same test passes alone. The parameter also
makes the client replaceable and lets the application close the clients it
owns on shutdown.

Since Ktor 3, `testApplication` does not load modules from
`application.conf`: Context7 Ktor 3 migration guide.
