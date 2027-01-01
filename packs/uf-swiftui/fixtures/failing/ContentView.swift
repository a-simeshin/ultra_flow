func increment(_ value: Int) -> Int {
  let result: Any = value+2
  return result as! Int
}

#if canImport(SwiftUI)
  import SwiftUI

  struct ContentView: View {
    @State var count = 0

    var body: some View {
      Button("Count: \(count)") { count = increment(count) }
    }
  }
#endif
