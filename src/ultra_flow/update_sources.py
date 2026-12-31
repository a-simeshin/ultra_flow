"""Discover stable releases and materialize an exact, offline-installable uf wheel."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import urlopen

TIMEOUT = 1.5
NUMBER = r"[0-9]+(?:\.[0-9]+){0,2}"
WHEEL = re.compile(rf"ultra_flow-({NUMBER})-py3-none-any\.whl", re.IGNORECASE)


def version(value: str) -> tuple[int, ...]:
    if not re.fullmatch(NUMBER, str(value)):
        raise ValueError(f"invalid release version: {value}")
    parts = tuple(map(int, str(value).split(".")))
    return parts + (0,) * (3 - len(parts))


def matches(value: str, spec: str) -> bool:
    current = version(value)
    valid = True
    for part in str(spec).split(","):
        m = re.fullmatch(rf"(>=|<=|==|~=|>|<)\s*({NUMBER})", part.strip())
        if not m or (m[1] == "~=" and "." not in m[2]):
            raise ValueError(f"invalid version range: {spec}")
        bound = version(m[2])
        prefix = m[2].count(".")
        valid &= {">=": current >= bound, "<=": current <= bound, "==": current == bound,
                  ">": current > bound, "<": current < bound,
                  "~=": current >= bound and current[:prefix] == bound[:prefix]}[m[1]]
    return valid


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        row = dict(attrs)
        if tag == "a" and row.get("href") and "data-yanked" not in row:
            self.links.append(row["href"])


def offline() -> bool:
    return bool(os.getenv("UF_OFFLINE") or os.getenv("UV_OFFLINE"))


def tags(source: str) -> dict[str, str]:
    url = source[4:].split("@", 1)[0]
    output = subprocess.run(["git", "ls-remote", "--tags", "--refs", url], check=True,
                            capture_output=True, text=True, timeout=TIMEOUT).stdout
    return {tag.removeprefix("v"): f"git+{url}@{tag}" for tag in re.findall(rf"refs/tags/(v?{NUMBER})$", output, re.MULTILINE)}


def pypi(name: str) -> dict:
    with urlopen(f"https://pypi.org/pypi/{name}/json", timeout=TIMEOUT) as response:
        return json.load(response)["releases"]


def file_link(item: dict) -> str:
    digest = (item.get("digests") or item.get("hashes") or {}).get("sha256")
    return item["url"] + (f"#sha256={digest}" if digest else "")


def releases(source: str) -> dict[str, str]:
    if source.startswith("git+https://"):
        return tags(source)
    if source == "pypi":
        links = [file_link(file) for files in pypi("ultra-flow").values() for file in files if not file.get("yanked")]
    elif source.startswith(("https://", "http://")):
        base = source.rstrip("/") + "/"
        if not base.endswith("/ultra-flow/"):
            base += "ultra-flow/"
        with urlopen(base, timeout=TIMEOUT) as response:
            data = response.read().decode()
        if data.lstrip().startswith("{"):
            links = [file_link(item) for item in json.loads(data)["files"] if not item.get("yanked")]
        else:
            parser = Links()
            parser.feed(data)
            links = parser.links
        links = [urljoin(base, link) for link in links if urljoin(base, link).startswith(("https://", "http://"))]
    else:
        path = Path(source)
        manifest = path / "pyproject.toml"
        if manifest.is_file():
            release = tomllib.loads(manifest.read_text(encoding="utf-8"))["project"]["version"]
            version(release)
            return {release: source}
        links = [str(p) for p in path.glob("*.whl")] if path.is_dir() else [source]
    return {m[1]: link for link in links if (m := WHEEL.fullmatch(Path(unquote(urlsplit(link).path)).name))}


def stage(location: str, dest: Path) -> Path:
    if location.startswith(("http://", "https://")):
        wheel = dest / Path(unquote(urlsplit(location).path)).name
        with urlopen(location, timeout=TIMEOUT) as response, wheel.open("wb") as out:
            shutil.copyfileobj(response, out)
        fragment = urlsplit(location).fragment
        if fragment.startswith("sha256=") and fragment[7:] != hashlib.sha256(wheel.read_bytes()).hexdigest():
            raise ValueError(f"{wheel.name}: sha256 mismatch")
    elif location.startswith("git+") or Path(location).is_dir():
        if shutil.which("uv"):
            src = location
            if location.startswith("git+"):
                url, tag = location[4:].rsplit("@", 1)
                src = str(dest / "source")
                subprocess.run(["git", "clone", "--depth", "1", "--branch", tag, url, src], check=True)
            flags = ["--offline"] if offline() else []
            subprocess.run(["uv", "build", *flags, "--wheel", "--out-dir", dest, src], check=True)
        else:
            flags = ["--no-index"] if offline() else []
            subprocess.run([sys.executable, "-m", "pip", "wheel", *flags, "--no-deps", "-w", dest, location], check=True)
        (wheel,) = dest.glob("*.whl")
    else:
        wheel = Path(shutil.copy(location, dest))
    return wheel


def validate(wheel: Path, target: str) -> str:
    match = WHEEL.fullmatch(wheel.name)
    if not match or version(match[1]) != version(target):
        raise ValueError(f"expected ultra-flow {target}, got {wheel.name}")
    with zipfile.ZipFile(wheel) as archive:
        (metadata,) = [p for p in archive.namelist() if p.endswith(".dist-info/METADATA")]
        msg = BytesParser().parsebytes(archive.read(metadata))
        if str(msg["Name"]).lower().replace("_", "-") != "ultra-flow" or version(msg["Version"]) != version(target):
            raise ValueError(f"wheel metadata does not match ultra-flow {target}")
        for path in archive.namelist():
            if Path(path).name.lower() == "changelog.md":
                return archive.read(path).decode()
        return "No release notes supplied."


def release_notes(location: str, target: str) -> str:
    """Read notes in the worker without running a source build before consent."""
    with tempfile.TemporaryDirectory() as tmp:
        if location.startswith("git+"):
            url, tag = location[4:].rsplit("@", 1)
            subprocess.run(["git", "clone", "--depth", "1", "--no-checkout", "--branch", tag, url, tmp],
                           check=True, timeout=15)
            return subprocess.check_output(["git", "-C", tmp, "show", "HEAD:CHANGELOG.md"], text=True, timeout=TIMEOUT)
        if not location.startswith(("http://", "https://")) and Path(location).is_dir():
            return (Path(location) / "CHANGELOG.md").read_text(encoding="utf-8")
        return validate(stage(location, Path(tmp)), target)
