# Source scanning

## Dependencies

B11 uses syntax trees to distinguish comments from strings, URLs and template
literals. The scanner loads only the grammar selected by the file extension.
The hook fast path uses the standard library.

| Package and documentation | Minimum version | Purpose |
| --- | --- | --- |
| [tree-sitter](https://github.com/tree-sitter/py-tree-sitter#readme) | 0.27.0 | Parse UTF-8 input and locate comment nodes in the syntax tree. |
| [tree-sitter-go](https://github.com/tree-sitter/tree-sitter-go#readme) | 0.25.0 | Identify Go comments while preserving raw strings. |
| [tree-sitter-java](https://github.com/tree-sitter/tree-sitter-java#readme) | 0.23.5 | Identify Java line and block comments, including Javadoc. |
| [tree-sitter-cpp](https://github.com/tree-sitter/tree-sitter-cpp#readme) | 0.23.4 | Scan C and C++ source and header files with the C++ grammar. |
| [tree-sitter-rust](https://github.com/tree-sitter/tree-sitter-rust#readme) | 0.24.2 | Identify Rust doc comments and nested block comments. |
| [tree-sitter-javascript](https://github.com/tree-sitter/tree-sitter-javascript#readme) | 0.25.0 | Scan JavaScript modules and JSX, including template expressions. |
| [tree-sitter-typescript](https://github.com/tree-sitter/tree-sitter-typescript#readme) | 0.23.2 | Select the TypeScript or TSX grammar by file extension. |
