---
type: Reference
title: "Choosing the Rails test that protects a release"
topic: rails-testing
version: 1
tags: [rails, rails81, ruby, integration, testing, ci]
---
# Choosing the Rails test that protects a release

Start a server-rendered change with a request through the router, controller
and real template. Send a name containing markup and check the escaped
response body. A model assertion misses a view that marks the value safe.
For rich text, assert which elements survive sanitization and which are
removed. A blanket escaping assertion would reject legitimate formatting.

Keep a browser test for behavior that requires a browser, such as a Turbo
Frame replacement after submitting the form. Cover the remaining inputs
with integration tests. They exercise the same rendering path at lower
cost, but cannot prove that the browser applied the update.

Use the request suite for fast feedback. Include system tests in the
release run and inspect a known system test in the reports. Rails 8.1's
generated CI configuration leaves that step optional. With Minitest 6,
verify reporter activation after upgrades by making a disposable assertion
fail and finding that failure in fresh XML. A successful process alone
cannot tell you that minitest-ci recorded any tests.

Keep Brakeman's application scan alongside the request suite. It can trace
other unescaped paths that the example never visits. Review a warning at
the rendering boundary before deciding whether a sanitizer makes it safe.

Checked 2027-01-01 against the [Rails 8.1 release (2025)](https://rubyonrails.org/2025/10/22/rails-8-1),
[Rails 8.1 testing guide](https://guides.rubyonrails.org/v8.1/testing.html),
[output safety guidance](https://guides.rubyonrails.org/v8.1/active_support_core_extensions.html),
[generated CI steps](https://github.com/rails/rails/blob/8-1-stable/railties/lib/rails/generators/rails/app/templates/config/ci.rb.tt),
[Minitest 6 changes (2025-2026)](https://github.com/minitest/minitest/blob/master/History.rdoc)
and [minitest-ci](https://github.com/circleci/minitest-ci).
