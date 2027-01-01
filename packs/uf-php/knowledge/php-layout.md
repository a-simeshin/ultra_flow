---
type: Reference
title: "PHP packages and Composer"
topic: php-layout
version: 1
tags: [php, php84, build]
---
# PHP packages and Composer

Match namespaces to the PSR-4 roots in composer.json. Keep web and CLI
entry points thin so both can call the same application services. Declare
required PHP extensions alongside the runtime constraint.

Commit the lockfile for applications. Run Composer install from that lockfile
and put the project's vendor/bin first on PATH for checks. Run composer audit
after dependency changes. Review the dependency path and the fixed release
before updating the lockfile. Look up APIs in Context7 at the locked versions.
