"""Tests for the "chia" scope (the section 6 fallback): sample_chia.py, extract.py --scope chia,
batch_record.py --scope and the sample choice in eval_chia.py.

Constructed inputs only (tests/fixtures/chia/, made-up NCT9xxxxxxx trials). No API key, no AWS, no Chia download.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import batch_record as br  # noqa: E402
from eligo import eval_chia as ec  # noqa: E402
from eligo import sample_chia as sc  # noqa: E402
from eligo.config import load_params  # noqa: E402
from eligo.extract import sample_nct_ids, scope_settings  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "chia"


def copy_fixture(tmp_path):
    shutil.copytree(FIX, tmp_path / "chia", ignore=shutil.ignore_patterns("out"))
    return tmp_path / "chia"


# ---------- sample_chia

def test_sample_chia_is_deterministic(tmp_path):
    root = copy_fixture(tmp_path)
    paths = sc.fixture_paths(root)
    sc.write(paths, sc.build(paths))
    first = paths["out"].read_bytes()
    sc.write(paths, sc.build(paths))
    assert paths["out"].read_bytes() == first
    out = json.loads(first)
    assert out["nct_ids"] == sorted(out["nct_ids"]) == ["NCT90000011", "NCT90000012", "NCT90000013"]
    assert (out["chia_trials"], out["selected"], out["not_in_snapshot"]) == (4, 3, ["NCT90000014"])
    assert (out["chia_lines_in_selected"], out["chia_lines_aligned_exact"], out["trials_with_aligned_lines"]) == \
        (13, 12, 3)
    assert out["criteria_lines"] == 14
    assert sample_nct_ids(paths["out"].parent, "sample_chia.json") == out["nct_ids"]


def test_sample_chia_without_the_download_exits_2(tmp_path):
    root = copy_fixture(tmp_path)
    shutil.rmtree(root / "brat")
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'src'); from eligo import sample_chia "
                        f"as sc; sc.build(sc.fixture_paths({str(root)!r}))"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode != 0 and "Chia not found" in r.stderr


def test_missing_sample_chia_names_the_script(tmp_path):
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'src'); from eligo.extract import "
                        f"sample_nct_ids; sample_nct_ids({str(tmp_path)!r}, 'sample_chia.json')"], cwd=ROOT,
                       capture_output=True, text=True)
    assert "run python src/eligo/sample_chia.py first" in r.stderr


# ---------- extract.py --scope chia

def test_scope_settings_for_each_scope():
    params = load_params()
    assert scope_settings(params, "sample") == ("sample.json", "", params["llm"]["cache_dir"])
    assert scope_settings(params, "wide") == ("sample_wide.json", "_wide", "outputs/cache_wide")
    assert scope_settings(params, "chia") == ("sample_chia.json", "_chia", "outputs/cache_chia")


def test_extract_scope_chia_refuses_fixture_and_record():
    def run(*args):
        return subprocess.run([sys.executable, "src/eligo/extract.py", "--scope", "chia", *args], cwd=ROOT,
                              capture_output=True, text=True)
    r = run("--fixture")
    assert r.returncode != 0 and "--scope chia runs on the real snapshot only" in r.stderr
    r = run("--record")
    assert r.returncode != 0 and "use src/eligo/batch_record.py --scope chia" in r.stderr


# ---------- batch_record.py --scope

def test_batch_record_default_scope_is_wide():
    for cmd in (["plan"], ["status"], ["collect"], ["submit", "--max-usd", "1"]):
        assert br.build_parser().parse_args(cmd).scope == "wide"
    assert br.build_parser().parse_args(["plan", "--scope", "chia"]).scope == "chia"


def test_batch_record_scope_paths():
    params = load_params()
    assert br.scope_paths(params, "wide") == ("outputs/cache_wide", "outputs/batches", "sample_wide.json",
                                              [params["llm"]["cache_dir"]])
    assert br.scope_paths(params, "chia") == ("outputs/cache_chia", "outputs/batches_chia", "sample_chia.json",
                                              [params["llm"]["cache_dir"], "outputs/cache_wide"])


def test_copy_recorded_takes_the_first_source_and_skips_present(tmp_path):
    main, wide, dst = tmp_path / "main", tmp_path / "wide", tmp_path / "chia"
    main.mkdir()
    wide.mkdir()
    (wide / "k1.json").write_text("from wide")
    (main / "k2.json").write_text("from main")
    (wide / "k2.json").write_text("from wide")
    assert br.copy_recorded("k1", [main, wide], dst) == "copied"
    assert (dst / "k1.json").read_text() == "from wide"
    assert br.copy_recorded("k2", [main, wide], dst) == "copied"
    assert (dst / "k2.json").read_text() == "from main"
    assert br.copy_recorded("k2", [main, wide], dst) == "present"
    assert br.copy_recorded("k3", [main, wide], dst) == "missing"


def test_spend_run_is_tagged_and_old_runs_are_untouched():
    old = {"collected_at": "2026-12-13T05:21:48+00:00", "entries_written": 131496, "estimated_usd": 8.0024}
    log = {"runs": [dict(old)]}
    entry = {"usage": {"input_tokens": 1000, "output_tokens": 100, "cache_creation_input_tokens": 0,
                       "cache_read_input_tokens": 0}}
    price = load_params()["batch"]["price_per_mtok"]
    br.add_spend_run(log, br.spend_run([entry], {"succeeded": 1}, price, "chia"))
    assert log["runs"][0] == old
    assert log["runs"][1]["scope"] == "chia" and log["runs"][1]["entries_written"] == 1


# ---------- eval_chia picks the sample

def add_chia_outputs(root, rules=True):
    (root / "sample_chia.json").write_text(json.dumps(
        {"nct_ids": ["NCT90000011", "NCT90000012", "NCT90000013"]}) + "\n")
    if rules:
        rows = (root / "rules_wide.csv").read_text() + "NCT90000013,1,age,rule\n"
        (root / "rules_chia.csv").write_text(rows)
        cov = (root / "coverage_wide.csv").read_text() + "NCT90000013,1,rule,,\nNCT90000013,2,decline:subjective,,\n"
        (root / "coverage_chia.csv").write_text(cov)


def test_eval_chia_uses_the_chia_sample_when_present(tmp_path):
    root = copy_fixture(tmp_path)
    add_chia_outputs(root)
    res, md = ec.run(ec.fixture_paths(root))
    assert res["sample"]["name"] == "chia" and len(res["in_sample"]) == 3 and len(res["aligned"]) == 12
    assert "- **chia**: the recorded section 6 fallback" in md
    assert "| in the sample (chia: `" in md and "rules_chia.csv" in md
    assert ec.metrics(res["rows"])["age"] == (2, 2, 2)    # NCT90000013 "Age over 65" now counts on both sides


def test_eval_chia_stays_on_wide_until_the_chia_rules_exist(tmp_path):
    root = copy_fixture(tmp_path)
    add_chia_outputs(root, rules=False)
    res, md = ec.run(ec.fixture_paths(root))
    assert res["sample"]["name"] == "wide" and len(res["aligned"]) == 10
    assert "these do not exist yet" in md and "rules_chia.csv" in md
