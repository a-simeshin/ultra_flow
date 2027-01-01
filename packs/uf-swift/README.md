---
type: Reference
title: "Swift test reports and local verification"
---
# Xcode test results

For an Xcode scheme, preserve the exit status of the test action and run
the converter even when tests fail. From the pack directory, use

```sh
xcrun xcresulttool get test-results tests --path Run.xcresult | python3 xcresult.py > junit.xml
```

The [recorded runner crash](https://github.com/lawkitt/mdoc/blob/9d144d9cffc429eb4c028b20270fb29749f70bc8/scripts/ios/fixtures/ios-runner-failed.json)
in `fixtures/xcresult.json` comes from the mdoc iOS test workflow. A system failure
must remain an error in JUnit even when the runner never starts a test.

## Running doctor with standalone macOS Command Line Tools

On a Mac with Xcode selected, use the normal SwiftPM environment. With
standalone Command Line Tools 6.3, SwiftPM can miss the framework search
path for Swift Testing and the runtime path for its interop library.
If that happens, run these commands from the repository root in a fresh
shell. Use a shared module cache so each temporary fixture can reuse the
compiled SDK within the doctor's 60-second limit.

```sh
developer=$(xcode-select -p)
frameworks="$developer/Library/Developer/Frameworks"
export ADDITIONAL_SWIFT_DRIVER_FLAGS="-F$frameworks -Xlinker -rpath -Xlinker $frameworks -Xlinker -rpath -Xlinker $developer/Library/Developer/usr/lib"
export DYLD_FRAMEWORK_PATH="$developer/usr/lib"
export SWIFTPM_TESTS_MODULECACHE=$(mktemp -d)
swift build --package-path packs/uf-swiftui/fixtures/passing --scratch-path "$SWIFTPM_TESTS_MODULECACHE/build" --build-tests
uv run uf doctor --stack packs/uf-swift
uv run uf doctor --stack packs/uf-swiftui
```
