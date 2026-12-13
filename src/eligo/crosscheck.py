"""Part 4, step 5: crosscheck the LLM's age and sex rules against the registry fields.

For every trial that extract processed, compares the rules in rules.parquet (line_category
rule and low_confidence, both shown) with min_age_years, max_age_years, max_age_unbounded
and sex from trials.parquet. One outcome per trial and field (age_min, age_max, sex):

    agree              the LLM produced a bound and it matches the registry exactly
    boundary           strictness differs at the same value ("over 75" vs 75), or the values are
                       one unit apart in the equivalent direction ("> 17 years" vs 18); not a conflict
    disagree           any other difference; also max_age_unbounded plus an LLM upper bound,
                       and registry sex ALL plus any LLM sex rule
    structured_only    the registry has a limit and the LLM has no rule; not a conflict
    llm_only           the LLM has a bound and the registry has no limit on that side
    both_unrestricted  the registry has no limit and the LLM has no rule; not agree, and
                       outside the agreement rate

Polarity: an inclusion gte/gt is a lower bound and lte/lt an upper bound; exclusion flips
them (exclusion "age < 18" means a lower bound of 18, inclusive). Several bounds on one
side are ANDed, so the tightest one is compared and every contributing line is listed.
Registry minimumAge and maximumAge are inclusive.

Writes reports/agreement.csv (one row per trial and field) and reports/agreement.md
(counts, the agreement rate over rows where the LLM produced a rule, then every
disagree and boundary).

Usage (from the repo root):
    python src/eligo/crosscheck.py --fixture
    python src/eligo/crosscheck.py            # real snapshot: the trials extract processed
    python src/eligo/crosscheck.py --scope wide   # wide sample: reports/coverage_wide.csv, data/rules_wide;
                                                  # writes reports/agreement_wide.csv and agreement_wide.md
"""

import csv
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.contract import AGE_UNIT_KEY  # noqa: E402
from eligo.flatten import AGE_UNITS  # noqa: E402

INCLUDED_CATEGORIES = ("rule", "low_confidence")
FIELDS = ("age_min", "age_max", "sex")
OUTCOMES = ("agree", "boundary", "disagree", "llm_only", "structured_only", "both_unrestricted")
RATE_OUTCOMES = ("agree", "boundary", "disagree", "llm_only")   # rows where the LLM produced a rule
EPS = 1e-3   # value_years is rounded to 4 decimals

# (section, op) -> (side, inclusive). Exclusion flips the side and the strictness.
AGE_BOUND = {
    ("inclusion", "gte"): ("lower", True), ("inclusion", "gt"): ("lower", False),
    ("inclusion", "lte"): ("upper", True), ("inclusion", "lt"): ("upper", False),
    ("exclusion", "lt"): ("lower", True), ("exclusion", "lte"): ("lower", False),
    ("exclusion", "gt"): ("upper", True), ("exclusion", "gte"): ("upper", False),
}
# (section, value) -> the sex the trial accepts
SEX_RULE = {("inclusion", "female"): "FEMALE", ("inclusion", "male"): "MALE",
            ("exclusion", "female"): "MALE", ("exclusion", "male"): "FEMALE"}
OP_TEXT = {("lower", True): ">=", ("lower", False): ">", ("upper", True): "<=", ("upper", False): "<"}


@dataclass
class Bound:
    side: str
    value_years: float
    inclusive: bool
    unit_years: float
    rules: list = field(default_factory=list)   # every rule on this side, not only the tightest

    def text(self):
        return f"{OP_TEXT[(self.side, self.inclusive)]} {self.value_years:g} years"


def _unit_years(rule):
    return AGE_UNITS[AGE_UNIT_KEY[rule["unit"]]]


def age_bounds(rules):
    """Age rules of one trial -> ({'lower': Bound|None, 'upper': Bound|None}, unused rules)."""
    found, unused = {"lower": [], "upper": []}, []
    for r in rules:
        if r["field"] != "age":
            continue
        if r["op"] == "eq" and r["section"] == "inclusion":
            found["lower"].append((r, True))
            found["upper"].append((r, True))
        elif (r["section"], r["op"]) in AGE_BOUND:
            side, inclusive = AGE_BOUND[(r["section"], r["op"])]
            found[side].append((r, inclusive))
        else:
            unused.append(r)   # exclusion eq: a hole, not a bound
    out = {}
    for side, cands in found.items():
        if not cands:
            out[side] = None
            continue
        # tightest: highest lower / lowest upper; at equal value a strict bound is tighter
        sign = 1 if side == "lower" else -1
        r, inclusive = max(cands, key=lambda c: (sign * c[0]["value_years"], not c[1]))
        out[side] = Bound(side, r["value_years"], inclusive, _unit_years(r), [c[0] for c in cands])
    return out, unused


