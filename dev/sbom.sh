#!/bin/sh
# Write a CycloneDX SBOM of the built wheel installed alone into a fresh environment: usage dev/sbom.sh <out.cdx.json>
set -eu
out=$1
env=$(mktemp -d)
uv venv -q "$env/venv"
uv pip install -q --python "$env/venv" dist/*.whl
uvx --from cyclonedx-bom==9.0.2 cyclonedx-py environment --pyproject pyproject.toml --mc-type library \
  --output-reproducible --validate -o "$out" "$env/venv"
rm -rf "$env"
