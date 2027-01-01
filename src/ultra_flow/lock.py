"""Pin uf and its dependencies in uf.lock, install them by hash, and check the installed copy against the lock.

The lock holds each wheel's sha256, enforced by `--require-hashes` at install time, and `content`: a digest
of the installed files listed in the wheel's RECORD, because a wheel's own hash cannot be recovered from
site-packages. Within lock checks, only `uf doctor --verify` touches the network: the index, PyPI's Integrity API and
`uvx pypi-attestations`.
"""

import argparse
import csv
import hashlib
import html
import importlib.metadata as md
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

from ultra_flow import packs, project

DIST = "ultra-flow"
PYPI = "https://pypi.org/simple/"
PUBLISHER = "a-simeshin/ultra_flow"
WORKFLOW = "release.yml"
INSTALLER_FILES = {"INSTALLER", "REQUESTED", "RECORD", "direct_url.json", "uv_cache.json"}
REINSTALL = "uf lock --requirements > uf-requirements.txt && uv pip install --require-hashes -r uf-requirements.txt"


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def index_variable() -> str:
    return next((key for key in ("UV_DEFAULT_INDEX", "UV_INDEX_URL", "PIP_INDEX_URL") if os.getenv(key)), "")


def index(default: str = PYPI) -> str:
    url = os.environ.get(index_variable(), default)
    return url.rstrip("/") + "/" if url else ""


def _get(url: str, accept: str) -> str:
    request = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "ultra-flow"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def files(name: str) -> list[dict]:
    """Release files of `name` from the index's simple API: PEP 691 JSON, or PEP 503 HTML on older mirrors."""
    url = index() + norm(name) + "/"
    text = _get(url, "application/vnd.pypi.simple.v1+json, text/html;q=0.1")
    try:
        return [{"filename": f["filename"], "url": urljoin(url, f["url"]), "sha256": f.get("hashes", {}).get("sha256"),
                 "yanked": bool(f.get("yanked"))} for f in json.loads(text)["files"]]
    except ValueError:
        found = []
        for attrs, label in re.findall(r"<a\s([^>]*)>([^<]+)</a>", text):
            href = html.unescape(re.search(r'href="([^"]*)"', attrs).group(1))
            link, _, fragment = href.partition("#sha256=")
            found.append({"filename": label.strip(), "url": urljoin(url, link), "sha256": fragment or None,
                          "yanked": "data-yanked" in attrs})
        return found


def _tags(tag: str) -> set[str]:
    py, abi, plat = tag.split("-")
    return {f"{a}-{b}-{c}" for a in py.split(".") for b in abi.split(".") for c in plat.split(".")}


def wheel(d: md.Distribution, available: list[dict]) -> dict:
    """The index file that was installed as `d`: same name, version and a wheel tag the install recorded."""
    name, version = norm(d.metadata["Name"]), d.version
    installed = set().union(*(_tags(line[5:].strip()) for line in (d.read_text("WHEEL") or "").splitlines()
                              if line.startswith("Tag:")))
    for f in available:
        parts = f["filename"].removesuffix(".whl").split("-")
        if (f["filename"].endswith(".whl") and len(parts) >= 5 and norm(parts[0]) == name and parts[1] == version
                and installed & _tags("-".join(parts[-3:]))):
            return f
    raise ValueError(f"{name} {version}: no matching wheel on {index()}")


def content(d: md.Distribution) -> str:
    """Digest of the wheel files as installed; installer files, scripts outside site-packages and .pyc are left out."""
    rows = []
    for path, digest, *_ in csv.reader((d.read_text("RECORD") or "").splitlines()):
        if digest and not path.startswith("..") and not path.endswith(".pyc") and Path(path).name not in INSTALLER_FILES:
            rows.append(f"{path},{digest}")
    return hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest()


