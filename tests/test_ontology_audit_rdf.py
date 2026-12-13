"""Tests for the step 10a part of src/eligo/ontology_audit.py: the "Independent check (RDF and SPARQL)" section."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import ontology_audit as oa  # noqa: E402

REPORT = {"rdflib_version": "7.6.0", "rdf_classes": 1670, "rdf_subclassof_statements": 3090,
          "sparql_ancestor_pairs": 24468, "ancestors_csv_pairs": 24468, "pairs_only_in_ancestors_csv": 0,
          "pairs_only_in_sparql": 0, "expanded_mapping_rows_checked": 56,
          "not_checked": "distances (SPARQL gives the set of ancestors, not the number of steps); ancestors.py checks them",
          "checks": {"SPARQL ancestors equal ancestors.csv for every code": "passed"}}


def test_section_reports_both_counts_and_zero_differences():
    text = "\n".join(oa._rdf_lines(REPORT))
    assert "gives 24468 code and ancestor pairs; `ancestors.csv` has 24468" in text
    assert "Pairs only in `ancestors.csv`: 0; only in SPARQL: 0" in text
    assert "| SPARQL ancestors equal ancestors.csv for every code | passed |" in text
    assert "Not checked this way: distances" in text


def test_section_without_a_report_says_not_run():
    assert "Not run yet" in "\n".join(oa._rdf_lines(None))
