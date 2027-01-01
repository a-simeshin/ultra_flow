---
type: Reference
title: "Android project conventions"
topic: android-kit
version: 2
tags: [kotlin, android, agp9, code]
---
# Android project conventions

Pass only keys between destinations. A navigation argument is an ID, and the
destination's ViewModel reloads the object from its repository. Saved state
for the whole task is limited in size, and an object copied into arguments
goes stale when the source data changes. Reloading costs one repository read
per screen, which is the accepted price.

Design for process death, not only for rotation. A ViewModel survives a
configuration change but not the system killing the process. Keep the small
inputs that define the screen (the selected ID, a query, an in-progress form
field) in `SavedStateHandle`, and keep state that only the UI logic needs in
`rememberSaveable`. Large or complex data belongs in local persistence.
`SavedStateHandle` is written when the activity stops, so a value changed
while the app is in the background can still be lost.

Expose one `uiState` as a `StateFlow` built with `stateIn` and
`SharingStarted.WhileSubscribed(5_000)`, and collect it in Compose with
`collectAsStateWithLifecycle`. The five-second window keeps upstream flows
alive across a rotation but stops them when the app goes to the background.
Handle one-off results (a saved item, an error) in the ViewModel as a state
change that the UI renders and acknowledges, not as events sent to the UI,
which can be dropped while nothing is collecting.

Keep ViewModels free of `Context`, `Activity` and `Resources`: a ViewModel
that holds them leaks across recreation and needs device tests. Use ViewModels
at screen level and plain state holder classes in reusable composables.
