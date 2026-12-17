"""Part 10: Chia external comparison, as fixed in docs/evaluation_plan.md section 6.

Chia: Kury F. et al. 2020, Chia, an annotated corpus of clinical trial eligibility criteria (Scientific Data).
Licence CC BY 4.0 (publisher-reported). The download lives in data/external/chia/ (git-ignored, never committed);
this script reads the without_scope variant: brat standoff, NCTxxxxxxxx_inc.txt/.ann and _exc.txt/.ann per trial.
Files are read with newline="" because the character offsets count the "\\r" of CRLF files.

Sample (section 6): Chia trials in our snapshot and in the wide sample, or, once the section 6 fallback is
recorded (reports/sample_chia.json, data/rules_chia and reports/coverage_chia.csv all present), the Chia trials in
reports/sample_chia.json with the chia rules and coverage. The report names the sample used. Within the sample's
trials, Chia lines whose text equals
one of our clean_text lines of the same trial after lowercasing and collapsing whitespace. Counts are reported at
every step. If fewer than 200 lines align, the report says so and stops: the plan's fallback (extracting the Chia
trials) needs the user's cost approval first. This script makes no LLM call and records nothing.

Field map (section 6) in brat terms; a concept is Arg1 of the relation:
    age                 Person that has Has_value to a Value
    sex                 Person whose text has a sex or gender word
    pregnancy           Condition or Observation whose text contains "pregnan" (not also a condition field)
    condition_absent    Condition that has Has_negation to a Negation
    condition_present   any other Condition
    lab_range           Measurement that has Has_value to a Value
    medication_within   Drug that has Has_temporal to a Temporal
    procedure_within    Procedure that has Has_temporal to a Temporal
Each concept belongs to the line where its first span starts. Metrics are field presence only, per (aligned line,
field): precision = both / Eligo, recall = both / Chia, where Eligo has a field when data/rules_wide holds a
rule-category rule of that field on the same nct_id and line_no. No target. A second table repeats the metrics on
the aligned lines whose Eligo coverage category is rule (a breakdown; the all-lines table is the main result).

Usage:
    python src/eligo/eval_chia.py            # real Chia download and snapshot; writes reports/eval_chia.md
    python src/eligo/eval_chia.py --fixture  # constructed fixture in tests/fixtures/chia/
"""

import bisect
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.contract import CATALOG  # noqa: E402
from eligo.eval_golden import InputError, fmt, rel  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "chia"
CHIA_DIR = REPO_ROOT / "data" / "external" / "chia"
VARIANT = "without_scope"
MIN_ALIGNED = 200
FIXTURE_MIN_ALIGNED = 3
FIELDS = tuple(CATALOG)
SECTION = {"inc": "inclusion", "exc": "exclusion"}
SEX_RE = re.compile(r"\b(males?|females?|man|men|woman|women|boys?|girls?|sex|sexes|gender)\b")
PREGNANCY = "pregnan"
CITATION = ("Kury F. et al. 2020, Chia, an annotated corpus of clinical trial eligibility criteria (Scientific Data), "
            "as cited in docs/evaluation_plan.md section 6")
FIELD_MAP = [
    ("age", "Person that is Arg1 of Has_value to a Value"),
    ("sex", "Person whose text has a whole word male(s), female(s), man, men, woman, women, boy(s), girl(s), "
            "sex(es) or gender"),
    ("condition_present", "Condition with no Has_negation, whose text does not contain \"pregnan\""),
    ("condition_absent", "Condition that is Arg1 of Has_negation to a Negation, text not containing \"pregnan\""),
    ("pregnancy", "Condition or Observation whose text contains \"pregnan\" (pregnancy only, no condition field)"),
    ("lab_range", "Measurement that is Arg1 of Has_value to a Value"),
    ("medication_within", "Drug that is Arg1 of Has_temporal to a Temporal"),
    ("procedure_within", "Procedure that is Arg1 of Has_temporal to a Temporal"),
]
MAP_RELATIONS = ("Has_value", "Has_temporal", "Has_negation")
USED_PAIRS = {("Person", "Has_value", "Value"), ("Measurement", "Has_value", "Value"),
              ("Drug", "Has_temporal", "Temporal"), ("Procedure", "Has_temporal", "Temporal"),
              ("Condition", "Has_negation", "Negation")}


