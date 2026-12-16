"""Part 5: match synthetic patients against the matchable rules (prototype).

For every living patient and every trial extract processed, each rule with
line_category 'rule' gets pass, fail or unknown, always with a reason:

    age                 completed units of the rule's unit (whole years, months, weeks or days) at
                        patients.reference_date; side and strictness from crosscheck.AGE_BOUND, so
                        exclusion flips exactly as in the crosscheck; age eq -> unknown
    sex                 GENDER M/F; inclusion eq female passes F, exclusion flips; missing -> unknown.
                        A sex rule whose whole criteria line (line_text, the line's clean_text, not the
                        source_span) matches SUBGROUP_RE (pregnancy, breastfeeding and similar) -> unknown:
                        such a line names a subgroup, and a whole-sex rule from it would exclude every
                        patient of that sex. The rule needs review (issue #145).
    condition_present   mapped code found (per match_on) -> inclusion pass, exclusion fail;
                        mapped but not in the record -> inclusion fail, exclusion pass;
                        unmapped term -> unknown
    condition_absent    the inverse, same mapping
                        With the expanded mapping (Part 3, mappings/conditions_v2_expanded.csv) a term's
                        codes are the union of all its rows; a code reached by several rows counts once,
                        with its shortest "is a" path. A hit below the rule code names the path:
                        "found 88805009 (active), a kind of 56265001 (88805009 > 42343007 > 415991003 > 56265001)".
    pregnancy           GENDER M, pass directions only: inclusion absent and exclusion present -> pass
                        (he is not pregnant). The two fail directions, inclusion present and exclusion
                        absent, stay unknown: on the wide sample 58 of 133 such rules were encoded wrong
                        (mostly "must not be pregnant" under an exclusion heading, or exclusion lines under
                        an inclusion heading), so a fail would wrongly exclude men. The rule needs review.
                        GENDER F or missing -> unknown (pregnancy status is not in the record)
    lab_range           with labs (match.py main, and the shared data layer behind the API, MCP server and app):
                        the rule's item, lowercased with whitespace collapsed, must be a row of patients.lab_mapping
                        (mappings/labs_v1.csv, every row a human decision: item -> LOINC and the unit Synthea
                        records, plus listed spellings of that same unit). The rule's unit must equal that unit or
                        a listed spelling after lowercasing and removing spaces; there is never a conversion. The
                        patient's most recent result for the LOINC on or before reference_date, no older than
                        patients.lab_max_age_days, is compared by the rule's op and value; literal polarity:
                        satisfied -> inclusion pass, exclusion fail. Unmapped item, unit mismatch, no result, a
                        result too old or two values at the same latest time -> unknown, with the reason. The
                        reason names the LOINC, value, unit and date used. Without labs (labs=None, the default):
                        unknown, "lab_range not matched in prototype".
    medication_within, procedure_within -> unknown (prototype)

"Not in record" counts as absent: Synthea records are complete for the conditions it
models. Real EHR data would need unknown instead.

Rules come from load_rules(), which adds each rule's line_text from criteria_lines.parquet and stops
with an error if a rule has no criteria line. A rule dict without line_text (constructed in tests, or
demo_data.screen) is matched without the subgroup check.

Rollup per patient and trial: any fail -> excluded; else any unknown ->
possible_needs_info; else possible_match; a trial with no matchable rules -> no_rules.
Deceased patients (DEATHDATE set) are left out. A reason names only the mapped code a
rule asks about, never a patient's other conditions.

Writes reports/match_results.csv, reports/match_summary.csv (with the trial's
line coverage from reports/coverage.csv) and reports/mapping_coverage.csv.

Usage (from the repo root):
    python src/eligo/match.py              # real sample rules x data/patients/csv
    python src/eligo/match.py --fixture    # fixture rules x tests/fixtures/patients
    python src/eligo/match.py --scope wide # wide sample: data/rules_wide, reports/coverage_wide.csv;
                                           # writes match_results_wide.csv, match_summary_wide.csv,
                                           # mapping_coverage_wide.csv
"""

