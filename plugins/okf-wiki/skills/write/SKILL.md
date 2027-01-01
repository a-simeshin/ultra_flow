---
name: write
description: Record an approved OKF project update or lesson, maintain its tags and report publication.
---

## Locate the wiki

For a project lesson in `.ultra_flow/knowledge/`, use that directory as
BASE and skip user wiki lookup. Create the tagged page directly under BASE,
follow the dictionary and validation steps below with `--no-push`, and leave
publication to the project workflow. For an approved user wiki edit, proceed
as follows.

Read the user TOML file in the user's home directory under
`.config/ultra_flow/config.toml` or at `%APPDATA%\ultra_flow\config.toml` on
Windows. If set, `XDG_CONFIG_HOME` replaces the configuration directory
above `ultra_flow`. Use the first nonblank path in this order.

1. `knowledge.user_base` (the `user_base` entry under `[knowledge]`).
2. The existing top-level `okf_path` setting.
3. The `OKF_BASE` environment variable.

If none is set, ask once for the absolute wiki directory and reuse the answer
as BASE. With uf installed, run `uf config set okf_path "<BASE>" --user`
inside a uf project. Follow any approval prompt and verify the user file
before reporting that the path was saved. If uf is absent or saving fails,
use the answer for this session and explain how to set `OKF_BASE`.
Verify that BASE is the intended wiki directory before proceeding.

## Record and publish the change

1. Confirm the user authorized the wiki edit and publication. Check for
   unrelated Markdown changes first. The publisher commits all changed
   Markdown files and pushes HEAD, so leave unrelated work out of the push.
2. Read the relevant project page and `knowledge/<project>-notes.md`. Update
   the existing entry or create a separate page for a lesson that needs its
   own tags. Preserve the page's front matter and include a nonempty `type`.
3. Pick canonical tags from `tags.md` for the page's `tags` list. Resolve
   aliases to their canonical names. If no tag fits, add a line such as
   `- retries: Policies for retrying transient failures` to the canonical
   dictionary section in the same edit as the page. Give each new tag a
   clear meaning and avoid synonyms.
4. Run `python3 "<plugin-root>/tools/okf_reindex.py" "<BASE>"` using the
   installed okf-wiki plugin root (two levels above this skill directory
   in the standalone plugin) or `plugins/okf-wiki` in the Ultra Flow checkout.
   Pass the resolved directory explicitly. For a local check only, append
   `--no-push`, which skips both commit and push.
5. Require `problems: 0` and exit code 0 before calling the write complete.
   Fix reported page errors and rerun. Report changed pages, new tags, the
   problem count and the publication result. Distinguish a successful push
   from a local check or a wiki without a Git remote. Exit code 2 means the
   push failed even if validation passed. Report the failure and retry after
   the cause is resolved.
