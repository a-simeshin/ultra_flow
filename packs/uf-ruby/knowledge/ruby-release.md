---
type: Reference
title: "Reviewing a Ruby application bundle for release"
topic: ruby-release
version: 2
tags: [ruby, ruby34, build, ci, testing]
---
# Reviewing a Ruby application bundle for release

Upgrade Bundler in its own change, apart from the gem update you ship. A new
resolver can rewrite platforms in the lockfile, and a separate review shows
which change brought in a new native build, so it can be reverted without
dropping unrelated security fixes.

Bundler 4 writes checksums only to new lockfiles; an upgraded lock keeps
none until asked. Check the diff, and keep the deployment platforms in
Gemfile.lock when development runs on Apple silicon and Linux ships another
build of the same gem. A checksum confirms exact bytes, not safety: refresh
the bundler-audit database before release.

For JUnit, keep the project's runner: rspec_junit_formatter for RSpec,
minitest-ci for Minitest. Minitest 6 made plugin loading opt-in, so after
the upgrade require the reporter in the test helper and prove it with a
failing assertion in fresh XML. Give each parallel worker its own report
path, and compare the example count with the previous run.
