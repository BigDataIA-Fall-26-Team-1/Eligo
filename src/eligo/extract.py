"""Part 4, step 3: route every criteria line and extract rules from the patient lines.

Every line of criteria_lines gets exactly one category, in this order (no LLM call
unless a line reaches the last step):

    1. kind blank                                  -> not_a_criterion
    2. section_qualifier none_declared             -> none_declared (zero rules is correct)
    3. kind heading                                -> not_a_criterion
    4. section none (the trial has no heading)     -> no_section_heading (never guess)
    5. qualifier names a non-patient group         -> non_patient_population
       qualifier not null and not patient-like     -> cohort_specific (conservative)
    6. nested inclusion line whose parent signals
       a disjunction ("at least one of ...")       -> inclusion_disjunction (an OR-group: matching
                                                      would wrongly require every item)
    7. LLMClient.extract, then contract.validate_output:
       cache miss in replay                        -> not_recorded
       Refused                                     -> schema_refused:<code>
       Accepted decline                            -> decline:<reason>
       Accepted rules, any below the threshold     -> low_confidence
       Accepted rules                              -> rule

Writes rules.parquet (one row per rule; rules from low_confidence lines are kept and
marked by line_category, and matching uses line_category 'rule' only),
reports/coverage.csv (one row per line) and reports/extract_stats.json (with --scope wide:
reports/coverage_wide.csv and reports/extract_stats_wide.json; with --scope chia: the same with _chia).
Exits non-zero if lines in != lines accounted for.

Usage (from the repo root):
    python src/eligo/extract.py --fixture            # every fixture trial, replay
    python src/eligo/extract.py --fixture --record   # record cache misses (needs ANTHROPIC_API_KEY)
    python src/eligo/extract.py                      # real snapshot: the trials in reports/sample.json
    python src/eligo/extract.py --scope wide         # the trials in reports/sample_wide.json, replayed
                                                     # from batch.cache_dir (recorded by batch_record.py)
    python src/eligo/extract.py --scope chia         # the Chia trials in reports/sample_chia.json, replayed
                                                     # from batch.chia_cache_dir (batch_record.py --scope chia)
"""

import csv
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.contract import Refused, validate_output  # noqa: E402
from eligo.llm_client import CacheMissError, LLMClient  # noqa: E402

# Heading qualifiers that still describe the patient population. The non-key entries are
# the patient-like qualifiers among the 15 most frequent in the real snapshot
# (reports/audit_flatten.json, eda.heading_qualifiers_top). A null qualifier is patient too.
PATIENT_QUALIFIERS = frozenset({
    "patient", "non-inclusion", "key", "main", "general", "major", "other", "clinical",
    "for patients", "for all participants", "for all patients",
})
# Whole words (singular or plural) that mark a qualifier as a non-patient group.
# Checked before PATIENT_QUALIFIERS, so "non-inclusion caregiver" is non-patient.
NON_PATIENT_KEYWORDS = (
    "caregiver", "carer", "donor", "healthy", "volunteer", "control", "partner",
    "parent", "spouse", "family", "relative", "sibling",
)
NON_PATIENT_RE = re.compile(r"\b(?:" + "|".join(NON_PATIENT_KEYWORDS) + r")s?\b")
# Phrases in a parent line that make its nested items alternatives (an OR-group).
# Only inclusion is routed away: under exclusion each item excludes on its own.
# Over-captures "without any of the following" (required absences): conservative, those
# items go to triage instead of the LLM.
DISJUNCTION_MARKERS = (
    "at least one of", "at least 1 of", "any of", "any one of", "one or more of",
    "one of the following", "either",
)
DISJUNCTION_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(m).replace(r"\ ", r"\s+") for m in DISJUNCTION_MARKERS) + r")\b",
    re.IGNORECASE)


def qualifier_group(qualifier):
    """'patient', 'non_patient' or 'cohort' for a section_qualifier (None is patient)."""
    if qualifier is None:
        return "patient"
    q = qualifier.strip().lower()
    if NON_PATIENT_RE.search(q):
        return "non_patient"
    return "patient" if q in PATIENT_QUALIFIERS else "cohort"


@dataclass(frozen=True)
class Routed:
    category: str
    detail: str = ""
    cache_key: str = ""
    rules: tuple = ()
    usage: dict | None = None


