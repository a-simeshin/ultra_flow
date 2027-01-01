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

## Pinning uf and verifying releases

`uf lock` writes `[[package]]` entries to `.ultra_flow/uf.lock` for uf and
every installed dependency: name, version, index, wheel file name, the wheel's
`sha256` from the index's simple API, and `content`, a digest of the installed
files listed in the wheel's `RECORD`. Teammates install exactly those wheels:

```bash
uf lock --requirements > uf-requirements.txt
uv pip install --require-hashes -r uf-requirements.txt
```

`uv tool install` does not enforce hashes, so the locked route uses
`uv pip install` into the tool's environment. `uf doctor` compares every
installed package with its `content` digest and every pack with its tree hash
offline: the archive hash of an installed wheel cannot be recovered from
site-packages, so the install step enforces `sha256` and doctor enforces
`content`.

`uf doctor --verify` is the only network check. It reads the yanked flag of
each locked wheel from the index, and for uf installed from PyPI it reads the
provenance from the Integrity API
(`https://pypi.org/integrity/<project>/<version>/<filename>/provenance`),
requires the GitHub publisher `a-simeshin/ultra_flow` with workflow
`release.yml`, and runs
`uvx pypi-attestations verify pypi --repository https://github.com/a-simeshin/ultra_flow <wheel url>`
for the signature. `pypi-attestations` runs through `uvx` so it never becomes
a runtime dependency of the hooks. On a corporate mirror there are no
attestations; the lock hashes are the anchor.

## uf's own supply chain

Every release carries `ultra-flow-<version>.cdx.json`, a CycloneDX 1.6 SBOM of the wheel installed alone into a fresh
environment, attached to the GitHub release. `dev/sbom.sh <out>` produces it from `dist/`; pull request CI runs the same
command so a broken SBOM step shows up before a tag. Dependabot watches `pyproject.toml`, `uv.lock` and the workflow
actions weekly, and Dependabot alerts are enabled for the repository.
