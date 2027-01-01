---
type: Reference
title: "Reviewing a Ruby application bundle for release"
topic: ruby-release
version: 1
tags: [ruby, ruby34, build, ci, testing]
---
# Reviewing a Ruby application bundle for release

Keep a Bundler upgrade separate from the gem update you intend to ship.
A new resolver can change platforms and rewrite the lockfile. With two
reviews you can tell which change brought in a new native dependency and
revert it without rolling back unrelated security fixes.

For an application, commit Gemfile.lock with the deployment platforms and
review the checksum baseline in a trusted build. Bundler 4 adds checksums
to new locks. An older lock can still lack them after the upgrade. Check
the actual diff, especially when development uses Apple silicon and Linux
ships a different build of the same gem. Extra platform entries cost review
time but expose missing binaries before deploy.

Freeze the bundle in CI and install it on the target image. Run the tests
there and compare the JUnit example count with the previous run. Keep the
project's runner when adding reports. RSpec suites can use
rspec_junit_formatter and Minitest suites can use minitest-ci. Give each
parallel worker its own output path so a later worker cannot erase the
first one's failures.

Run RuboCop from the same bundle and review autocorrections separately.
Refresh the advisory database for bundler-audit before release. A checksum
can confirm the exact bytes of a gem with a known vulnerability.

Checked 2027-01-01 against the [Bundler 4 upgrade review (2025)](https://blog.rubygems.org/2025/12/03/upgrade-to-rubygems-bundler-4.html),
[Bundler lockfile guidance](https://guides.rubygems.org/command-reference/bundle-lock/),
[RSpec JUnit formatter 0.8.0](https://github.com/sj26/rspec_junit_formatter),
[Minitest 6 changes (2025-2026)](https://github.com/minitest/minitest/blob/master/History.rdoc)
and [bundler-audit](https://github.com/rubysec/bundler-audit).
