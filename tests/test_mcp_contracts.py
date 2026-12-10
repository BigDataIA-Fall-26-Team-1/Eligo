"""Tests for the MCP tool contracts (src/eligo/mcp_contracts.py).

Made-up inputs only, no data files: the contracts are checked against the repo's own code
(extract.rules_schema, match.match, match.ROLLUPS), so a change there that breaks a contract fails here.
"""

import sys
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eligo import mcp_contracts as c  # noqa: E402
from eligo import match as m  # noqa: E402
from eligo.extract import rules_schema  # noqa: E402


def test_exactly_six_tools_with_the_agreed_names():
    assert c.TOOL_NAMES == ("get_trial", "get_criteria", "get_rules", "get_patient_summary",
                            "match_patient", "search_criteria")
    assert tuple(c.TOOLS) == c.TOOL_NAMES


def test_every_model_refuses_unknown_keys():
    for inp, out in c.TOOLS.values():
        for model in (inp, out):
            assert model.model_config.get("extra") == "forbid", model.__name__
    with pytest.raises(ValidationError):
        c.GetTrialInput(nct_id="NCT07083336", something_else=1)


@pytest.mark.parametrize("bad", ["NCT123", "nct07083336", "NCT070833361", "07083336", ""])
def test_nct_id_must_look_like_an_nct_id(bad):
    with pytest.raises(ValidationError):
        c.GetTrialInput(nct_id=bad)


def test_match_patient_needs_exactly_one_patient():
    c.MatchPatientInput(patient_id="08917fa9")
    c.MatchPatientInput(patient={"age_years": 60, "sex": "male"})
    with pytest.raises(ValidationError):
        c.MatchPatientInput()
    with pytest.raises(ValidationError):
        c.MatchPatientInput(patient_id="08917fa9", patient={"age_years": 60, "sex": "male"})


def test_inline_patient_age_and_sex_are_checked():
    with pytest.raises(ValidationError):
        c.InlinePatient(age_years=121, sex="male")
    with pytest.raises(ValidationError):
        c.InlinePatient(age_years=60, sex="other")


def test_search_scope_is_extracted_only():
    assert c.SearchCriteriaInput(query="insulin").scope == "extracted"
    with pytest.raises(ValidationError):
        c.SearchCriteriaInput(query="insulin", scope="registry")


def test_optional_limits_default_to_none_so_params_yaml_decides():
    assert c.GetCriteriaInput(nct_id="NCT07083336").limit is None
    assert c.SearchCriteriaInput(query="insulin").limit is None
    assert c.MatchPatientInput(patient_id="x").include_reasons is None
    assert c.GetCriteriaInput(nct_id="NCT07083336").include_raw is False


def test_rule_row_matches_the_columns_extract_writes():
    written = set(rules_schema().names)
    assert set(c.RuleRow.model_fields) == written - {"nct_id", "prompt_version", "model_id", "cache_key"}


def test_rule_result_and_rollups_match_match_py():
    rule = {"nct_id": "NCT00000001", "line_no": 3, "rule_index": 0, "section": "inclusion", "field": "age",
            "op": "gte", "value_number": 18.0, "value_text": None, "unit": "years", "item": None,
            "window": None, "source_span": "aged 18 or older", "line_category": "rule"}
    patient = {"Id": "p1", "BIRTHDATE": "1966-01-01", "DEATHDATE": "", "GENDER": "M"}
    coverage = [{"nct_id": "NCT00000001", "line_no": "3", "category": "rule"}]
    results, summary = m.match([patient], [], [rule], {}, coverage, date(2026, 12, 1))
    assert set(c.RuleResult.model_fields) == set(results[0]) - {"patient_id", "nct_id"}
    c.RuleResult(**{k: results[0][k] for k in c.RuleResult.model_fields})
    assert set(c.Rollup.__args__) == set(m.ROLLUPS)
    assert summary[0]["rollup"] in m.ROLLUPS


def test_refusal_codes_are_the_five_agreed():
    assert set(c.RefusalCode.__args__) == {"invalid_input", "not_found", "not_extracted",
                                           "patient_deceased", "unknown_tool"}
    with pytest.raises(ValidationError):
        c.Refusal(code="error", message="x", call_id="1")
    assert c.ToolError(error_type="FileNotFoundError", message="x", call_id="1").error is True


def test_ledger_row_stores_chars_not_tokens():
    fields = set(c.LedgerRow.model_fields)
    assert "response_chars" in fields and "call_id" in fields
    assert not any("token" in f for f in fields)
    assert set(c.LedgerOutcome.__args__) == {"ok", "refused", "error"}


def test_every_model_has_a_json_schema():
    for inp, out in c.TOOLS.values():
        assert inp.model_json_schema()["type"] == "object"
        assert out.model_json_schema()["type"] == "object"
    assert c.LedgerRow.model_json_schema()["type"] == "object"