import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.crosscheck import AGE_BOUND  # noqa: E402

PROTOTYPE_UNKNOWN = ("lab_range", "medication_within", "procedure_within")
LAB_OPS = {"gt": (">", lambda a, b: a > b), "gte": (">=", lambda a, b: a >= b), "lt": ("<", lambda a, b: a < b),
           "lte": ("<=", lambda a, b: a <= b),
           "eq": ("=", lambda a, b: math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9))}
# Subgroup lines: one keyword list, shared with sex_disagreement.py (the wide-sample sex finding).
SUBGROUP_TEXT = ("pregnan, lactat, breastfeed / breast feed / breast-feed, nursing, childbearing / child-bearing, "
                 "contracep, menopaus")
SUBGROUP_RE = re.compile(r"pregnan|lactat|breast-?\s?feed|nursing|child-?\s?bearing|contracep|menopaus", re.I)
SUBGROUP_REASON = "sex rule from a subgroup line (pregnancy, breastfeeding or similar); the rule needs review"
PREGNANCY_UNKNOWN_REASON = "pregnancy not matched in prototype"
PREGNANCY_MAN_FAIL_REASON = "pregnancy rule would exclude a man; not decided, the rule needs review"
TRIAGED = ("none_declared", "no_section_heading", "non_patient_population", "cohort_specific",
           "inclusion_disjunction", "not_recorded")
ROLLUPS = ("excluded", "possible_needs_info", "possible_match", "no_rules")
SEX_OF = {"female": "F", "male": "M"}


def completed_units(birth, ref, unit):
    """Whole years, months, weeks or days between birth and ref (the clinical age convention)."""
    before_birthday = (ref.month, ref.day) < (birth.month, birth.day)
    if unit == "years":
        return ref.year - birth.year - before_birthday
    if unit == "months":
        return (ref.year - birth.year) * 12 + ref.month - birth.month - (ref.day < birth.day)
    days = (ref - birth).days
    return days // 7 if unit == "weeks" else days


def load_mapping(path):
    """rule_term -> {'codes': set, 'match_on': 'active'|'ever', 'paths': {code: (distance, rule_code, via)}}.

    Reads a v1-style file (snomed_code column; every code is its own path, distance 0) or the expanded
    file from expand_mapping.py (patient_code, rule_code, distance, via columns). One match_on per term.
    A term's codes are the union of all its rows; a code reached by several rows counts once and keeps
    its shortest path (on equal distance, the earlier row).
    """
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            term = r["rule_term"].strip().lower()
            m = out.setdefault(term, {"codes": set(), "match_on": r["match_on"], "paths": {}})
            if m["match_on"] != r["match_on"]:
                raise ValueError(f"mapping term {term!r} has more than one match_on")
            if "patient_code" in r:
                code, path = r["patient_code"], (int(r["distance"]), r["rule_code"], r["via"])
            else:
                code = r["snomed_code"]
                path = (0, code, code)
            m["codes"].add(code)
            if code not in m["paths"] or path[0] < m["paths"][code][0]:
                m["paths"][code] = path
    return out


def patient_codes(conditions, wanted):
    """patient -> {code: active?} for mapped codes only (no other conditions are kept)."""
    out = defaultdict(dict)
    for c in conditions:
        code = c["CODE"]
        if code in wanted:
            active = not c.get("STOP")
            out[c["PATIENT"]][code] = out[c["PATIENT"]].get(code, False) or active
    return out


def _age(rule, patient, ref):
    key = (rule["section"], rule["op"])
    if key not in AGE_BOUND:
        return "unknown", f"age {rule['op']} not supported"
    if not patient.get("BIRTHDATE"):
        return "unknown", "no birth date"
    side, inclusive = AGE_BOUND[key]
    unit, v = rule["unit"], rule["value_number"]
    age = completed_units(date.fromisoformat(patient["BIRTHDATE"]), ref, unit)
    if side == "lower":
        ok, sym = (age >= v, ">=") if inclusive else (age > v, ">")
    else:
        ok, sym = (age <= v, "<=") if inclusive else (age < v, "<")
    return ("pass" if ok else "fail"), f"age {age} {unit}, allowed {sym} {v:g} {unit}"