def compare_age(side, bound, trial):
    """Outcome for age_min (side lower) or age_max (side upper)."""
    if side == "lower":
        reg = trial["min_age_years"]
    else:
        reg = None if trial["max_age_unbounded"] else trial["max_age_years"]
    if bound is None:
        return "both_unrestricted" if reg is None else "structured_only"
    if reg is None:
        return "disagree" if side == "upper" and trial["max_age_unbounded"] else "llm_only"
    v = bound.value_years
    if abs(v - reg) < EPS:
        return "agree" if bound.inclusive else "boundary"
    step = bound.unit_years if side == "lower" else -bound.unit_years
    if not bound.inclusive and abs(v + step - reg) < EPS:
        return "boundary"
    return "disagree"


def sex_from_rules(rules):
    return [r for r in rules if r["field"] == "sex"]


def compare_sex(sex_rules, registry_sex):
    implied = {SEX_RULE.get((r["section"], r["value_text"])) for r in sex_rules}
    if not sex_rules:
        return "both_unrestricted" if registry_sex in (None, "ALL") else "structured_only"
    if registry_sex is None:
        return "llm_only"
    if registry_sex == "ALL" or len(implied) != 1 or None in implied:
        return "disagree"
    return "agree" if implied == {registry_sex} else "disagree"


def _join(rules, key):
    return " | ".join(str(r[key]) for r in sorted(rules, key=lambda r: (r["line_no"], r["rule_index"])))


def _row(trial, fld, outcome, registry_value, registry_raw, rules, llm_bound="", llm_value=None):
    return {"nct_id": trial["nct_id"], "field": fld, "outcome": outcome,
            "registry_value": registry_value, "registry_raw": registry_raw or "",
            "llm_bound": llm_bound, "llm_value_years": "" if llm_value is None else llm_value,
            "line_nos": _join(rules, "line_no"), "source_spans": _join(rules, "source_span"),
            "line_categories": _join(rules, "line_category")}


def crosscheck(trials, rules):
    """trials: trial rows in scope; rules: rule rows. Returns (rows, unused exclusion-eq rules)."""
    rules = [r for r in rules if r["line_category"] in INCLUDED_CATEGORIES and r["field"] in ("age", "sex")]
    by_trial = {}
    for r in rules:
        by_trial.setdefault(r["nct_id"], []).append(r)
    rows, unused_all = [], []
    for t in sorted(trials, key=lambda t: t["nct_id"]):
        mine = by_trial.get(t["nct_id"], [])
        bounds, unused = age_bounds(mine)
        unused_all += unused
        for fld, side in (("age_min", "lower"), ("age_max", "upper")):
            b = bounds[side]
            if side == "lower":
                reg_value = "none" if t["min_age_years"] is None else f"{t['min_age_years']:g} years"
                reg_raw = t["min_age_raw"]
            else:
                reg_value = ("unbounded" if t["max_age_unbounded"] else
                             "none" if t["max_age_years"] is None else f"{t['max_age_years']:g} years")
                reg_raw = t["max_age_raw"]
            rows.append(_row(t, fld, compare_age(side, b, t), reg_value, reg_raw, b.rules if b else [],
                             b.text() if b else "", b.value_years if b else None))
        sx = sex_from_rules(mine)
        llm_sex = " | ".join(sorted({SEX_RULE.get((r["section"], r["value_text"])) or "?" for r in sx}))
        rows.append(_row(t, "sex", compare_sex(sx, t["sex"]), t["sex"] or "none", t["sex"], sx, llm_sex))
    return rows, unused_all


def summarize(rows):
    counts = {f: Counter(r["outcome"] for r in rows if r["field"] == f) for f in FIELDS}
    counts["all"] = Counter(r["outcome"] for r in rows)
    rates = {}
    for f, c in counts.items():
        den = sum(c[o] for o in RATE_OUTCOMES)
        rates[f] = {"agree": c["agree"], "llm_rule_rows": den, "rate": round(c["agree"] / den, 4) if den else None}
    return counts, rates


