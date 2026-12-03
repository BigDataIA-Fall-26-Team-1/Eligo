"""Unit tests for the spot-check selection and summary (made-up data)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from eligo import spot_check_matching as sc  # noqa: E402


def _summary():
    rows = [("p%d" % i, "NCTA", "excluded") for i in range(10)]  # one trial excludes everyone
    rows += [("p0", "NCTB", "excluded"), ("p1", "NCTC", "excluded"), ("p2", "NCTD", "possible_match")]
    return pd.DataFrame(rows, columns=["patient_id", "nct_id", "rollup"])


def test_selection_is_deterministic_and_spreads_across_trials():
    a, b = sc.select_pairs(_summary(), n=4), sc.select_pairs(_summary(), n=4)
    assert a.equals(b)
    assert set(a["nct_id"].head(3)) == {"NCTA", "NCTB", "NCTC"}  # one per trial first
    assert "NCTD" not in set(a["nct_id"])  # only excluded pairs


def test_summary_counts_pairs_not_rules():
    sheet = pd.DataFrame({"pair": ["x", "x", "y", "z"],
                          "verdict": ["correct", "correct", "correct", "wrong_extraction"]})
    counts, n_pairs, n_ok = sc.summarise(sheet)
    assert (n_pairs, n_ok) == (3, 2) and counts == {"correct": 2, "wrong_extraction": 1}


def test_summary_refuses_empty_verdicts():
    with pytest.raises(SystemExit):
        sc.summarise(pd.DataFrame({"pair": ["x"], "verdict": [""]}))