def _sex(rule, patient):
    if SUBGROUP_RE.search(rule.get("line_text") or ""):
        return "unknown", SUBGROUP_REASON
    g = patient.get("GENDER")
    want = SEX_OF.get((rule["value_text"] or "").lower())
    if g not in ("M", "F") or want is None:
        return "unknown", "sex not recorded" if g not in ("M", "F") else "sex value not recognised"
    same = g == want
    if rule["section"] == "inclusion":
        return ("pass" if same else "fail"), f"GENDER {g}, rule requires {want}"
    return ("fail" if same else "pass"), f"GENDER {g}, rule excludes {want}"


def _pregnancy(rule, patient):
    """Decided for a man only, and only when he passes: he is not pregnant. A rule that would fail him stays
    unknown, because those rules are often encoded with the wrong polarity (see the module docstring)."""
    if patient.get("GENDER") != "M":
        return "unknown", PREGNANCY_UNKNOWN_REASON
    satisfied = rule["op"] == "absent"
    if satisfied == (rule["section"] == "inclusion"):
        return "pass", "GENDER M, not pregnant"
    return "unknown", PREGNANCY_MAN_FAIL_REASON


def norm_item(s):
    return " ".join((s or "").lower().split())


def norm_unit(s):
    return re.sub(r"\s+", "", (s or "").lower())


def load_lab_mapping(path):
    """rule item (normalised) -> {'loinc', 'unit', 'units' (the unit and its listed spellings, normalised)}."""
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            item = norm_item(r["rule_item"])
            if item in out:
                raise ValueError(f"lab mapping item {item!r} appears twice")
            spellings = [s for s in (r.get("rule_unit_spellings") or "").split("|") if s.strip()]
            out[item] = {"loinc": r["loinc"].strip(), "unit": r["unit"].strip(),
                         "units": {norm_unit(r["unit"])} | {norm_unit(s) for s in spellings}}
    return out


def lab_results(observations, wanted, ref):
    """patient -> {loinc: (timestamp, [values at that timestamp], unit)}: the most recent numeric result on or
    before ref, for the wanted LOINCs only (no other result of any patient is kept)."""
    out = defaultdict(dict)
    for o in observations:
        code = o["CODE"]
        if code not in wanted or (o.get("TYPE") or "numeric") != "numeric":
            continue
        ts = o["DATE"]
        if date.fromisoformat(ts[:10]) > ref:
            continue
        try:
            value = float(o["VALUE"])
        except (TypeError, ValueError):
            continue
        mine = out[o["PATIENT"]]
        cur = mine.get(code)
        if cur is None or ts > cur[0]:
            mine[code] = (ts, [value], o.get("UNITS") or "")
        elif ts == cur[0] and value not in cur[1]:
            cur[1].append(value)
    return out


def load_labs(mapping_path, observations_path, ref, max_age_days):
    """The labs argument of match() and evaluate(); None when observations.csv is absent (the test fixture)."""
    if not Path(observations_path).exists():
        return None
    mapping = load_lab_mapping(mapping_path)
    with open(observations_path, newline="", encoding="utf-8") as f:
        results = lab_results(csv.DictReader(f), {m["loinc"] for m in mapping.values()}, ref)
    return {"mapping": mapping, "results": results, "max_age_days": int(max_age_days)}


