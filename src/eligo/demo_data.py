"""Data and live screening for the demo page (app/streamlit_app.py).

Live screening calls eligo.match.match(), the same function the pipeline uses to write
reports/match_results.csv, so the page and the reports can never disagree. No LLM, no
network, no API key. Everything here is a plain function, unit-tested without Streamlit.
"""

import csv
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

from eligo import match as m

RULE_OUTCOME_LABELS = {"pass": "Meets", "fail": "Does not meet", "unknown": "Needs information"}
ROLLUP_LABELS = {
    "possible_match": "Possible match, pending review",
    "possible_needs_info": "Possible, needs information",
    "excluded": "Excluded by at least one rule",
    "no_rules": "No machine-checkable rules, review manually",
}
ROLLUP_ORDER = list(ROLLUP_LABELS)
OP_SYMBOL = {"gte": ">=", "gt": ">", "lte": "<=", "lt": "<", "eq": "=", "present": "present", "absent": "absent"}

# The three demo pairs from the Parts 4-5 document (patient ids are prefixes).
DEMO_PAIRS = [
    ("144c2edf", "NCT07467460", "Possible match resting on one rule"),
    ("08917fa9", "NCT07083336", "Same trial, non-diabetic patient: excluded"),
    ("75d6a35c", "NCT07083336", "Same trial, diabetic patient: possible, needs information"),
]


# ---------- reading files ----------

def read_json(path):
    return json.loads(Path(path).read_text())


