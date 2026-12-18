"""Tests for src/eligo/eval_cost_latency.py (Part 10 B6, token cost and latency).

tests/fixtures/cost/ holds constructed caches (made up, not recorded): 5 extraction entries plus a .gitkeep, 4 agent
calls (prompt v4: question one, its repair call, question two; prompt v3: question one) and a batch_spend.json with
a wide run (no scope) and a chia run. Every expected value below is computed by hand from those files. The API part
serves src/eligo/api.py on the pipeline fixture in replay with no API key and replays the recorded question F01.
"""

import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import eval_cost_latency as ec  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "cost"
PRICE = {"input": 0.10, "output": 0.50}


def test_p90_is_linear_interpolation():
    assert ec.p90([100, 200, 300, 400, 20000]) == pytest.approx(400 + 0.6 * 19600)   # rank 0.9 * 4 = 3.6
    assert ec.p90([7]) == 7
    assert ec.p90(list(range(1, 21))) == pytest.approx(18.1)                        # rank 0.9 * 19 = 17.1


def test_extraction_hand_computed():
    x = ec.extraction(FIX / "cache")
    assert x["entries"] == 5 and x["skipped_files"] == [".gitkeep"]
    assert (x["input_tokens"]["median"], x["input_tokens"]["p90"]) == (4020, pytest.approx(4036))
    assert (x["output_tokens"]["median"], x["output_tokens"]["p90"]) == (120, pytest.approx(376))
    assert (x["latency_ms"]["median"], x["latency_ms"]["p90"], x["latency_ms"]["max"]) == (300, pytest.approx(12160),
                                                                                         20000)
    assert x["latency_over_10s"] == 1 and x["entries_without_latency"] == 0


def test_batch_cost_per_line():
    b = ec.batch(FIX / "batch_spend.json")
    r1, r2 = b["runs"]
    assert (r1["scope"], r1["scope_in_file"], r1["usd_per_line"]) == ("wide", False, pytest.approx(0.000075))
    assert (r2["scope"], r2["usd_per_line"]) == ("chia", pytest.approx(0.00006))
    assert r2["tokens_per_line"]["cache_read_input_tokens"] == 3000
    assert b["by_scope"]["wide"]["entries_written"] == 20 and b["by_scope"]["chia"]["estimated_usd"] == 0.06


def test_agent_calls_answers_and_cost():
    a = ec.agent(FIX / "cache_agent", PRICE)
    v4, al = a["by_version"]["v4"], a["all"]
    # costs: a1 0.00095, a2 (repair of a1) 0.001, a3 0.00075, a4 (v3) 0.00015
    assert (v4["calls"], v4["answers"], v4["repair_calls"]) == (3, 2, 1)
    assert v4["usd_per_call"]["median"] == pytest.approx(0.00095)
    assert sorted([v4["usd_per_answer"]["min"], v4["usd_per_answer"]["max"]]) == [pytest.approx(0.00075),
                                                                                  pytest.approx(0.00195)]
    assert v4["usd_per_answer"]["median"] == pytest.approx(0.00135)
    assert (v4["latency_ms"]["median"], v4["input_tokens"]["median"]) == (2000, 7000)
    # the v3 call has the same first message but another system prompt and version: its own answer
    assert (al["calls"], al["answers"], al["repair_calls"]) == (4, 3, 1)
    assert al["usd_total"] == pytest.approx(0.00285)


def test_demo_question_is_recorded():
    assert ec.demo(False)["qid"] == "R03" and ec.demo(False)["nct_id"] == "NCT07083336"
    assert ec.demo(True)["qid"] == "F01"


@pytest.fixture(scope="module")
def pipeline_fixture():
    for stage in ("flatten", "extract", "match"):
        p = subprocess.run([sys.executable, f"src/eligo/{stage}.py", "--fixture"], cwd=ROOT, capture_output=True,
                           text=True, env={k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"})
        assert p.returncode == 0, f"{stage} --fixture failed:\n{p.stderr[-2000:]}"


def test_run_on_fixture_serves_the_api_in_replay(pipeline_fixture, tmp_path):
    paths = {**ec.fixture_paths(), "out_md": tmp_path / "b6.md", "out_json": tmp_path / "b6.json"}
    res, md = ec.run(paths, date(2026, 12, 17), n=3)
    s = res["api"]
    assert s["health"]["agent_mode"] == "replay" and s["requests_each"] == 3
    for k in ("screen", "why", "trial_patients"):
        e = s["endpoints"][k]
        assert e["ms"]["n"] == 3 and len(e["all_ms"]) == 3 and e["ms"]["max"] >= e["ms"]["median"] > 0
    assert "declined: False" in s["endpoints"]["why"]["detail"] and "F01" in s["endpoints"]["why"]["detail"]
    m = s["machine"]
    assert m["cpu"] and m["os"] and m["python"] and m["logical_cpus"]
    for text in ("Local, replay, not AWS", "**Machine:**", "Batch entries have no latency",
                 "the Anthropic Console bill is the authority", "5 entries (measured"):
        assert text in md
    ec.write_outputs(paths, res, md)
    data = json.loads(paths["out_json"].read_text())
    assert data["labels"]["api_ms"] == "measured, local, replay, not AWS"
    assert data["labels"]["batch_usd"].startswith("estimate")


def test_cli_fixture(pipeline_fixture):
    r = subprocess.run([sys.executable, str(ROOT / "src/eligo/eval_cost_latency.py"), "--fixture"], cwd=ROOT,
                       capture_output=True, text=True,
                       env={k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"})
    assert r.returncode == 0, r.stderr
    assert "extraction 5 entries, latency median 300 ms; agent 4 calls, 3 answers" in r.stdout
    data = json.loads((FIX / "out" / "eval_cost_latency.json").read_text())
    assert all(data["api"]["endpoints"][k]["ms"]["n"] == 20 for k in ("screen", "why", "trial_patients"))
