"""Unit tests for the pure helpers in src/eligo/flatten.py (no data, no network)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from eligo.flatten import clean_line, extract_study, line_kind, parse_age, split_criteria

CRITERIA = (
    "Inclusion Criteria:\n\n"
    "* Age 18 to 75 years\n"
    "  * sub item about troponin\n\n"
    "Exclusion criteria\n\n"
    "1. Life expectancy \\<2 yr.\n"
    "* ECOG\\>2"
)


def test_parse_age_units():
    assert parse_age("18 Years") == (18.0, "year")
    assert parse_age("6 Months") == (0.5, "month")
    assert parse_age("1 Year") == (1.0, "year")
    assert parse_age(None) == (None, None)
    assert parse_age("adult") == (None, "unparsed")
    assert parse_age("3 Fortnights") == (None, "unparsed")


def test_line_kinds():
    assert line_kind("Inclusion Criteria:") == "heading"
    assert line_kind("EXCLUSION CRITERIA") == "heading"
    assert line_kind("Key Inclusion Criteria:") == "heading"
    assert line_kind("* item") == "star"
    assert line_kind("  * sub") == "nested_star"
    assert line_kind("1. item") == "numbered"
    assert line_kind("- item") == "other_bullet"
    assert line_kind("") == "blank"
    assert line_kind("Ia&Ib (monotherapy):") == "plain_text"


def test_clean_line_removes_escapes_and_markers():
    assert clean_line("* ECOG\\>2") == "ECOG>2"
    assert clean_line("1. Life expectancy \\<2 yr.") == "Life expectancy <2 yr."
    assert clean_line("\\[bracket\\] \\& more") == "[bracket] & more"


def test_split_is_lossless_and_tracks_sections():
    rows = split_criteria("NCT1", CRITERIA)
    assert "\n".join(r["raw_text"] for r in rows) == CRITERIA
    by_text = {r["clean_text"]: r for r in rows if r["clean_text"]}
    assert by_text["Age 18 to 75 years"]["section"] == "inclusion"
    assert by_text["Life expectancy <2 yr."]["section"] == "exclusion"
    sub = by_text["sub item about troponin"]
    assert sub["depth"] == 1 and sub["parent_line_no"] == by_text["Age 18 to 75 years"]["line_no"]


def test_extract_study_skips_contacts_and_flags_unbounded_age():
    study = {"protocolSection": {
        "identificationModule": {"nctId": "NCT9"},
        "eligibilityModule": {"eligibilityCriteria": CRITERIA, "minimumAge": "18 Years"},
        "contactsLocationsModule": {
            "centralContacts": [{"name": "A Person", "email": "a@b.c"}],
            "locations": [{"facility": "Site", "city": "Boston", "country": "United States",
                           "contacts": [{"name": "B Person"}], "geoPoint": {"lat": 1.0, "lon": 2.0}}]}},
        "derivedSection": {"conditionBrowseModule": {
            "meshes": [{"id": "D1", "term": "T1"}], "ancestors": [{"id": "D0", "term": "T0"}]}}}
    trial, conds, mesh, lines, sites, chk = extract_study(study, "S", "page_0001.json", 0)
    assert trial["max_age_unbounded"] is True and trial["max_age_years"] is None
    assert trial["min_age_years"] == 18.0 and chk["lossless"]
    assert [m["relation"] for m in mesh] == ["condition", "ancestor"]
    assert sites[0]["lat"] == 1.0 and "contacts" not in sites[0]
    assert "A Person" not in str((trial, sites)) and "B Person" not in str((trial, sites))

def test_heading_variants_from_real_data():
    from eligo.flatten import heading_info
    # Real heading spellings found in snapshot 20261201T0531Z (see reports/audit_flatten.md)
    assert heading_info("İnclusion Criteria:") == ("inclusion", None)        # NCT07060235
    assert heading_info("inclusıon criteria") == ("inclusion", None)
    assert heading_info("* INCLUSION CRITERIA:") == ("inclusion", None)
    assert heading_info("-INCLUSION CRITERIA:") == ("inclusion", None)
    assert heading_info("2. Exclusion Criteria:") == ("exclusion", None)
    assert heading_info("Inclusion Criteria\uff1a") == ("inclusion", None)    # full-width colon
    assert heading_info("\\*\\*Exclusion Criteria:\\*\\*") == ("exclusion", None)
    assert heading_info("Main Inclusion Criteria:") == ("inclusion", "main")
    assert heading_info("Caregiver Inclusion Criteria:") == ("inclusion", "caregiver")
    assert heading_info("Inclusion Criteria for patients:") == ("inclusion", "for patients")


def test_criteria_sentences_are_not_headings():
    from eligo.flatten import heading_info
    assert heading_info("* Exclusion of pregnancy") is None
    assert heading_info("Inclusion criteria include adults aged 18 to 65") is None
    assert heading_info("* Patients meeting all inclusion criteria will be enrolled") is None

def test_non_inclusion_means_exclusion_and_no_criteria_is_a_statement():
    from eligo.flatten import heading_info
    # Real examples from snapshot 20261201T0531Z
    assert heading_info("Non inclusion criteria:") == ("exclusion", "non-inclusion")   # NCT05893030
    assert heading_info("Non-inclusion Criteria:") == ("exclusion", "non-inclusion")
    assert heading_info("NON-INCLUSION CRITERIA") == ("exclusion", "non-inclusion")
    assert heading_info("* Non inclusion criteria") == ("exclusion", "non-inclusion")  # NCT04888130
    assert heading_info("Criteria for non-inclusion") == ("exclusion", "non-inclusion")
    assert heading_info("No exclusion criteria") == ("exclusion", "none_declared")    # NCT06610045
    assert heading_info("* no exclusion criteria") == ("exclusion", "none_declared")  # NCT06301581
    assert heading_info("* Meeting any non-inclusion criterion") is None