def read_csv_dicts(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_rules(rules_parquet):
    import duckdb
    cur = duckdb.connect().execute(f"SELECT * FROM read_parquet('{rules_parquet}')")
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def load_parquet(path, where=""):
    import duckdb
    return duckdb.sql(f"SELECT * FROM read_parquet('{path}') {where}").df()


# ---------- patients ----------

def living_patients(patients_rows, ref):
    """Picker rows for living patients: short id, age, sex only (no identity columns kept)."""
    out = []
    for p in patients_rows:
        if p.get("DEATHDATE"):
            continue
        age = m.completed_units(date.fromisoformat(p["BIRTHDATE"]), ref, "years")
        out.append({"Id": p["Id"], "short_id": p["Id"][:8], "age": age,
                    "sex": {"M": "male", "F": "female"}.get(p.get("GENDER"), "unknown")})
    return sorted(out, key=lambda r: r["short_id"])


def resolve_prefix(picker_rows, prefix):
    hits = [r["Id"] for r in picker_rows if r["Id"].startswith(prefix)]
    return hits[0] if len(hits) == 1 else None


def condition_options(mapping_rows):
    """Distinct mapped conditions for the form: label (SNOMED description) -> codes."""
    opts = defaultdict(set)
    for r in mapping_rows:
        opts[r["description"].strip()].add(r["snomed_code"].strip())
    return {k: sorted(v) for k, v in sorted(opts.items())}


def form_patient(age_years, sex, current, past, options, ref, pid="new-patient"):
    """A typed-in patient, in the same shape match() reads from Synthea's CSVs.
    current/past are option labels; past conditions get a STOP date (resolved)."""
    if not 0 <= age_years <= 120:
        raise ValueError("age must be between 0 and 120")
    birth = date(ref.year - age_years, ref.month, ref.day)  # completed age is exactly age_years at ref
    patient = {"Id": pid, "BIRTHDATE": birth.isoformat(), "DEATHDATE": "",
               "GENDER": {"male": "M", "female": "F"}.get(sex, "")}
    conds = []
    for label, stop in [(c, "") for c in current] + [(c, ref.isoformat()) for c in past]:
        for code in options[label]:
            conds.append({"PATIENT": pid, "CODE": code, "STOP": stop})
    return patient, conds


# ---------- screening ----------

def screen(patient, conditions, rules, mapping, coverage_rows, ref, labs=None):
    """Run the pipeline's own matching for one patient -> (results df, summary df).
    labs: eligo.match.load_labs(), as match.py main() passes it; None leaves lab rules unknown."""
    results, summary = m.match([patient], conditions, rules, mapping, coverage_rows, ref, labs)
    return pd.DataFrame(results), add_manual_review(pd.DataFrame(summary), coverage_rows)


def add_manual_review(summary, coverage_rows):
    """manual_review = lines_in - rule_lines - not_a_criterion lines, plus readable labels."""
    nac = defaultdict(int)
    for r in coverage_rows:
        nac[r["nct_id"]] += r["category"] == "not_a_criterion"
    s = summary.copy()
    s["not_a_criterion_lines"] = s["nct_id"].map(nac).fillna(0).astype(int)
    s["manual_review"] = s["lines_in"].astype(int) - s["rule_lines"].astype(int) - s["not_a_criterion_lines"]
    s["result"] = s["rollup"].map(ROLLUP_LABELS)
    s["evidence"] = (s["rules_evaluated"].astype(str) + " rules checked; "
                     + s["manual_review"].astype(str) + " lines need manual review")
    s["order"] = s["rollup"].map({r: i for i, r in enumerate(ROLLUP_ORDER)})
    return s.sort_values(["order", "nct_id"], ignore_index=True)


def format_rule(r):
    """One rule as short text, e.g. 'age >= 18 years' or 'lab HbA1c <= 10.5 %'."""
    f, op = r.get("field"), OP_SYMBOL.get(r.get("op"), r.get("op") or "")
    val = r.get("value_text") if r.get("value_text") not in (None, "") else r.get("value_number")
    if isinstance(val, float) and val == int(val):
        val = int(val)
    unit = r.get("unit") or ""
    if f == "lab_range":
        text = f"lab {r.get('item') or ''} {op} {val} {unit}"
    elif f in ("medication_within", "procedure_within"):
        w = r.get("window")
        text = f"{f.split('_')[0]} {val} {op}" + (f" within {w:g} {unit}" if w is not None and w == w else "")
    elif f == "pregnancy":
        text = f"pregnancy {op}"
    else:
        text = f"{f} {op} {'' if val is None else val} {unit}"
    return " ".join(text.split())


def why(results, rules, nct_id):
    """Per-rule evidence for one trial: line, section, rule, outcome, reason, quoted criterion."""
    r = results[results["nct_id"] == nct_id]
    if r.empty:
        return pd.DataFrame(columns=["line", "section", "rule", "outcome", "reason", "criterion (quoted)"])
    idx = {(x["nct_id"], x["line_no"], x["rule_index"]): x for x in rules}
    rows = []
    for x in r.sort_values(["line_no", "rule_index"]).to_dict("records"):
        rule = idx.get((x["nct_id"], x["line_no"], x["rule_index"]), {})
        rows.append({"line": x["line_no"], "section": rule.get("section", ""), "rule": format_rule(rule),
                     "outcome": RULE_OUTCOME_LABELS[x["outcome"]], "reason": x["reason"],
                     "criterion (quoted)": x["source_span"]})
    return pd.DataFrame(rows)


def next_questions(results, summary, rules):
    """What would resolve 'needs information': unknown rules in trials not already excluded."""
    open_trials = set(summary.loc[summary["rollup"] == "possible_needs_info", "nct_id"])
    u = results[(results["outcome"] == "unknown") & results["nct_id"].isin(open_trials)]
    idx = {(x["nct_id"], x["line_no"], x["rule_index"]): x for x in rules}
    need = defaultdict(set)
    for x in u.to_dict("records"):
        rule = idx.get((x["nct_id"], x["line_no"], x["rule_index"]), {})
        f = rule.get("field", x["field"])
        if f == "lab_range":
            label = f"Lab result: {rule.get('item') or 'unnamed lab'}"
        elif f == "pregnancy":
            label = "Pregnancy status"
        elif f == "medication_within":
            label = f"Medication history: {rule.get('value_text') or ''}"
        elif f == "procedure_within":
            label = f"Procedure history: {rule.get('value_text') or ''}"
        elif f in ("condition_present", "condition_absent"):
            label = f"Condition (not yet mapped to codes): {rule.get('value_text') or ''}"
        else:
            label = f"{f}"
        need[label.strip()].add(x["nct_id"])
    rows = [{"information to collect": k, "trials it would resolve": len(v)} for k, v in need.items()]
    return (pd.DataFrame(rows, columns=["information to collect", "trials it would resolve"])
            .sort_values(["trials it would resolve", "information to collect"], ascending=[False, True],
                         ignore_index=True))


# ---------- inside a trial ----------

def category_label(c):
    if c == "rule":
        return "Rule: used in matching"
    if c == "low_confidence":
        return "Rule, low confidence: held for human review"
    if c == "not_a_criterion":
        return "Not a criterion (heading or blank)"
    if c.startswith("decline:"):
        return "Declined by the model: " + c.split(":", 1)[1]
    if c.startswith("schema_refused:"):
        return "Refused by the contract: " + c.split(":", 1)[1]
    return "Triaged, not sent to matching: " + c


def trial_lines(criteria, coverage_rows, rules, nct_id):
    """Every criteria line of a trial with what happened to it and the rules it became."""
    cat = {int(r["line_no"]): r["category"] for r in coverage_rows if r["nct_id"] == nct_id}
    by_line = defaultdict(list)
    for r in rules:
        if r["nct_id"] == nct_id:
            by_line[int(r["line_no"])].append(format_rule(r))
    c = criteria[criteria["nct_id"] == nct_id].sort_values("line_no")
    rows = [{"line": int(x["line_no"]), "section": x["section"], "criterion": x["clean_text"] or x["raw_text"],
             "what happened": category_label(cat.get(int(x["line_no"]), "not_recorded")),
             "rules extracted": "; ".join(by_line.get(int(x["line_no"]), []))}
            for x in c.to_dict("records")]
    return pd.DataFrame(rows)


def line_breakdown(coverage_rows, nct_id):
    from collections import Counter
    k = Counter(category_label(r["category"]).split(":")[0] for r in coverage_rows if r["nct_id"] == nct_id)
    return pd.DataFrame(sorted(k.items(), key=lambda t: -t[1]), columns=["what happened", "lines"])


# ---------- evidence ----------

def evidence(reports):
    reports = Path(reports)
    man = read_json(reports / "manifest.json")
    rec = read_json(reports / "reconcile.json")
    aud = read_json(reports / "audit_flatten.json")
    ext = read_json(reports / "extract_stats.json")
    rows = [
        ("Studies downloaded", f"{man['studies_total']:,}", "reports/manifest.json"),
        ("Bytes on disk", f"{man['bytes_total']:,}", "reports/manifest.json"),
        ("Download reconciled against two source counts",
         f"{sum(c['pass'] for c in rec['checks'])} of {len(rec['checks'])} checks pass", "reports/reconcile.json"),
        ("Flattened tables audited", f"{sum(c['pass'] for c in aud['checks'])} of {len(aud['checks'])} checks pass",
         "reports/audit_flatten.json"),
        ("Criteria lines in sample accounted for", f"{ext['lines_accounted']:,} of {ext['lines_in']:,}",
         "reports/extract_stats.json"),
    ]
    ag = reports / "agreement.csv"
    if ag.exists():
        a = pd.read_csv(ag)
        comp = a[a["outcome"].isin(["agree", "boundary", "disagree", "llm_only"])]
        rows.append(("LLM age/sex rules agree with registry fields",
                     f"{(comp['outcome'] == 'agree').sum()} of {len(comp)} comparable rows", "reports/agreement.csv"))
    sc = reports / "spot_check_matching.md"
    if sc.exists():
        line = next((l for l in sc.read_text().splitlines() if "Exclusions correct:" in l), "")
        rows.append(("Hand spot-check of excluded pairs", line.replace("*", "").split(". A pair")[0].strip(),
                     "reports/spot_check_matching.md"))
    return pd.DataFrame(rows, columns=["what was checked", "result", "source"])
