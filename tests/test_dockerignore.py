"""Part 9: .dockerignore keeps licensed, secret and unneeded files out of every Docker image.

The file excludes everything first ('*') and lets back in only what an image needs. These tests stop a later edit
from letting in the licensed UMLS files (data/vocab), secrets (.env), the raw download, the extraction caches, the
ledgers or the wide-sample outputs, and check that every input the API and MCP server read is still let in.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

NEVER = ("data/vocab", ".env", "data/raw", "outputs/cache/", "outputs/cache_wide", "outputs/batches",
         "outputs/ledger", "data/rules_wide", "_wide", ".venv", ".git/")
NEEDED = ("src/", "app/", "prompts/", "params.yaml", "requirements.txt", "docker/", "mappings/",
          "outputs/cache_agent/", "data/flat/20261201T0531Z/", "data/rules/20261201T0531Z/",
          "data/patients/csv/", "reports/manifest.json", "reports/coverage.csv",
          # GET /evidence in src/eligo/api.py (Part 8)
          "reports/reconcile.json", "reports/audit_flatten.json", "reports/extract_stats.json",
          "reports/extract_stats_wide.json", "reports/agreement.csv")
# Small wide-sample report files that an image may hold, by exact name (the large wide outputs stay out).
ALLOWED_WIDE = {"reports/extract_stats_wide.json"}


def _rules():
    out = []
    for line in (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def test_everything_is_excluded_first():
    assert _rules()[0] == "*", "the first rule must be '*' so that only listed paths reach the build"


def test_nothing_forbidden_is_let_back_in():
    let_in = [r[1:] for r in _rules() if r.startswith("!")]
    for rule in let_in:
        if rule in ALLOWED_WIDE:
            continue
        for bad in NEVER:
            assert bad not in rule, f".dockerignore lets in '{rule}', which matches the forbidden '{bad}'"
    assert "data/" not in let_in and "outputs/" not in let_in and "reports/" not in let_in, (
        "let in single data, outputs and report paths, never the whole folder")


def test_every_runtime_input_is_let_in():
    let_in = {r[1:] for r in _rules() if r.startswith("!")}
    for path in NEEDED:
        assert path in let_in, f".dockerignore must let in '{path}'"


def test_python_caches_are_kept_out():
    rules = _rules()
    assert "**/__pycache__" in rules and "**/*.pyc" in rules
