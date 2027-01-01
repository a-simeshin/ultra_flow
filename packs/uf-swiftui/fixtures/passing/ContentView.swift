func increment(_ value: Int) -> Int {
  value + 1
}

#if canImport(SwiftUI)
  import SwiftUI

  struct ContentView: View {
    @State private var count = 0

    var body: some View {
      Button("Count: \(count)") { count = increment(count) }
    }
  }
#endif