def route_line(row, parent_text, client, threshold):
    """One criteria_lines row -> Routed. Only step 7 calls the client."""
    if row["kind"] == "blank":
        return Routed("not_a_criterion")
    if row["section_qualifier"] == "none_declared":
        return Routed("none_declared")
    if row["kind"] == "heading":
        return Routed("not_a_criterion")
    if row["section"] == "none":
        return Routed("no_section_heading")
    group = qualifier_group(row["section_qualifier"])
    if group == "non_patient":
        return Routed("non_patient_population")
    if group == "cohort":
        return Routed("cohort_specific")
    if row["depth"] == 1 and parent_text and row["section"] == "inclusion":
        marker = DISJUNCTION_RE.search(parent_text)
        if marker:
            return Routed("inclusion_disjunction", marker.group(0).lower())

    text = row["clean_text"]
    try:
        result = client.extract(text, parent_text)
    except CacheMissError:
        return Routed("not_recorded", cache_key=client.key_for(text, parent_text))
    usage = (result.entry or {}).get("usage")
    outcome = validate_output(result.raw_json, text)
    if isinstance(outcome, Refused):
        return Routed(f"schema_refused:{outcome.code}", outcome.detail, result.key, usage=usage)
    if outcome.decline is not None:
        return Routed(f"decline:{outcome.decline.reason}", outcome.decline.source_span, result.key,
                      usage=usage)
    low = any(r.confidence < threshold for r in outcome.rules)
    return Routed("low_confidence" if low else "rule", "", result.key, outcome.rules, usage)


def _rule_row(line, index, rule, category, client, key):
    v = rule.value
    is_num = isinstance(v, (int, float)) and not isinstance(v, bool)
    return {
        "nct_id": line["nct_id"], "line_no": line["line_no"], "section": line["section"],
        "section_qualifier": line["section_qualifier"], "rule_index": index,
        "field": rule.field, "op": rule.op,
        "value_number": float(v) if is_num else None, "value_text": v if isinstance(v, str) else None,
        "unit": rule.unit, "item": rule.item, "window": rule.window, "source_span": rule.source_span,
        "confidence": rule.confidence, "value_years": rule.value_years, "line_category": category,
        "prompt_version": client.prompt_version, "model_id": client.model_id, "cache_key": key,
    }


def balance(lines, coverage):
    """True only if every (nct_id, line_no) in lines appears exactly once in coverage."""
    keys_in = [(r["nct_id"], r["line_no"]) for r in lines]
    keys_cov = [(c["nct_id"], c["line_no"]) for c in coverage]
    return (len(keys_cov) == len(set(keys_cov)) and len(keys_in) == len(set(keys_in))
            and set(keys_cov) == set(keys_in))


def run_extraction(lines, client, threshold):
    """Route every line. Returns (coverage rows, rule rows, stats)."""
    lines = sorted(lines, key=lambda r: (r["nct_id"], r["line_no"]))
    text_of = {(r["nct_id"], r["line_no"]): r["clean_text"] for r in lines}
    coverage, rules, usage_by_key, not_recorded = [], [], {}, []
    for line in lines:
        parent = None
        if line["depth"] == 1 and line["parent_line_no"] is not None:
            parent = text_of.get((line["nct_id"], line["parent_line_no"]))
        routed = route_line(line, parent, client, threshold)
        coverage.append({"nct_id": line["nct_id"], "line_no": line["line_no"], "category": routed.category,
                         "detail": routed.detail, "cache_key": routed.cache_key})
        for i, rule in enumerate(routed.rules):
            rules.append(_rule_row(line, i, rule, routed.category, client, routed.cache_key))
        if routed.usage is not None:
            usage_by_key[routed.cache_key] = routed.usage
        if routed.category == "not_recorded":
            not_recorded.append(routed.cache_key)

    categories = Counter(c["category"] for c in coverage)
    unique_missing = sorted(set(not_recorded))
    stats = {
        "trials_in": len({r["nct_id"] for r in lines}),
        "lines_in": len(lines),
        "lines_accounted": sum(categories.values()),
        "balanced": balance(lines, coverage),
        "categories": dict(sorted(categories.items())),
        "llm_lines": sum(n for c, n in categories.items() if c in ("rule", "low_confidence", "not_recorded")
                         or c.startswith(("decline:", "schema_refused:"))),
        "rules_written": len(rules),
        "unique_cache_keys_used": len(usage_by_key),
        "not_recorded_unique_keys": len(unique_missing),
        "not_recorded_keys_first_50": unique_missing[:50],
        "tokens": {  # summed once per unique cache key: the actual spend for these responses
            "input_tokens": sum(u.get("input_tokens", 0) for u in usage_by_key.values()),
            "output_tokens": sum(u.get("output_tokens", 0) for u in usage_by_key.values()),
        },
    }
    return coverage, rules, stats


def rules_schema():
    import pyarrow as pa
    s, i, f = pa.string(), pa.int32(), pa.float64()
    return pa.schema([("nct_id", s), ("line_no", i), ("section", s), ("section_qualifier", s),
                      ("rule_index", i), ("field", s), ("op", s), ("value_number", f), ("value_text", s),
                      ("unit", s), ("item", s), ("window", f), ("source_span", s), ("confidence", f),
                      ("value_years", f), ("line_category", s), ("prompt_version", s), ("model_id", s),
                      ("cache_key", s)])