def render_md(rows, unused, counts, rates, meta):
    md = [f"# Crosscheck: LLM age and sex rules vs registry fields (snapshot {meta['snapshot_id']})", "",
          f"Scope: {meta['trials']} trials ({meta['scope']}); prompt {meta['prompt_version']}; "
          f"line categories included: {', '.join(INCLUDED_CATEGORIES)}. Measured by src/eligo/crosscheck.py.",
          "",
          "Agreement rate = agree / (agree + boundary + disagree + llm_only): only rows where the LLM produced "
          "a rule. structured_only and both_unrestricted are not conflicts and are outside the rate.", "",
          "| field | " + " | ".join(OUTCOMES) + " | agreement rate |",
          "|---|" + "---|" * (len(OUTCOMES) + 1)]
    for f in (*FIELDS, "all"):
        r = rates[f]
        rate = f"{r['agree']}/{r['llm_rule_rows']} = {r['rate']:.3f}" if r["rate"] is not None else "n/a"
        md.append(f"| {f} | " + " | ".join(str(counts[f][o]) for o in OUTCOMES) + f" | {rate} |")
    for outcome in ("disagree", "boundary"):
        md += ["", f"## {outcome}", ""]
        hits = [r for r in rows if r["outcome"] == outcome]
        if not hits:
            md.append("None.")
            continue
        md += ["| nct_id | field | registry | LLM | line_no | source_span | line_category |", "|---|---|---|---|---|---|---|"]
        for r in hits:
            span = r["source_spans"].replace("|", "/")
            md.append(f"| {r['nct_id']} | {r['field']} | {r['registry_value']} | {r['llm_bound']} | "
                      f"{r['line_nos']} | {span} | {r['line_categories']} |")
    if unused:
        md += ["", "## Unused exclusion eq age rules (a hole, not a bound; not compared)", ""]
        md += [f"- {r['nct_id']} line {r['line_no']}: {r['source_span']}" for r in unused]
    return "\n".join(md) + "\n"


def _query(sql):
    import duckdb
    cur = duckdb.connect().execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def main():
    def add_args(ap):
        ap.add_argument("--scope", choices=("sample", "wide"), default="sample",
                        help="sample: reports/coverage.csv (default); wide: reports/coverage_wide.csv")

    args = parse_args(add_args)
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    wide = args.scope == "wide"
    if wide and fixture:
        sys.exit("--scope wide runs on the real snapshot only")
    suffix = "_wide" if wide else ""
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snapshot_id
    rules_root = f"{params['data']['fixture_dir']}/out/rules" if fixture else params["paths"]["rules"] + suffix
    rules_file = REPO_ROOT / rules_root / snapshot_id / "rules.parquet"

    with open(reports / f"coverage{suffix}.csv", newline="", encoding="utf-8") as f:
        scope = sorted({r["nct_id"] for r in csv.DictReader(f)})
    in_scope = set(scope)   # built once: the wide sample has about 10,000 trials
    trials = [t for t in _query(
        "SELECT nct_id, sex, min_age_raw, max_age_raw, min_age_years, max_age_years, max_age_unbounded "
        f"FROM read_parquet('{flat / 'trials.parquet'}')") if t["nct_id"] in in_scope]
    rules = _query(f"SELECT * FROM read_parquet('{rules_file}')")
    rows, unused = crosscheck(trials, rules)
    counts, rates = summarize(rows)

    with open(reports / f"agreement{suffix}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["nct_id", "field", "outcome", "registry_value", "registry_raw",
                                          "llm_bound", "llm_value_years", "line_nos", "source_spans",
                                          "line_categories"],
                           lineterminator="\n")   # LF: Git stores LF, and dvc.lock must hash the same bytes
        w.writeheader()
        w.writerows(rows)
    meta = {"snapshot_id": snapshot_id, "trials": len(trials),
            "scope": "fixture" if fixture else f"reports/sample{suffix}.json",
            "prompt_version": params["llm"]["prompt_version"]}
    (reports / f"agreement{suffix}.md").write_text(render_md(rows, unused, counts, rates, meta), encoding="utf-8")
    print(json.dumps({f: dict(counts[f]) for f in FIELDS} | {"rates": rates}, indent=2))


if __name__ == "__main__":
    main()
