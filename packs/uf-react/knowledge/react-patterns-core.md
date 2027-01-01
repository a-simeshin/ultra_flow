---
type: Reference
title: "React components and hooks"
topic: react-patterns-core
version: 2
tags: [react, react19, code, frontend]
---
# React components and hooks

Give a draft and a saved record different lifetimes. For example, keep the
selected customer ID in the route and the editable fields in a form keyed
by that ID. A background refresh should never silently overwrite a dirty
draft. When the saved revision changes, offer to reload or reconcile the
draft. This costs a conflict state, but avoids losing edits on tab focus.

Start with local state. Bring in React Hook Form (react-hook-form) and Zod
when several fields share validation or the server returns field errors.
Keep the schema near the form and validate again at the trust boundary.
Use a shared Zustand store only for client state that must survive the
form, such as a multi-route comparison tray. Storing whole customer objects
there introduces a second copy to invalidate.

Keep Tailwind styling and shadcn/ui control variants in the shared control.
Let the form own labels, errors and submission. Exercise the composed form
by editing a field, simulating a refresh and submitting invalid data. Check
the retained value, accessible error and focus. A hook call count cannot
show whether the user can correct the error.

Checked 2027-01-01 against [React 19.2 (2025)](https://react.dev/blog/2025/10/01/react-19-2),
[React state design](https://react.dev/learn/choosing-the-state-structure),
[shadcn/ui forms](https://ui.shadcn.com/docs/forms/react-hook-form)
and [Zustand practices](https://github.com/pmndrs/zustand).