def load_lines(flat, fixture, nct_ids):
    import duckdb
    sql = ("SELECT nct_id, line_no, section, section_qualifier, kind, depth, parent_line_no, clean_text "
           f"FROM read_parquet('{flat / 'criteria_lines.parquet'}')")
    con = duckdb.connect()
    if fixture:
        cur = con.execute(sql)
    else:
        cur = con.execute(sql + " WHERE nct_id IN (SELECT unnest(?::VARCHAR[]))", [list(nct_ids)])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def sample_nct_ids(reports, name="sample.json"):
    """The real run's trials: nct_ids from reports/sample.json (sample stage), reports/sample_wide.json
    (sample_wide stage) or reports/sample_chia.json (sample_chia.py, which needs the local Chia download)."""
    path = Path(reports) / name
    if not path.exists():
        if name == "sample_chia.json":
            sys.exit(f"{path} not found: run python src/eligo/sample_chia.py first (needs the local Chia download)")
        stage = "sample_wide" if name == "sample_wide.json" else "sample"
        sys.exit(f"{path} not found: run the {stage} stage first (python src/eligo/{stage}.py)")
    return list(json.loads(path.read_text())["nct_ids"])


def scope_settings(params, scope):
    """-> (sample file, output suffix, cache dir) for --scope sample, wide or chia."""
    if scope == "wide":
        return "sample_wide.json", "_wide", params["batch"]["cache_dir"]
    if scope == "chia":
        return "sample_chia.json", "_chia", params["batch"]["chia_cache_dir"]
    return "sample.json", "", params["llm"]["cache_dir"]


def main():
    import pyarrow as pa
    import pyarrow.parquet as pq

    def add_args(ap):
        ap.add_argument("--record", action="store_true",
                        help="call the API on cache misses and record them (needs ANTHROPIC_API_KEY in .env)")
        ap.add_argument("--scope", choices=("sample", "wide", "chia"), default="sample",
                        help="sample: reports/sample.json (default); wide: reports/sample_wide.json; "
                             "chia: reports/sample_chia.json")

    args = parse_args(add_args)
    params = load_params(fixture=args.fixture)
    fixture = params["data"]["use_fixture"]
    batch_scope = args.scope in ("wide", "chia")
    if batch_scope and fixture:
        sys.exit(f"--scope {args.scope} runs on the real snapshot only")
    if batch_scope and args.record:
        hint = "" if args.scope == "wide" else " --scope chia"
        sys.exit(f"--scope {args.scope} records through the Batches API: use src/eligo/batch_record.py{hint}")
    sample_file, suffix, cache_dir = scope_settings(params, args.scope)
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snapshot_id
    # The fixture path is resolved here, not in config.py: config.py is a dependency of every stage,
    # acquire included, and editing it would make `dvc repro` re-download the snapshot.
    rules_root = f"{params['data']['fixture_dir']}/out/rules" if fixture else params["paths"]["rules"] + suffix
    out = REPO_ROOT / rules_root / snapshot_id
    out.mkdir(parents=True, exist_ok=True)

    threshold = float(params["review"]["confidence_threshold"])
    llm = dict(params["llm"], cache_dir=cache_dir) if batch_scope else params["llm"]
    client = LLMClient(llm, mode="record" if args.record else None)
    lines = load_lines(flat, fixture, [] if fixture else sample_nct_ids(reports, sample_file))
    coverage, rules, stats = run_extraction(lines, client, threshold)

    pq.write_table(pa.Table.from_pylist(rules, schema=rules_schema()), out / "rules.parquet")
    with open(reports / f"coverage{suffix}.csv", "w", newline="", encoding="utf-8") as f:
        # LF, not the csv default CRLF: Git stores LF, and dvc.lock must hash the same bytes
        w = csv.DictWriter(f, fieldnames=["nct_id", "line_no", "category", "detail", "cache_key"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(coverage)
    scope = "fixture" if fixture else sample_file
    stats = {"snapshot_id": snapshot_id, "mode": client.mode, "scope": scope,
             "prompt_version": client.prompt_version, "model_id": client.model_id,
             "confidence_threshold": threshold, "confidence_threshold_label": "starting value, not tuned",
             **stats}
    (reports / f"extract_stats{suffix}.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(json.dumps({k: stats[k] for k in ("lines_in", "lines_accounted", "balanced", "categories",
                                            "rules_written", "tokens")}, indent=2))
    if not stats["balanced"]:
        sys.exit(f"lines in ({stats['lines_in']}) != lines accounted for ({stats['lines_accounted']}), "
                 f"or a line was counted twice; see reports/coverage{suffix}.csv")


if __name__ == "__main__":
    main()
