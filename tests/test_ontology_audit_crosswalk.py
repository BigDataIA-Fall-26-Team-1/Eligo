"""Tests for the step 11 part of src/eligo/ontology_audit.py: the "MeSH to SNOMED CT crosswalk (sample)" section."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import ontology_audit as oa  # noqa: E402

REPORT = {"link": "SNOMED CT code and MeSH main heading in the same UMLS concept (CUI), from ontology.py",
          "population_pairs": 444, "sample_size": 20, "selection": "ORDER BY md5(snomed_code || '|' || mesh_code), first 20",
          "precision_same": 0.75, "precision_same_text": "15 of 20 pairs same, on a 20-pair sample",
          "verdict_counts": {"same": 15, "broader": 3, "narrower": 2, "wrong": 0},
          "verdicts_marked_by": "Verdicts by Claude (LLM), not reviewed by a person."}


def test_section_states_result_and_who_marked():
    text = "\n".join(oa._crosswalk_lines(REPORT))
    assert "444 such pairs in the slice; 20 chosen by" in text
    assert "15 of 20 pairs same, on a 20-pair sample (precision 0.75); broader 3, narrower 2, wrong 0." in text
    assert "Who gave the verdicts: Verdicts by Claude (LLM), not reviewed by a person." in text
    assert "Not used in matching" in text


def test_section_without_a_report_says_not_measured():
    assert "Not measured yet" in "\n".join(oa._crosswalk_lines(None))
