---
type: Reference
title: "Ktor project conventions"
topic: ktor-kit
version: 1
tags: [kotlin, ktor, ktor3, code]
---
# Ktor project conventions

Check the Ktor BOM or version catalog and use Context7 at the project's
resolved versions. A module that applies a separate `ktor.gradle.kts`
build script can be detected by filename. Confirm the server dependencies
when selecting Ktor in modules with inline build configuration.

Keep routing focused on transport and delegate business rules to services.
Centralize authentication, content negotiation and error translation.
Choose Netty or CIO consistently with the deployment model. Give outbound
clients an explicit owner and close them when that owner shuts down.
