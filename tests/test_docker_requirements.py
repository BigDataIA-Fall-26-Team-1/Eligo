"""Part 9: the per-container package lists in docker/requirements-*.in.

Each list names only the top-level packages one container imports, with no versions. The Dockerfiles install a
list with requirements.txt as a constraints file, so every version still comes from requirements.txt. These tests
stop a list from naming a package that requirements.txt does not pin (it would install an unpinned version) or from
carrying a version of its own (it could drift from requirements.txt).
"""

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCKER_DIR = REPO_ROOT / "docker"
EXPECTED_LISTS = ("requirements-api.in", "requirements-app.in", "requirements-mcp.in")


def _normalise(name):
    """PEP 503 name: lower case, runs of '-', '_' and '.' become one '-' (PyYAML == pyyaml)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _pins():
    pins = {}
    for line in (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "==" in line:
            name, version = line.split("==", 1)
            pins[_normalise(name.split("[", 1)[0])] = version.strip()
    return pins


def _entries(path):
    """The non-blank, non-comment lines of one list, as written."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


def _lists():
    return sorted(DOCKER_DIR.glob("requirements-*.in"))


def test_expected_lists_exist():
    names = {p.name for p in _lists()}
    for name in EXPECTED_LISTS:
        assert name in names, f"docker/{name} is missing"


@pytest.mark.parametrize("path", _lists(), ids=lambda p: p.name)
def test_list_names_only_pinned_packages(path):
    pins = _pins()
    entries = _entries(path)
    assert entries, f"{path.name} lists no package"
    for entry in entries:
        assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", entry), (
            f"{path.name}: {entry!r} must be a bare package name (no version, extra or marker); "
            "versions come from requirements.txt")
        assert _normalise(entry) in pins, f"{path.name}: {entry!r} is not pinned with == in requirements.txt"


@pytest.mark.parametrize("path", _lists(), ids=lambda p: p.name)
def test_list_has_no_duplicates(path):
    names = [_normalise(e) for e in _entries(path)]
    assert len(names) == len(set(names)), f"{path.name} names a package twice"


def test_api_list_includes_the_mcp_list():
    """The agent starts the MCP server inside the API process, so the API needs every MCP package."""
    api = {_normalise(e) for e in _entries(DOCKER_DIR / "requirements-api.in")}
    mcp = {_normalise(e) for e in _entries(DOCKER_DIR / "requirements-mcp.in")}
    assert mcp <= api, f"missing from requirements-api.in: {sorted(mcp - api)}"


def test_no_build_only_package_in_any_list():
    """The ontology build (chromadb, rdflib) and DVC run on a laptop, never inside a container."""
    banned = {"chromadb", "rdflib", "dvc", "dvc-s3"}
    for path in _lists():
        found = banned & {_normalise(e) for e in _entries(path)}
        assert not found, f"{path.name} must not include {sorted(found)}"
