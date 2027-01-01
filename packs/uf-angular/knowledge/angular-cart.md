---
type: Reference
title: "Protect an Angular feature at its template boundary"
topic: angular-cart
version: 1
tags: [angular, angular22, typescript, frontend, testing]
---
# Protect an Angular feature at its template boundary

Keep the cart route, its price calculation, component, template and specs
together. Give the route ownership of the draft order. A root service is
worth the extra lifetime only if another route must retain the draft.
Otherwise a second checkout can inherit the first customer's choices.

Exercise rounding and discounts as plain TypeScript cases. Add one TestBed
scenario that changes the quantity through the rendered input, waits for
Angular to settle and checks both the total and the submit button. Assigning
a field on the component and forcing a refresh can hide a missing event
binding or a notification that never reaches a zoneless view. Keep the real
child that owns the input. Replace the HTTP boundary so a rejected order
can be reproduced without a live payment service.

Run strict template compilation and angular-eslint on external and inline
templates. A misspelled field can survive a TypeScript-only check. After a
runner migration, break the total assertion once and find that case in fresh
JUnit XML from the CLI test target. Running Vitest directly is cheaper for
pure calculations but skips the Angular builder's template processing.

Before shipping, compare the production build's initial bundle against its
budget. If a checkout-only dependency moved into the initial chunk, restore
the lazy route boundary and check the first checkout navigation in a browser.
Deferral saves initial transfer at the cost of a possible wait at checkout.

Checked 2027-01-01 against the [Angular v21 testing and zoneless changes (2025)](https://blog.angular.dev/announcing-angular-v21-57946c34f14b),
[feature organization](https://angular.dev/style-guide),
[component scenarios](https://angular.dev/guide/testing/components-scenarios),
[CLI test configuration](https://angular.dev/guide/testing),
[angular-eslint](https://github.com/angular-eslint/angular-eslint/blob/main/docs/CONFIGURING_ESLINT.md)
and [production budgets](https://angular.dev/tools/cli/build).