def closure(name: str = DIST) -> list[md.Distribution]:
    seen: dict[str, md.Distribution] = {}
    todo = [name]
    while todo:
        key = norm(todo.pop())
        if key in seen:
            continue
        try:
            seen[key] = d = md.distribution(key)
        except md.PackageNotFoundError:  # ponytail: an unmet marker leaves the dependency uninstalled, so it is skipped
            continue
        todo += [re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", r).group() for r in d.requires or [] if "extra ==" not in r]
    return list(seen.values())


def entries(name: str = DIST) -> list[dict]:
    rows = []
    for d in closure(name):
        f = wheel(d, files(d.metadata["Name"]))
        if not f["sha256"]:
            raise ValueError(f"{f['filename']}: the index publishes no sha256")
        rows.append({"name": norm(d.metadata["Name"]), "version": d.version, "source": index(), "wheel": f["filename"],
                     "sha256": f["sha256"], "content": content(d), "third_party": norm(d.metadata["Name"]) != DIST})
    return rows


def requirements(packages: list[dict]) -> str:
    return "".join(f"{p['name']}=={p['version']} --hash=sha256:{p['sha256']}\n" for p in packages)


def row(p: project.Project) -> dict:
    """The doctor row: every locked package and pack is installed exactly as locked."""
    problems = []
    try:
        locked, locked_packs = packs.read_packages(p.state), packs.read_lock(p.state)
    except ValueError as exc:
        return {"id": "lock", "status": "fail", "detail": str(exc), "fix": "uf lock"}
    for pkg in locked:
        try:
            d = md.distribution(pkg["name"])
        except md.PackageNotFoundError:
            problems.append(f"{pkg['name']}: not installed")
            continue
        if d.version != pkg["version"]:
            problems.append(f"{pkg['name']}: locked {pkg['version']}, installed {d.version}")
        elif content(d) != pkg["content"]:
            problems.append(f"{pkg['name']} {d.version}: installed files differ from the locked wheel sha256 {pkg['sha256']}")
    for pack in locked_packs.values():
        try:
            pack.verify()
        except ValueError as exc:
            problems.append(str(exc))
    if problems:
        return {"id": "lock", "status": "fail", "detail": "; ".join(problems), "fix": REINSTALL}
    return {"id": "lock", "status": "ok", "detail": f"{len(locked)} packages and {len(locked_packs)} packs match uf.lock", "fix": ""}


def verify(p: project.Project) -> list[dict]:
    """uf doctor --verify: PEP 740 provenance of the locked uf wheel and the yanked flag of every locked package."""
    rows = []
    for pkg in packs.read_packages(p.state):
        name, version = pkg["name"], pkg["version"]
        try:
            available = files(name)
            f = next((f for f in available if f["filename"] == pkg["wheel"]), None)
            if f is None:
                rows.append({"id": f"verify {name}", "status": "fail", "detail": f"{pkg['wheel']} is not on {index()}", "fix": "uf lock"})
                continue
            if f["yanked"]:
                rows.append({"id": f"verify {name}", "status": "warn", "detail": f"{name} {version} is yanked", "fix": "uf update"})
            if name != DIST:
                continue
            if not pkg["source"].startswith("https://pypi.org/"):
                rows.append({"id": f"verify {name}", "status": "ok", "detail": f"source {pkg['source']}: the lock hashes are the anchor", "fix": ""})
                continue
            provenance = json.loads(_get(f"https://pypi.org/integrity/{name}/{version}/{pkg['wheel']}/provenance",
                                         "application/vnd.pypi.integrity.v1+json"))
            publishers = [b.get("publisher") or {} for b in provenance.get("attestation_bundles", [])]
            if not any(pub.get("kind") == "GitHub" and str(pub.get("repository", "")).lower() == PUBLISHER
                       and pub.get("workflow") == WORKFLOW for pub in publishers):
                seen = ", ".join(f"{pub.get('repository')} {pub.get('workflow')}" for pub in publishers) or "none"
                rows.append({"id": f"verify {name}", "status": "fail",
                             "detail": f"{pkg['wheel']} was published by {seen}, expected {PUBLISHER} {WORKFLOW}", "fix": ""})
                continue
            result = subprocess.run([shutil.which("uvx") or "uvx", "pypi-attestations", "verify", "pypi", "--repository", packs.REPOSITORY, f["url"]],
                                    capture_output=True, text=True, timeout=300, check=False)
            if result.returncode:
                last = (result.stderr or result.stdout).strip().splitlines() or ["pypi-attestations failed"]
                rows.append({"id": f"verify {name}", "status": "fail", "detail": last[-1], "fix": ""})
                continue
            rows.append({"id": f"verify {name}", "status": "ok", "detail": f"{pkg['wheel']} attested by {PUBLISHER} {WORKFLOW}", "fix": ""})
        except (OSError, ValueError, KeyError, urllib.error.URLError, subprocess.SubprocessError) as exc:
            rows.append({"id": f"verify {name}", "status": "fail", "detail": str(exc), "fix": "check network access to the index"})
    return rows


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--requirements", action="store_true", help="print the locked packages as a --require-hashes requirements file")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    if not p:
        print("uf: no .ultra_flow project found", file=sys.stderr)
        return 1
    try:
        if args.requirements:
            print(requirements(packs.read_packages(p.state)), end="")
            return 0
        packs.write_lock(p.state, packs.read_lock(p.state), entries())
    except (OSError, ValueError, urllib.error.URLError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print("Wrote .ultra_flow/uf.lock: commit it through a change.")
    return 0
