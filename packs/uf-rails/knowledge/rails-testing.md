---
type: Reference
title: "Choosing the Rails test that protects a release"
topic: rails-testing
version: 3
tags: [rails, rails81, ruby, integration, testing, ci]
---
# Choosing the Rails test that protects a release

For a server-rendered change, start with a request test through the real
template: send a name containing markup and check the escaped body. A model
assertion misses a view that marks the value safe. For rich text, assert
which elements survive sanitization instead of a blanket escaping check.

The `config/ci.rb` that Rails 8.1 generates leaves system tests commented
out; add them to the release run when the change has a browser-only path
such as a Turbo Frame update.

Under Minitest 6, minitest-ci only reports when required, since plugin
loading is opt-in; make a throwaway assertion fail and find it in fresh XML
after each upgrade. Keep Brakeman next to the request suite: it traces
unescaped paths the examples never visit.