# ---------- paths

def fixture_paths(root=FIXTURE_DIR):
    root = Path(root)
    return {"chia": root / "brat", "trials": root / "trials.csv", "lines": root / "criteria_lines.csv",
            "wide": root / "sample_wide.json", "rules": root / "rules_wide.csv", "coverage": root / "coverage_wide.csv",
            "chia_sample": root / "sample_chia.json", "chia_rules": root / "rules_chia.csv",
            "chia_coverage": root / "coverage_chia.csv",
            "spend": root / "batch_spend.json", "out_md": root / "out" / "eval_chia.md",
            "min_aligned": FIXTURE_MIN_ALIGNED, "fixture": True}


def real_paths(params):
    reports = REPO_ROOT / params["paths"]["reports"]
    manifest = reports / "manifest.json"
    if not manifest.exists():
        raise InputError(f"missing {rel(manifest)}; run from a checkout with the reports committed")
    snap = json.loads(manifest.read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snap
    return {"chia": CHIA_DIR, "trials": flat / "trials.parquet", "lines": flat / "criteria_lines.parquet",
            "wide": reports / "sample_wide.json", "rules": REPO_ROOT / "data" / "rules_wide" / snap / "rules.parquet",
            "chia_sample": reports / "sample_chia.json",
            "chia_rules": REPO_ROOT / "data" / "rules_chia" / snap / "rules.parquet",
            "chia_coverage": reports / "coverage_chia.csv",
            "coverage": reports / "coverage_wide.csv", "spend": reports / "batch_spend.json",
            "out_md": reports / "eval_chia.md", "min_aligned": MIN_ALIGNED, "fixture": False}


def choose_sample(paths):
    """The chia sample when its three files exist (the recorded fallback), else the wide sample.
    -> {'name', 'sample', 'rules', 'coverage', 'note'}."""
    chia = [paths.get(k) for k in ("chia_sample", "chia_rules", "chia_coverage")]
    if all(p is not None and Path(p).exists() for p in chia):
        return {"name": "chia", "sample": chia[0], "rules": chia[1], "coverage": chia[2],
                "note": "the recorded section 6 fallback: every Chia trial in the snapshot"}
    note = "the section 6 sample"
    if chia[0] is not None and Path(chia[0]).exists():
        absent = ", ".join(f"`{rel(p)}`" for p in chia[1:] if not Path(p).exists())
        note += (f". `{rel(chia[0])}` exists, but these do not exist yet: {absent}. So the Chia fallback is not "
                 "used (record it with batch_record.py --scope chia, then replay extract.py --scope chia)")
    return {"name": "wide", "sample": paths["wide"], "rules": paths["rules"], "coverage": paths["coverage"],
            "note": note}


def require_inputs(paths):
    d = Path(paths["chia"]) / VARIANT
    if not d.is_dir() or not any(d.glob("*.ann")):
        raise InputError(f"Chia not found: {rel(d)} (unzip chia_without_scope.zip there; it is git-ignored and "
                         "never committed)")
    s = choose_sample(paths)
    for p in (paths["trials"], paths["lines"], s["rules"]):
        if not Path(p).exists():
            raise InputError(f"missing {rel(p)} (run `dvc pull data/flat data/rules_wide`)")
    for p in (s["sample"], s["coverage"]):
        if not Path(p).exists():
            raise InputError(f"missing {rel(p)}")
    return s


# ---------- brat parsing

def split_lines(raw):
    """Text -> [(start offset, text without a trailing CR)] per line split on LF."""
    out, pos = [], 0
    for part in raw.split("\n"):
        out.append((pos, part[:-1] if part.endswith("\r") else part))
        pos += len(part) + 1
    return out


def parse_ann(text):
    """brat .ann -> (entities {id: dict}, relations [(type, arg1, arg2)], line type Counter, '*' type Counter)."""
    ents, rels, kinds, stars = {}, [], Counter(), Counter()
    body = text[:-1] if text.endswith("\n") else text   # the final LF ends a line, it is not a blank line
    for line in (body.split("\n") if body else []):         # an empty .ann file has no lines
        line = line.rstrip("\r")
        if not line.strip():
            kinds["(blank)"] += 1
            continue
        cols = line.split("\t")
        if line[0] == "T" and len(cols) >= 2:
            typ, span = cols[1].split(" ", 1)
            segs = [tuple(int(x) for x in s.split()) for s in span.split(";")]
            ents[cols[0]] = {"type": typ, "segs": segs, "text": cols[2] if len(cols) > 2 else ""}
            kinds["T"] += 1
        elif line[0] == "R" and len(cols) >= 2:
            typ, a1, a2 = cols[1].split()[:3]
            rels.append((typ, a1.split(":", 1)[1], a2.split(":", 1)[1]))
            kinds["R"] += 1
        elif line[0] == "*" and len(cols) >= 2:
            stars[cols[1].split()[0]] += 1
            kinds["*"] += 1
        else:
            kinds[line[0] if line[0] != " " else "(starts with a space)"] += 1
    return ents, rels, kinds, stars


def load_doc(txt_path):
    raw = open(txt_path, encoding="utf-8", newline="").read()   # raw: offsets count the CR of CRLF files
    ann = open(Path(txt_path).with_suffix(".ann"), encoding="utf-8", newline="").read()
    ents, rels, kinds, stars = parse_ann(ann)
    lines = split_lines(raw)
    starts = [s for s, _ in lines]
    mismatch = cross = disc = 0
    for e in ents.values():
        a, b = e["segs"][0][0], e["segs"][-1][1]
        e["line"] = bisect.bisect_right(starts, a) - 1
        if " ".join(raw[x:y] for x, y in e["segs"]) != e["text"]:
            mismatch += 1
        if "\n" in raw[a:b]:
            cross += 1
        disc += len(e["segs"]) > 1
    return {"lines": [t for _, t in lines], "ents": ents, "rels": rels, "kinds": kinds, "stars": stars,
            "mismatch": mismatch, "cross": cross, "disc": disc, "empty_ann": not ann.strip()}


def entity_fields(ents, rels):
    """-> {entity id: set of Eligo fields} under the section 6 field map (only mapped entities appear)."""
    def linked(rtype, target):
        return {a for r, a, b in rels if r == rtype and a in ents and ents.get(b, {}).get("type") == target}
    has_value, has_temporal, negated = linked("Has_value", "Value"), linked("Has_temporal", "Temporal"), \
        linked("Has_negation", "Negation")
    out = {}
    for eid, e in ents.items():
        t, text, f = e["type"], e["text"].lower(), set()
        if t == "Person":
            if eid in has_value:
                f.add("age")
            if SEX_RE.search(text):
                f.add("sex")
        elif t in ("Condition", "Observation") and PREGNANCY in text:
            f.add("pregnancy")
        elif t == "Condition":
            f.add("condition_absent" if eid in negated else "condition_present")
        elif t == "Measurement" and eid in has_value:
            f.add("lab_range")
        elif t == "Drug" and eid in has_temporal:
            f.add("medication_within")
        elif t == "Procedure" and eid in has_temporal:
            f.add("procedure_within")
        if f:
            out[eid] = f
    return out


def line_fields(doc):
    """-> {line index: set of fields} for one Chia file."""
    out = defaultdict(set)
    for eid, fs in entity_fields(doc["ents"], doc["rels"]).items():
        out[doc["ents"][eid]["line"]] |= fs
    return out


def load_chia(variant_dir):
    """-> {nct_id: {'inc': doc, 'exc': doc}}."""
    docs = defaultdict(dict)
    for txt in sorted(Path(variant_dir).glob("NCT*_*.txt")):
        nct, part = txt.stem.split("_", 1)
        if part in SECTION and txt.with_suffix(".ann").exists():
            docs[nct][part] = load_doc(txt)
    return dict(docs)


def inventory(docs):
    inv = {"files": 0, "empty_ann": 0, "ents": Counter(), "rels": Counter(), "kinds": Counter(), "stars": Counter(),
           "mismatch": 0, "cross": 0, "disc": 0, "fields": Counter(), "unmapped": Counter(), "pregnancy": Counter(),
           "rel_pairs": Counter()}
    for parts in docs.values():
        for doc in parts.values():
            inv["files"] += 1
            inv["empty_ann"] += doc["empty_ann"]
            for k in ("kinds", "stars"):
                inv[k].update(doc[k])
            for k in ("mismatch", "cross", "disc"):
                inv[k] += doc[k]
            ents = doc["ents"]
            inv["ents"].update(e["type"] for e in ents.values())
            inv["rels"].update(r for r, _, _ in doc["rels"])
            for r, a, b in doc["rels"]:
                if r in MAP_RELATIONS and a in ents and b in ents:
                    inv["rel_pairs"][(ents[a]["type"], r, ents[b]["type"])] += 1
            mapped = entity_fields(ents, doc["rels"])
            for eid, e in ents.items():
                if eid in mapped:
                    inv["fields"].update(mapped[eid])
                    if "pregnancy" in mapped[eid]:
                        inv["pregnancy"][(e["type"], e["text"].lower())] += 1
                else:
                    inv["unmapped"][e["type"]] += 1
    return inv


def scope_comparison(chia_root):
    """Counts that show why without_scope fits section 6; None if with_scope is not unzipped."""
    out = {}
    for variant in ("with_scope", VARIANT):
        d = Path(chia_root) / variant
        if not d.is_dir():
            return None
        c = Counter()
        for ann in d.glob("*.ann"):
            ents, rels, kinds, _ = parse_ann(open(ann, encoding="utf-8", newline="").read())
            types = {k: v["type"] for k, v in ents.items()}
            c["Scope entities"] += sum(t == "Scope" for t in types.values())
            for r, a, b in rels:
                ta, tb = types.get(a), types.get(b)
                c["Has_scope relations"] += r == "Has_scope"
                c["Drug Has_temporal Temporal"] += (r, ta, tb) == ("Has_temporal", "Drug", "Temporal")
                c["Procedure Has_temporal Temporal"] += (r, ta, tb) == ("Has_temporal", "Procedure", "Temporal")
                c["Condition Has_negation Negation"] += (r, ta, tb) == ("Has_negation", "Condition", "Negation")
                c["Has_temporal pointing at an Observation"] += (r, tb) == ("Has_temporal", "Observation")
            c["lines other than T, R, * or blank"] += sum(v for k, v in kinds.items() if k not in ("T", "R", "*",
                                                                                                    "(blank)"))
        out[variant] = c
    return out


# ---------- alignment

def norm(s):
    return " ".join((s or "").lower().split())


def strip_end(s):
    return s.rstrip(";.").rstrip()


def align_trial(chia_lines, ours):
    """chia_lines [(part, idx, text)], ours [(line_no, section, clean_text)] ->
    ([(part, idx, line_no, our section)], number of extra matches if a trailing ';' or '.' were ignored)."""
    cand = defaultdict(list)
    for ln, sec, ct in sorted(ours, key=lambda r: r[0]):
        cand[norm(ct)].append((ln, sec))
    loose_keys = {strip_end(k) for k in cand}
    used, out, loose = set(), [], 0
    for part, idx, text in chia_lines:
        n = norm(text)
        if not n:
            continue
        c = cand.get(n)
        if not c:
            loose += strip_end(n) in loose_keys
            continue
        pick = (next((x for x in c if x[0] not in used and x[1] == SECTION[part]), None)
                or next((x for x in c if x[0] not in used), None) or c[0])
        used.add(pick[0])
        out.append((part, idx, pick[0], pick[1]))
    return out, loose


def chia_lines(parts):
    return [(part, i, t) for part in ("inc", "exc") if part in parts
            for i, t in enumerate(parts[part]["lines"]) if t.strip()]


# ---------- data

def _reader(path):
    p = str(path)
    return f"read_csv('{p}', header = true, all_varchar = true)" if p.endswith(".csv") else f"read_parquet('{p}')"


def _ids(ids):
    return ", ".join("'" + i.replace("'", "") + "'" for i in sorted(ids)) or "''"


def query(sql):
    import duckdb
    return duckdb.sql(sql).fetchall()


def per_entry_cost(path):
    """Plan section 6 estimate: estimated_usd / entries_written of the largest recorded batch run."""
    if not Path(path).exists():
        return None, None, None
    runs = json.loads(Path(path).read_text()).get("runs", [])
    if not runs:
        return None, None, None
    big = max(runs, key=lambda r: r.get("entries_written", 0))
    return big["estimated_usd"] / big["entries_written"], big["estimated_usd"], big["entries_written"]


# ---------- run

def run(paths, today=None, min_aligned=None):
    sample = require_inputs(paths)
    min_aligned = paths["min_aligned"] if min_aligned is None else min_aligned
    docs = load_chia(Path(paths["chia"]) / VARIANT)
    inv = inventory(docs)
    chia_ids = set(docs)
    in_snap = {r[0] for r in query(f"SELECT DISTINCT nct_id FROM {_reader(paths['trials'])} "
                                   f"WHERE nct_id IN ({_ids(chia_ids)})")}
    sample_ids = set(json.loads(Path(sample["sample"]).read_text())["nct_ids"])
    in_sample = in_snap & sample_ids
    in_rules = {r[0] for r in query(f"SELECT DISTINCT nct_id FROM {_reader(sample['rules'])} "
                                    f"WHERE nct_id IN ({_ids(chia_ids)})")}
    ours = defaultdict(list)
    for nct, ln, sec, ct in query(f"SELECT nct_id, CAST(line_no AS INTEGER), section, clean_text "
                                  f"FROM {_reader(paths['lines'])} WHERE nct_id IN ({_ids(in_snap)})"):
        ours[nct].append((ln, sec, ct))

    aligned, loose = [], 0
    for nct in sorted(in_sample):
        a, lo = align_trial(chia_lines(docs[nct]), ours.get(nct, []))
        aligned += [(nct, *x) for x in a]
        loose += lo
    diag, diag_loose = 0, 0
    diag_trials = set()
    for nct in sorted(in_snap):
        a, lo = align_trial(chia_lines(docs[nct]), ours.get(nct, []))
        diag += len(a)
        diag_loose += lo
        if a:
            diag_trials.add(nct)
    n_chia_lines = sum(len(chia_lines(p)) for p in docs.values())

    res = {"docs": docs, "inv": inv, "chia_ids": chia_ids, "in_snap": in_snap, "in_sample": in_sample,
           "sample": sample, "in_rules": in_rules, "n_sample": len(sample_ids), "aligned": aligned, "loose": loose,
           "diag": diag, "diag_loose": diag_loose, "diag_trials": diag_trials, "n_chia_lines": n_chia_lines,
           "min_aligned": min_aligned, "scope": scope_comparison(paths["chia"])}
    sec = Counter()
    res["mismatches"] = []
    for nct, part, idx, ln, our_sec in aligned:
        if our_sec == SECTION[part]:
            sec["agree"] += 1
        elif our_sec in SECTION.values():
            sec["mismatch"] += 1
            res["mismatches"].append((nct, ln, part, our_sec))
        else:
            sec["our section is " + str(our_sec)] += 1
    res["sections"] = sec

    if len(aligned) < min_aligned:
        cost, usd, entries = per_entry_cost(paths["spend"])
        missing = in_snap - in_sample
        n_lines = sum(len(ours.get(n, [])) for n in missing)
        res["fallback"] = {"trials": len(missing), "lines": n_lines, "cost": cost, "usd": usd, "entries": entries}
    else:
        eligo = defaultdict(set)
        for nct, ln, f in query(f"SELECT nct_id, CAST(line_no AS INTEGER), field FROM {_reader(sample['rules'])} "
                                f"WHERE line_category = 'rule' AND nct_id IN ({_ids(in_sample)})"):
            eligo[(nct, ln)].add(f)
        cov = {(n, int(ln)): c for n, ln, c in query(
            f"SELECT nct_id, line_no, category FROM {_reader(sample['coverage'])} WHERE nct_id IN ({_ids(in_sample)})")}
        lf = {(nct, part): line_fields(docs[nct][part]) for nct in in_sample for part in docs[nct]}
        rows = []
        for nct, part, idx, ln, _ in aligned:
            rows.append((nct, ln, lf[(nct, part)].get(idx, set()), eligo.get((nct, ln), set()),
                         cov.get((nct, ln), "no coverage row")))
        res["rows"] = rows
    return res, render(paths, res, today or date.today())


def metrics(rows):
    """-> {field: (both, eligo, chia)} plus 'pooled'."""
    out = {}
    for f in FIELDS:
        c = sum(f in r[2] for r in rows)
        e = sum(f in r[3] for r in rows)
        b = sum(f in r[2] and f in r[3] for r in rows)
        out[f] = (b, e, c)
    out["pooled"] = tuple(sum(v[i] for v in out.values()) for i in range(3))
    return out


# ---------- report

def metrics_table(m):
    """The per-field table (header, one row per field, pooled) for metrics() output m."""
    L = ["| Field | Chia | Eligo | Both | Precision | Recall |", "|---|---|---|---|---|---|"]
    for f in FIELDS:
        b, e, c = m[f]
        L.append(f"| {f} | {c} | {e} | {b} | {fmt(b, e, small_ok=True)} | {fmt(b, c, small_ok=True)} |")
    b, e, c = m["pooled"]
    L.append(f"| pooled | {c} | {e} | {b} | {fmt(b, e)} | {fmt(b, c)} |")
    return L


def _counts(c):
    return "; ".join(f"{k} {v:,}" for k, v in c.most_common()) or "none"


def render(paths, res, today):
    inv, s_used = res["inv"], res["sample"]
    L = ["# Part 10: Chia external comparison", ""]
    if paths["fixture"]:
        L += ["**Constructed fixture (tests/fixtures/chia).** Every number below comes from constructed test data, "
              "not from Chia. Nothing here is a measurement of Eligo.", ""]
    L += [f"Scored by `src/eligo/eval_chia.py` on {today.isoformat()}. Spec: `docs/evaluation_plan.md` section 6. "
          "Every count is measured from the files named here unless labelled otherwise. No LLM call, no recording.",
          "",
          "## Source", "",
          f"- Citation: {CITATION}.",
          "- Licence: CC BY 4.0 (publisher-reported). The download has no licence file of its own.",
          f"- Read from `{rel(Path(paths['chia']) / VARIANT)}` (git-ignored, never committed): "
          f"{len(res['chia_ids']):,} trials, {inv['files']:,} criteria files (inc and exc), "
          f"{res['n_chia_lines']:,} non-blank lines (measured).", "",
          "## Sample used", "",
          f"- **{s_used['name']}**: {s_used['note']}.",
          f"- Trials: `{rel(s_used['sample'])}`; Eligo rules: `{rel(s_used['rules'])}`; line categories: "
          f"`{rel(s_used['coverage'])}`.", ""]

    L += ["## Variant used: without_scope", ""]
    if res["scope"]:
        w, wo = res["scope"]["with_scope"], res["scope"][VARIANT]
        L += ["In with_scope, a temporal or negation is often attached to a Scope that contains the concept, and some "
              "temporals are typed Observation, so \"Drug with a Temporal\" would need Scope traversal. without_scope "
              "links the relations to the concept directly.", "",
              "| Count | with_scope | without_scope |", "|---|---|---|"]
        L += [f"| {k} | {w[k]:,} | {wo[k]:,} |" for k in w]
    else:
        L.append("with_scope is not present here, so the comparison table is not computed.")

    L += ["", "## Inventory (without_scope)", "",
          f"- Line types: {_counts(inv['kinds'])}. Empty `.ann` files (no annotation): {inv['empty_ann']:,}.",
          f"- Entity types ({sum(inv['ents'].values()):,}): {_counts(inv['ents'])}.",
          f"- Relation types ({sum(inv['rels'].values()):,}): {_counts(inv['rels'])}.",
          f"- `*` lines: {_counts(inv['stars'])}.",
          f"- Spans: {inv['disc']:,} discontinuous; {inv['cross']:,} cross a line break (assigned to the line where "
          f"they start); {inv['mismatch']:,} whose offsets do not give exactly the annotated text.", ""]

    L += ["## Field map as implemented", "",
          "Each concept belongs to the line where its first span starts. A concept is Arg1 of the relation.", "",
          "| Eligo field | Chia detection | Chia concepts mapped |", "|---|---|---|"]
    L += [f"| {f} | {d} | {inv['fields'][f]:,} |" for f, d in FIELD_MAP]
    L += ["", "Has_value, Has_temporal and Has_negation by argument types (the map uses five of these pairs):", "",
          "| Arg1 | Relation | Arg2 | Count | Used by the map |", "|---|---|---|---|---|"]
    L += [f"| {a} | {r} | {b} | {n:,} | {'yes' if (a, r, b) in USED_PAIRS else 'no'} |"
          for (a, r, b), n in sorted(inv["rel_pairs"].items(), key=lambda x: -x[1])]
    L += ["", "Texts mapped to pregnancy:", "", "| Type | Text | Count |", "|---|---|---|"]
    L += [f"| {t} | {x} | {n:,} |" for (t, x), n in inv["pregnancy"].most_common()]
    unused = Counter({r: n for r, n in inv["rels"].items() if r not in MAP_RELATIONS})
    L += ["", "**Unmapped.**",
          f"- Entities that give no field: {_counts(inv['unmapped'])}.",
          "  This includes Persons with no Value and no sex word, Measurements with no Value, Drugs and Procedures "
          "with no Temporal, and every annotation and error type.",
          f"- Relations not used: {_counts(unused)}; `*` lines: {_counts(inv['stars'])}. Has_value, Has_temporal and "
          "Has_negation on other argument types are not used either.", ""]

    L += ["## Alignment (plan section 6)", "",
          "| Step | Count |", "|---|---|",
          f"| Chia trials | {len(res['chia_ids']):,} |",
          f"| in our snapshot (`{rel(paths['trials'])}`) | {len(res['in_snap']):,} |",
          f"| in the sample ({s_used['name']}: `{rel(s_used['sample'])}`, {res['n_sample']:,} trials) | "
          f"{len(res['in_sample']):,} |",
          f"| with any rule in `{rel(s_used['rules'])}` | {len(res['in_rules']):,} |",
          f"| aligned lines (exact after lowercasing and collapsing whitespace) | {len(res['aligned']):,} |", "",
          f"- Diagnostic only, not adopted: {res['loose']:,} more line(s) in the sample's trials would match if a "
          "trailing \";\" or \".\" were ignored.",
          f"- Diagnostic only, not the section 6 sample: against every trial in the snapshot, {res['diag']:,} of "
          f"{res['n_chia_lines']:,} non-blank Chia lines match exactly, in {len(res['diag_trials']):,} trials; "
          f"{res['diag_loose']:,} more would match with a trailing \";\" or \".\" ignored.", ""]
    s = res["sections"]
    L += ["### Chia file against our section (aligned lines)", "",
          f"- inc on inclusion or exc on exclusion: {s['agree']:,}. Mismatch: {s['mismatch']:,}. Other: "
          + (", ".join(f"{k} {v:,}" for k, v in s.items() if k not in ('agree', 'mismatch')) or "none") + "."]
    if res["mismatches"]:
        L += ["", "| nct_id | line_no | Chia file | Our section |", "|---|---|---|---|"]
        L += [f"| {n} | {ln} | {p} | {sec} |" for n, ln, p, sec in res["mismatches"]]
    L.append("")

    if "fallback" in res:
        fb = res["fallback"]
        L += ["## Result: stopped (fewer than "
              f"{res['min_aligned']} aligned lines)", "",
              f"Only {len(res['aligned']):,} line(s) align, fewer than the {res['min_aligned']} the plan needs, so no "
              "metric is computed. The plan's fallback is to extract the missing Chia trials; it needs the user's "
              "cost approval first, and this script does no extraction and no recording."]
        if fb["cost"] is not None:
            L += ["", f"- Size of the fallback: {fb['trials']:,} Chia trials in the snapshot but not in the "
                      f"{s_used['name']} sample, with {fb['lines']:,} criteria lines in `{rel(paths['lines'])}` (measured).",
                  f"- Cost per line: {fb['usd']} USD / {fb['entries']:,} batch entries = {fb['cost']:.7f} USD "
                  f"(estimate, from `{rel(paths['spend'])}`).",
                  f"- Fallback cost: at most {fb['lines'] * fb['cost']:.2f} USD (estimate; an upper bound, because "
                  "the router triages some lines before the LLM)."]
        L.append("")
    else:
        rows = res["rows"]
        m = metrics(rows)
        L += ["## Metrics (field presence only, no target)", "",
              f"Unit: an aligned line and a field ({len(rows):,} aligned lines x {len(FIELDS)} fields). Chia has the "
              "field when a concept on the line maps to it; Eligo has it when a rule-category rule of that field is on "
              "the same nct_id and line_no. Precision = both / Eligo; recall = both / Chia. Values are not compared.",
              f"Threshold used: {res['min_aligned']} aligned lines.", ""]
        L += metrics_table(m)
        L += ["",
              f"Aligned lines by Eligo line category (`{rel(s_used['coverage'])}`; a line the router or the LLM declined has no "
              "Eligo rule by design): " + _counts(Counter(r[4] for r in rows)) + ".", ""]
        rule_rows = [r for r in rows if r[4] == "rule"]
        mr = metrics(rule_rows)
        differ = [f for f in FIELDS if mr[f][:2] != m[f][:2]]
        L += ["### On aligned lines Eligo encoded as rules (breakdown, no target)", "",
              f"{len(rule_rows):,} of {len(rows):,} aligned lines have Eligo category `rule` in "
              f"`{rel(s_used['coverage'])}`. The all-lines table above is the main result; this table only breaks it "
              "down.", ""]
        L += metrics_table(mr)
        L += ["", ("Eligo and Both equal the all-lines table (every Eligo rule is on a rule line), so precision is the "
                   "same and only Chia and recall differ." if not differ else
                   "Eligo and Both differ from the all-lines table for: " + ", ".join(differ) + "."), ""]

    L += ["## Limits", "",
          "- Chia annotates text spans; Eligo writes typed rules. Only field presence is compared, never values.",
          "- Chia was annotated on the registry text of its time. Alignment uses today's `clean_text`, so lines whose "
          "text changed since are not in the sample.",
          "- Chia annotates spans inside OR, AND and cohort-specific lines, which Eligo declines by design.",
          "- \"Men and women\" gives Chia sex spans; Eligo writes no sex rule for it (labelling guide rule 6).",
          "- A text containing \"pregnan\" maps to pregnancy even when it names a condition (for example a disorder "
          "of pregnancy); every such text is listed above.",
          ("- The wide sample holds recruiting trials only (params `sample_wide.status`), while Chia's trials are "
           "older; that decides how many trials reach the sample." if s_used["name"] == "wide" else
           "- The chia sample is every Chia trial in the snapshot, extracted only for this comparison (the section 6 "
           "fallback), with the same prompt, model and schema as the wide sample; it is not part of the wide "
           "sample's results."), ""]
    return "\n".join(L)


def write_outputs(paths, md):
    out = Path(paths["out_md"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8", newline="\n")


def run_cli(paths):
    try:
        res, md = run(paths)
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2
    write_outputs(paths, md)
    print(f"wrote {rel(paths['out_md'])} ({len(res['aligned'])} aligned lines"
          + ("; stopped below the threshold)" if "fallback" in res else ")"))
    return 0


def main():
    args = parse_args()
    try:
        paths = fixture_paths() if args.fixture else real_paths(load_params())
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2
    return run_cli(paths)


if __name__ == "__main__":
    sys.exit(main())
