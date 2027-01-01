// swift-tools-version: 6.0
import PackageDescription

let package = Package(
  name: "Example",
  platforms: [.macOS(.v14)],
  targets: [
    .target(name: "Example", path: ".", exclude: ["Tests"], sources: ["ContentView.swift"]),
    .testTarget(name: "ExampleTests", dependencies: ["Example"], path: "Tests"),
  ]
)