def _lab(rule, patient, labs, ref):
    item = norm_item(rule.get("item"))
    m = labs["mapping"].get(item)
    if m is None:
        return "unknown", f"lab item {item!r} not mapped"
    loinc, unit, rule_unit = m["loinc"], m["unit"], rule.get("unit") or ""
    if norm_unit(rule_unit) not in m["units"]:
        return "unknown", f"rule unit {rule_unit!r} differs from the recorded unit {unit!r} ({loinc}); no conversion"
    res = labs["results"].get(patient["Id"], {}).get(loinc)
    if res is None:
        return "unknown", f"no {loinc} result on or before {ref.isoformat()}"
    ts, values, res_unit = res
    day = ts[:10]
    if norm_unit(res_unit) != norm_unit(unit):
        return "unknown", f"latest {loinc} is recorded in {res_unit!r}, not {unit!r}; no conversion"
    if len(values) > 1:
        return "unknown", f"latest {loinc} has {len(values)} different values on {day}"
    value = values[0]
    if (ref - date.fromisoformat(day)).days > labs["max_age_days"]:
        return "unknown", f"latest {loinc} is {value:g} {res_unit} on {day}, older than {labs['max_age_days']} days"
    if rule["op"] not in LAB_OPS or rule.get("value_number") is None:
        return "unknown", f"lab_range {rule['op']} not supported"
    sym, test = LAB_OPS[rule["op"]]
    rv = float(rule["value_number"])
    satisfied = test(value, rv)
    reason = f"{loinc} {value:g} {res_unit} on {day}, rule {sym} {rv:g} {rule_unit}"
    # satisfied: the patient's value meets the rule; inclusion needs it, exclusion forbids it
    return ("pass" if satisfied == (rule["section"] == "inclusion") else "fail"), reason


def _condition(rule, codes_of_patient, mapping):
    term = (rule["value_text"] or "").strip().lower()
    m = mapping.get(term)
    if m is None:
        return "unknown", f"term {term!r} not mapped"
    paths = m.get("paths", {})
    # closest code first (fewest "is a" steps); with v1 every distance is 0, so the order is the code order
    hits = sorted((c for c in m["codes"] if c in codes_of_patient
                   and (m["match_on"] == "ever" or codes_of_patient[c])),
                  key=lambda c: (paths.get(c, (0,))[0], c))
    present_wanted = rule["field"] == "condition_present"
    inclusion = rule["section"] == "inclusion"
    if hits:
        how = "active" if m["match_on"] == "active" else "on record"
        reason = f"found {hits[0]} ({how})"
        distance, rule_code, via = paths.get(hits[0], (0, hits[0], hits[0]))
        if distance > 0:
            reason += f", a kind of {rule_code} ({via})"
        satisfied = present_wanted
    else:
        n = len(m["codes"])
        reason = f"not in record ({m['match_on']}, {n} mapped code{'' if n == 1 else 's'})"
        satisfied = not present_wanted
    # satisfied: the patient has what the rule states; inclusion needs it, exclusion forbids it
    return ("pass" if satisfied == inclusion else "fail"), reason


def evaluate(rule, patient, codes_of_patient, mapping, ref, labs=None):
    f = rule["field"]
    if f == "age":
        return _age(rule, patient, ref)
    if f == "sex":
        return _sex(rule, patient)
    if f == "pregnancy":
        return _pregnancy(rule, patient)
    if f in ("condition_present", "condition_absent"):
        return _condition(rule, codes_of_patient, mapping)
    if f == "lab_range" and labs is not None:
        return _lab(rule, patient, labs, ref)
    if f in PROTOTYPE_UNKNOWN:
        return "unknown", f"{f} not matched in prototype"
    return "unknown", f"field {f} not supported"


def rollup(outcomes):
    if not outcomes:
        return "no_rules"
    if "fail" in outcomes:
        return "excluded"
    return "possible_needs_info" if "unknown" in outcomes else "possible_match"


def trial_coverage(coverage_rows):
    cov = defaultdict(Counter)
    for r in coverage_rows:
        c, k = r["category"], cov[r["nct_id"]]
        k["lines_in"] += 1
        k["rule_lines"] += c == "rule"
        k["low_confidence_lines"] += c == "low_confidence"
        k["declined_lines"] += c.startswith("decline:")
        k["triaged_lines"] += c in TRIAGED
        k["refused_lines"] += c.startswith("schema_refused:")
    return cov


