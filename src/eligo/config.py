"""Settings for every Eligo script: one params.yaml, one use_fixture switch.

data.use_fixture: false  -> the real snapshot (paths.* in params.yaml)
data.use_fixture: true   -> the committed fixture under data.fixture_dir:
    <fixture_dir>/raw        fixture snapshot (committed)
    <fixture_dir>/reports    fixture manifest (committed) and fixture reports (ignored)
    <fixture_dir>/out/flat   fixture Parquet tables (ignored)
    <fixture_dir>/out/docs   fixture cleaning log (ignored)
Any script run with --fixture uses the fixture for that run only.
"""

import argparse
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def parse_args(extra=None):
    """Standard arguments for every stage script; `extra` adds script-specific ones."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", action="store_true",
                    help="run on the committed fixture instead of the real snapshot")
    if extra:
        extra(ap)
    return ap.parse_args()


def load_params(fixture=False):
    params = yaml.safe_load((REPO_ROOT / "params.yaml").read_text())
    use_fixture = bool(fixture or params["data"]["use_fixture"])
    if use_fixture:
        fx = params["data"]["fixture_dir"]
        params["paths"] = {**params["paths"],
                           "raw": f"{fx}/raw", "reports": f"{fx}/reports",
                           "flat": f"{fx}/out/flat", "docs": f"{fx}/out/docs"}
    params["data"]["use_fixture"] = use_fixture
    return params