def match(patients, conditions, rules, mapping, coverage_rows, ref, labs=None):
    """-> (results rows, summary rows). Only living patients; only line_category 'rule'.
    labs: from load_labs(); None leaves lab_range rules unknown (prototype)."""
    alive = sorted((p for p in patients if not p.get("DEATHDATE")), key=lambda p: p["Id"])
    rules = sorted((r for r in rules if r["line_category"] == "rule"),
                   key=lambda r: (r["nct_id"], r["line_no"], r["rule_index"]))
    by_trial = defaultdict(list)
    for r in rules:
        by_trial[r["nct_id"]].append(r)
    cov = trial_coverage(coverage_rows)
    trials = sorted(set(cov) | set(by_trial))
    wanted = set().union(*(m["codes"] for m in mapping.values())) if mapping else set()
    codes = patient_codes(conditions, wanted)
    results, summary = [], []
    for p in alive:
        mine = codes.get(p["Id"], {})
        for nct in trials:
            outcomes = []
            for r in by_trial.get(nct, []):
                outcome, reason = evaluate(r, p, mine, mapping, ref, labs)
                outcomes.append(outcome)
                results.append({"patient_id": p["Id"], "nct_id": nct, "line_no": r["line_no"],
                                "rule_index": r["rule_index"], "field": r["field"], "outcome": outcome,
                                "reason": reason, "source_span": r["source_span"]})
            n = Counter(outcomes)
            k = cov.get(nct, Counter())
            summary.append({"patient_id": p["Id"], "nct_id": nct, "rollup": rollup(outcomes),
                            "n_pass": n["pass"], "n_fail": n["fail"], "n_unknown": n["unknown"],
                            "rules_evaluated": len(outcomes), "lines_in": k["lines_in"],
                            "rule_lines": k["rule_lines"], "low_confidence_lines": k["low_confidence_lines"],
                            "declined_lines": k["declined_lines"], "triaged_lines": k["triaged_lines"],
                            "refused_lines": k["refused_lines"]})
    return results, summary


def mapping_coverage(rules, mapping):
    terms = defaultdict(lambda: {"fields": set(), "rules": 0, "trials": set()})
    for r in rules:
        if r["line_category"] == "rule" and r["field"] in ("condition_present", "condition_absent"):
            t = terms[(r["value_text"] or "").strip().lower()]
            t["fields"].add(r["field"])
            t["rules"] += 1
            t["trials"].add(r["nct_id"])
    rows = []
    for term, t in terms.items():
        m = mapping.get(term)
        rows.append({"rule_term": term, "fields": " | ".join(sorted(t["fields"])), "mapped": "yes" if m else "no",
                     "codes": len(m["codes"]) if m else 0, "match_on": m["match_on"] if m else "",
                     "rules": t["rules"], "trials": len(t["trials"])})
    return sorted(rows, key=lambda r: (-r["rules"], r["rule_term"]))


def load_rules(rules_path, criteria_lines_path):
    """Every rule of rules.parquet as a dict, with line_text = the clean_text of its criteria line.
    Raises ValueError if any rule has no criteria line: the subgroup check must never be skipped silently."""
    import duckdb
    rp, cp = Path(rules_path).as_posix(), Path(criteria_lines_path).as_posix()
    cur = duckdb.connect().execute(
        f"SELECT r.*, c.clean_text AS line_text, c.nct_id IS NOT NULL AS has_line "
        f"FROM read_parquet('{rp}') r "
        f"LEFT JOIN (SELECT nct_id, line_no, clean_text FROM read_parquet('{cp}')) c "
        f"ON c.nct_id = r.nct_id AND c.line_no = r.line_no")
    cols = [d[0] for d in cur.description]
    rules = [dict(zip(cols, row)) for row in cur.fetchall()]
    missing = [(r["nct_id"], r["line_no"]) for r in rules if not r["has_line"]]
    if missing:
        raise ValueError(f"{len(missing)} rule(s) in {rules_path} have no criteria line in {criteria_lines_path}, "
                         f"e.g. {missing[0]}")
    for r in rules:
        del r["has_line"]
    return rules


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")   # LF: dvc.lock hashes LF bytes
        w.writeheader()
        w.writerows(rows)


def main():
    def add_args(ap):
        ap.add_argument("--scope", choices=("sample", "wide"), default="sample",
                        help="sample: data/rules and reports/coverage.csv (default); "
                             "wide: data/rules_wide and reports/coverage_wide.csv")

    args = parse_args(add_args)
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    wide = args.scope == "wide"
    if wide and fixture:
        sys.exit("--scope wide runs on the real snapshot only")
    suffix = "_wide" if wide else ""
    pp = params["patients"]
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    rules_root = f"{params['data']['fixture_dir']}/out/rules" if fixture else params["paths"]["rules"] + suffix
    pdir = REPO_ROOT / (f"{params['data']['fixture_dir']}/patients" if fixture else pp["dir"])

    rules = load_rules(REPO_ROOT / rules_root / snapshot_id / "rules.parquet",
                       REPO_ROOT / params["paths"]["flat"] / snapshot_id / "criteria_lines.parquet")
    mapping = load_mapping(REPO_ROOT / pp["match_mapping"])
    patients = _read_csv(pdir / "patients.csv")
    conditions = _read_csv(pdir / "conditions.csv")
    coverage_rows = _read_csv(reports / f"coverage{suffix}.csv")
    ref = date.fromisoformat(str(pp["reference_date"]))
    labs = load_labs(REPO_ROOT / pp["lab_mapping"], pdir / "observations.csv", ref, pp["lab_max_age_days"])

    # One living patient at a time, written as it goes, so memory holds one patient's rows
    # (the wide sample has over a million result rows). match() sorts patients by Id, so the
    # files come out in the same order and with the same bytes as one call for everyone.
    alive_patients = sorted((p for p in patients if not p.get("DEATHDATE")), key=lambda p: p["Id"])
    rollups, outcomes, trials, n_results = Counter(), Counter(), set(), 0
    with (open(reports / f"match_results{suffix}.csv", "w", newline="", encoding="utf-8") as fr,
          open(reports / f"match_summary{suffix}.csv", "w", newline="", encoding="utf-8") as fs):
        wr = csv.DictWriter(fr, fieldnames=["patient_id", "nct_id", "line_no", "rule_index", "field",
                                            "outcome", "reason", "source_span"],
                            lineterminator="\n")   # LF: dvc.lock hashes LF bytes
        wr.writeheader()
        ws = None
        for p in alive_patients:
            results, summary = match([p], conditions, rules, mapping, coverage_rows, ref, labs)
            wr.writerows(results)
            if ws is None and summary:
                ws = csv.DictWriter(fs, fieldnames=list(summary[0]), lineterminator="\n")
                ws.writeheader()
            if ws is not None:
                ws.writerows(summary)
            n_results += len(results)
            outcomes.update(r["outcome"] for r in results)
            rollups.update(s["rollup"] for s in summary)
            trials.update(s["nct_id"] for s in summary)
        if ws is None:
            csv.DictWriter(fs, fieldnames=["patient_id", "nct_id", "rollup"], lineterminator="\n").writeheader()
    _write_csv(reports / f"mapping_coverage{suffix}.csv", mapping_coverage(rules, mapping),
               ["rule_term", "fields", "mapped", "codes", "match_on", "rules", "trials"])
    alive = sum(1 for p in patients if not p.get("DEATHDATE"))
    print(json.dumps({"patients_records": len(patients), "patients_alive": alive,
                      "trials": len(trials), "result_rows": n_results,
                      "rollups": dict(sorted(rollups.items())),
                      "outcomes": dict(sorted(outcomes.items()))}, indent=2))


if __name__ == "__main__":
    main()
