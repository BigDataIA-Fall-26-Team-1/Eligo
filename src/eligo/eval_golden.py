"""Part 10: score B1 (golden set), B1-P (precision sample) and B2 (inter-labeller agreement), as fixed in
docs/evaluation_plan.md sections 4, 4a and 5.

Inputs (real run, all under reports/ unless named):
    golden_sheet.csv                 the 120 drawn lines (B1)
    golden_labels_preksha.csv        Preksha's labels, all 120 rows
    golden_labels_pranav.csv         Pranav's labels, the 40 overlap rows
    golden_labels.csv                the reconciled labels for the 40 overlap rows; a line with no agreement keeps
                                     rules and decline_reason empty and has NO_AGREEMENT in note. Optional for B2:
                                     the plan runs B2 before reconciliation, so without this file B2 and B1-P are
                                     written and B1 is marked "waiting for the reconciled overlap labels"
    golden_precision_sheet.csv       the 78 AI rules of B1-P, judged in the columns judge, correct, note
    golden_equivalence.csv           text-term decisions (sheet_id, ai_term, gold_term, same, reason); optional
    coverage.csv, coverage_wide.csv  the AI line decision (category) per line
    data/rules/<snapshot>/rules.parquet and data/rules_wide/<snapshot>/rules.parquet   the AI rules

Rule format (plan appendix): "field | op | value | unit | item | window", rules split by ";". A rule may stop
before its last empty parts (the appendix's own example "pregnancy | present | | | |" has 5 parts), and "\\|" is
read as "|". Field, op, time units and the sex value are compared without case. Everything else is validated
against eligo.contract.CATALOG, the catalog extraction enforces. Invalid rows are reported by sheet_id and left out
of scoring; nothing is fixed.

Equivalence (plan section 4): field and op identical; numbers compared with math.isclose (rel_tol and abs_tol
1e-9), age after conversion to years with flatten.AGE_UNITS, window after conversion to days (week 7, month 30,
year 365); lab unit equal ignoring case and spaces, no conversion. Text terms match after normalising case,
spacing and plural, or when golden_equivalence.csv says same = yes. The script never decides a synonym: every
unresolved pair goes to the "needs decision" list and to golden_equivalence_pending.csv.

B1-P: a judge note containing "?" is an equivalence question. The row stays unjudged until golden_equivalence.csv
has a decision for its P sheet_id; then a judged "no" stays no and otherwise the decision decides.

B2 (plan section 5): each overlap line gets one category per labeller, "rules" or one of the 5 decline reasons.
Cohen's kappa (no Wilson interval: it is not a proportion; "not defined" when expected agreement is 1) and raw
agreement are computed on the lines with a valid row from both labellers; invalid and missing rows are left out and
counted. Rule-level agreement on lines where both wrote rules: matched pairs / (matched pairs + unpaired Preksha
rules + unpaired Pranav rules), paired one to one with the B1 equivalence rules. A term decision applies in either
column order; an unresolved B2 pair goes to the needs-decision list with Preksha's term as ai_term and Pranav's as
gold_term. B2 never reads AI output.

Outputs: reports/eval_golden.md and reports/golden_equivalence_pending.csv (with --fixture: under
tests/fixtures/golden/out/). A missing Preksha or Pranav file stops the run with "labels not committed yet: <file>"
(exit 2); a missing golden_labels.csv is reported the same way but only holds back B1.

Usage:
    python src/eligo/eval_golden.py            # real labels in reports/
    python src/eligo/eval_golden.py --fixture  # constructed fixture in tests/fixtures/golden/
"""

import csv
import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import get_args

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.contract import AGE_UNIT_KEY, ANY_UNIT, CATALOG, DeclineReason  # noqa: E402
from eligo.flatten import AGE_UNITS  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "golden"
PARTS = ("field", "op", "value", "unit", "item", "window")
DECLINE_REASONS = get_args(DeclineReason)
WINDOW_DAYS = {"days": 1, "weeks": 7, "months": 30, "years": 365}
TEXT_PART = {"condition_present": "value", "condition_absent": "value", "medication_within": "value",
             "procedure_within": "value", "lab_range": "item"}
NOTE_CODES = ("OR", "AND", "COHORT", "PARTIAL")
NO_AGREEMENT = "NO_AGREEMENT"
B1_RECALL_TARGET = 0.70
B1P_PRECISION_TARGET = 0.90
B2_KAPPA_TARGET = 0.70
CATEGORIES = ("rules",) + DECLINE_REASONS
B1_CMP, B2_CMP = "B1: AI vs gold", "B2: Preksha vs Pranav"
Z = 1.959964
TOL = 1e-9
SMALL = 10   # a per-field value with fewer items is a count only (plan rule 5)
LABEL_COLUMNS = ("sheet_id", "nct_id", "line_no", "rules", "decline_reason", "note")
EQUIV_COLUMNS = ("sheet_id", "ai_term", "gold_term", "same", "reason")


class InputError(Exception):
    """A problem that stops the run with a message, never a traceback."""


# ---------- paths

def fixture_paths(root=FIXTURE_DIR):
    root = Path(root)
    return _paths(root, root, {"diabetes30": root / "rules_diabetes30.csv", "wide": root / "rules_wide.csv"},
                  root / "out", fixture=True)


def real_paths(params):
    reports = REPO_ROOT / params["paths"]["reports"]
    manifest = reports / "manifest.json"
    if not manifest.exists():
        raise InputError(f"missing {manifest}; run from a checkout with the reports committed")
    snapshot = json.loads(manifest.read_text())["snapshot_id"]
    rules = {"diabetes30": REPO_ROOT / params["paths"]["rules"] / snapshot / "rules.parquet",
             "wide": REPO_ROOT / "data" / "rules_wide" / snapshot / "rules.parquet"}
    return _paths(reports, reports, rules, reports, fixture=False)


def _paths(labels_dir, reports_dir, rules, out_dir, fixture):
    return {"sheet": labels_dir / "golden_sheet.csv",
            "preksha": labels_dir / "golden_labels_preksha.csv",
            "pranav": labels_dir / "golden_labels_pranav.csv",
            "reconciled": labels_dir / "golden_labels.csv",
            "precision": labels_dir / "golden_precision_sheet.csv",
            "equivalence": labels_dir / "golden_equivalence.csv",
            "coverage": {"diabetes30": reports_dir / "coverage.csv", "wide": reports_dir / "coverage_wide.csv"},
            "rules": rules, "out_md": out_dir / "eval_golden.md",
            "out_pending": out_dir / "golden_equivalence_pending.csv", "fixture": fixture}


def rel(p):
    try:
        return str(Path(p).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


# ---------- reading

def read_csv(path, required=()):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise InputError(f"{rel(path)} lacks column(s): {', '.join(missing)}")
        return [{k: (v or "").strip() for k, v in row.items() if k is not None} for row in reader]


def require_inputs(paths):
    """Stop unless both labellers' files exist. -> True when B1 can run (golden_labels.csv exists)."""
    missing = [k for k in ("preksha", "pranav", "reconciled") if not Path(paths[k]).exists()]
    if "preksha" in missing or "pranav" in missing:
        raise InputError("\n".join(f"labels not committed yet: {rel(paths[k])}" for k in missing))
    for k in ("sheet", "precision"):
        if not Path(paths[k]).exists():
            raise InputError(f"missing sheet: {rel(paths[k])}")
    if missing:
        return False   # B2 runs before reconciliation and never reads AI output
    for sample, p in paths["rules"].items():
        if not Path(p).exists():
            raise InputError(f"missing AI rules for {sample}: {rel(p)} (run `dvc pull data/rules data/rules_wide`)")
    for sample, p in paths["coverage"].items():
        if not Path(p).exists():
            raise InputError(f"missing coverage for {sample}: {rel(p)}")
    return True


def load_ai_rules(path, lines):
    """AI rules (rule and low_confidence) of the given (nct_id, line_no) lines, keyed by line."""
    import duckdb
    reader = (f"read_csv('{path}', header = true, all_varchar = true)" if str(path).endswith(".csv")
              else f"read_parquet('{path}')")
    rows = duckdb.sql(f"""SELECT nct_id, CAST(line_no AS INTEGER), CAST(rule_index AS INTEGER), field, op,
                                 CAST(value_number AS DOUBLE), value_text, unit, item, CAST("window" AS DOUBLE),
                                 line_category
                          FROM {reader}""").fetchall()
    out = defaultdict(list)
    for nct, line, idx, f, op, vnum, vtext, unit, item, window, cat in rows:
        if (nct, line) not in lines:
            continue
        kind = CATALOG.get(f, {}).get("value")
        value = vnum if kind == "number" else ((vtext or "").lower() if kind == "sex" else vtext)
        out[(nct, line)].append({"rule_index": idx, "field": f, "op": op, "value": value, "unit": unit or "",
                                 "item": item or "", "window": window, "line_category": cat})
    for v in out.values():
        v.sort(key=lambda r: r["rule_index"])
    return out


def load_coverage(path, lines):
    return {(r["nct_id"], int(r["line_no"])): r["category"]
            for r in read_csv(path, ("nct_id", "line_no", "category"))
            if (r["nct_id"], int(r["line_no"])) in lines}


# ---------- parsing and validation

def _number(s):
    try:
        x = float(s)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def validate_rule(parts):
    """One rule's six parts (strings) -> (normalised rule, list of error messages)."""
    f, op = parts["field"].lower(), parts["op"].lower()
    if f not in CATALOG:
        return None, [f"unknown field {parts['field']!r} (allowed: {', '.join(CATALOG)})"]
    spec, errs = CATALOG[f], []
    if op not in spec["ops"]:
        errs.append(f"op {parts['op']!r} is not allowed for {f} (allowed: {', '.join(sorted(spec['ops']))})")
    v, kind, value = parts["value"], spec["value"], None
    if kind == "number":
        value = _number(v)
        if value is None:
            errs.append(f"{f} needs a numeric value, got {v!r}")
        elif f == "age" and value < 0:
            errs.append("age value must not be negative")
    elif kind == "text":
        value = v
        if not v:
            errs.append(f"{f} needs a text value")
    elif kind == "sex":
        value = v.lower()
        if value not in ("male", "female"):
            errs.append(f"sex value must be male or female, got {v!r}")
    elif v:
        errs.append(f"{f} takes no value, got {v!r}")
    units, unit = spec["units"], parts["unit"]
    if units is None:
        if unit:
            errs.append(f"{f} takes no unit, got {unit!r}")
    elif units == ANY_UNIT:
        if not unit:
            errs.append(f"{f} needs a unit")
    else:
        unit = unit.lower()
        if unit not in units:
            errs.append(f"unit {parts['unit']!r} is not allowed for {f} (allowed: {', '.join(sorted(units))})")
    item = parts["item"]
    if spec["item"] and not item:
        errs.append(f"{f} needs an item")
    if not spec["item"] and item:
        errs.append(f"{f} takes no item, got {item!r}")
    window = None
    if spec["window"]:
        window = _number(parts["window"])
        if window is None or window <= 0:
            errs.append(f"{f} needs a positive number as window, got {parts['window']!r}")
    elif parts["window"]:
        errs.append(f"{f} takes no window, got {parts['window']!r}")
    rule = {"field": f, "op": op, "value": value, "unit": unit, "item": item, "window": window}
    return (None if errs else rule), errs


def parse_rules(text):
    """'field | op | value | unit | item | window' rules separated by ';' -> (rules, error messages)."""
    rules, errors = [], []
    for k, chunk in enumerate(text.replace("\\|", "|").split(";"), 1):
        if not chunk.strip():
            errors.append(f"rule {k}: empty rule between semicolons")
            continue
        parts = [p.strip() for p in chunk.split("|")]
        if len(parts) > len(PARTS):
            errors.append(f"rule {k}: {len(parts)} parts, at most 6 (field | op | value | unit | item | window)")
            continue
        parts += [""] * (len(PARTS) - len(parts))
        rule, errs = validate_rule(dict(zip(PARTS, parts)))
        errors += [f"rule {k}: {e}" for e in errs]
        if rule:
            rules.append(rule)
    return rules, errors


def has_code(note, code):
    return re.search(rf"(?<![A-Za-z_]){re.escape(code)}(?![A-Za-z_])", note or "") is not None


@dataclass
class Label:
    sheet_id: str
    kind: str                       # rules, decline, no_agreement or invalid
    rules: list = field(default_factory=list)
    decline_reason: str = ""
    note: str = ""
    errors: list = field(default_factory=list)


def validate_line(row, reconciled=False):
    sid, text, dec, note = row["sheet_id"], row["rules"], row["decline_reason"], row["note"]
    no_agree, errs = has_code(note, NO_AGREEMENT), []
    if no_agree and not reconciled:
        errs.append("NO_AGREEMENT is only allowed in golden_labels.csv")
    if text and dec:
        errs.append("both rules and decline_reason are filled; fill exactly one")
    elif not text and not dec:
        if no_agree and reconciled:
            return Label(sid, "no_agreement", note=note)
        errs.append("neither rules nor decline_reason is filled; fill exactly one")
    elif no_agree:
        errs.append("a NO_AGREEMENT row must leave rules and decline_reason empty")
    if dec and dec not in DECLINE_REASONS:
        errs.append(f"decline_reason {dec!r} is not one of {', '.join(DECLINE_REASONS)}")
    rules = []
    if text:
        rules, rule_errs = parse_rules(text)
        errs += rule_errs
    if errs:
        return Label(sid, "invalid", note=note, errors=errs)
    return Label(sid, "rules" if text else "decline", rules=rules, decline_reason=dec, note=note)


def check_label_file(rows, sheet, expected, name, reconciled=False):
    """-> ({sheet_id: Label}, [(file, sheet_id, message)])."""
    labels, errors = {}, []
    for row in rows:
        sid = row["sheet_id"]
        if sid not in sheet:
            errors.append((name, sid or "(blank)", "sheet_id is not in golden_sheet.csv"))
            continue
        if sid in labels:
            errors.append((name, sid, "duplicate sheet_id"))
            continue
        if sid not in expected:
            errors.append((name, sid, "row is not expected in this file (overlap rows only)"))
            continue
        s = sheet[sid]
        if (row["nct_id"], row["line_no"]) != (s["nct_id"], s["line_no"]):
            errors.append((name, sid, f"nct_id/line_no {row['nct_id']}/{row['line_no']} differ from the sheet "
                                      f"({s['nct_id']}/{s['line_no']})"))
            continue
        lab = validate_line(row, reconciled)
        errors += [(name, sid, e) for e in lab.errors]
        labels[sid] = lab
    errors += [(name, sid, "missing row") for sid in sorted(expected - set(labels))
               if sid not in {r["sheet_id"] for r in rows}]
    return labels, errors


def load_equivalence(path):
    """-> ({(sheet_id, norm ai, norm gold): 'yes'|'no'}, {sheet_id: [same, ...]}, errors, exists)."""
    if not Path(path).exists():
        return {}, {}, [], False
    pairs, by_sid, errors = {}, defaultdict(list), []
    for row in read_csv(path, EQUIV_COLUMNS):
        same = row["same"].lower()
        if same not in ("yes", "no"):
            errors.append((Path(path).name, row["sheet_id"] or "(blank)", f"same must be yes or no, got {row['same']!r}"))
            continue
        pairs[(row["sheet_id"], norm_term(row["ai_term"]), norm_term(row["gold_term"]))] = same
        by_sid[row["sheet_id"]].append(same)
    return pairs, dict(by_sid), errors, True


# ---------- equivalence and pairing

def norm_term(s):
    words = []
    for w in (s or "").lower().split():
        if len(w) > 3 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        words.append(w)
    return " ".join(words)


def norm_unit(s):
    return re.sub(r"\s+", "", (s or "").lower())


def close(a, b):
    return a is not None and b is not None and math.isclose(a, b, rel_tol=TOL, abs_tol=TOL)


def age_years(rule):
    return rule["value"] * AGE_UNITS[AGE_UNIT_KEY[rule["unit"].lower()]]


def window_days(rule):
    return rule["window"] * WINDOW_DAYS[rule["unit"].lower()]


def compare(ai, gold, sid, decisions):
    """'match', 'no', or ('unresolved', ai_term, gold_term) when only a text term is undecided."""
    if ai["field"] != gold["field"] or ai["op"] != gold["op"]:
        return "no"
    f = ai["field"]
    if f == "age" and not close(age_years(ai), age_years(gold)):
        return "no"
    if f == "lab_range" and not (close(ai["value"], gold["value"]) and norm_unit(ai["unit"]) == norm_unit(gold["unit"])):
        return "no"
    if f in ("medication_within", "procedure_within") and not close(window_days(ai), window_days(gold)):
        return "no"
    if f == "sex" and ai["value"] != gold["value"]:
        return "no"
    part = TEXT_PART.get(f)
    if part:
        a, g = ai[part], gold[part]
        if norm_term(a) == norm_term(g):
            return "match"
        d = decisions.get((sid, norm_term(a), norm_term(g)))
        if d:
            return "match" if d == "yes" else "no"
        return ("unresolved", a, g)
    return "match"


def lenient(ai, gold, *_):
    return "match" if (ai["field"], ai["op"]) == (gold["field"], gold["op"]) else "no"


def pair(n_ai, n_gold, ok):
    """Maximum one-to-one pairing (augmenting paths) -> {ai index: gold index}."""
    gold_to_ai = {}

    def augment(i, seen):
        for j in range(n_gold):
            if j in seen or not ok(i, j):
                continue
            seen.add(j)
            if j not in gold_to_ai or augment(gold_to_ai[j], seen):
                gold_to_ai[j] = i
                return True
        return False

    for i in range(n_ai):
        augment(i, set())
    return {i: j for j, i in gold_to_ai.items()}


def score_line(sid, ai_rules, gold_rules, decisions, cmp=compare):
    res = [[cmp(a, g, sid, decisions) for g in gold_rules] for a in ai_rules]
    pairs = pair(len(ai_rules), len(gold_rules), lambda i, j: res[i][j] == "match")
    used = set(pairs.values())
    pending = [(sid, res[i][j][1], res[i][j][2]) for i in range(len(ai_rules)) if i not in pairs
               for j in range(len(gold_rules)) if j not in used and isinstance(res[i][j], tuple)]
    return ([i in pairs for i in range(len(ai_rules))], [j in used for j in range(len(gold_rules))], pending)


def score_b1(sheet, gold, ai, categories, decisions, cmp=compare):
    """-> {'ai': [(sid, sample, field, matched)], 'gold': [...], 'pending': [(sid, ai_term, gold_term)]}."""
    out = {"ai": [], "gold": [], "pending": []}
    for sid, lab in gold.items():
        s = sheet[sid]
        ai_rules = [r for r in ai.get((s["nct_id"], int(s["line_no"])), []) if r["line_category"] in categories]
        ai_ok, gold_ok, pending = score_line(sid, ai_rules, lab.rules, decisions, cmp)
        out["ai"] += [(sid, s["sample"], r["field"], m) for r, m in zip(ai_rules, ai_ok)]
        out["gold"] += [(sid, s["sample"], r["field"], m) for r, m in zip(lab.rules, gold_ok)]
        out["pending"] += pending
    return out


# ---------- metrics

def wilson(k, n, z=Z):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def fmt(k, n, small_ok=False):
    if n == 0:
        return "0 of 0 (not defined)"
    if small_ok and n < SMALL:
        return f"{k} of {n} (count only, fewer than {SMALL})"
    lo, hi = wilson(k, n)
    return f"{k} of {n} = {k / n:.3f} (95% Wilson interval {lo:.3f} to {hi:.3f})"


def kn(items, key=None):
    sel = [m for *_, m in items] if key is None else [m for *rest, m in items if key(rest)]
    return sum(sel), len(sel)


def verdict(k, n, target):
    if n == 0:
        return "not defined (no items)"
    return "target met" if k / n >= target else "target missed"


def ai_decision(category):
    if category in ("rule", "low_confidence"):
        return "rules"
    if category.startswith("decline:"):
        return category.split(":", 1)[1]
    return None


def line_agreement(sheet, gold, coverage):
    coarse = exact = 0
    other = Counter()
    for sid, lab in gold.items():
        s = sheet[sid]
        cat = coverage.get((s["nct_id"], int(s["line_no"])), "missing")
        a = ai_decision(cat)
        g = "rules" if lab.kind == "rules" else lab.decline_reason
        if a is None:
            other[cat] += 1
            continue
        coarse += (a == "rules") == (g == "rules")
        exact += a == g
    return coarse, exact, len(gold), other


def score_b1p(rows, equiv_by_sid):
    """-> list of dicts with status yes, no, unjudged, open_question or invalid, plus the open questions."""
    out = []
    for r in rows:
        c, note = r["correct"].lower(), r["note"]
        status = c if c in ("yes", "no") else ("unjudged" if not c else "invalid")
        decided = None
        if "?" in note:
            decisions = equiv_by_sid.get(r["sheet_id"])
            if not decisions:
                status = "open_question"
            else:
                decided = "yes" if all(d == "yes" for d in decisions) else "no"
                status = "no" if c == "no" else decided
        out.append({**r, "status": status, "decided": decided})
    return out


def b1p_summary(scored):
    judged = [r for r in scored if r["status"] in ("yes", "no")]
    k, n = sum(r["status"] == "yes" for r in judged), len(judged)
    u = len(scored) - n
    best = (k + u) / (n + u) if n + u else None
    worst = k / (n + u) if n + u else None
    v = verdict(k, n, B1P_PRECISION_TARGET)
    if u:
        if worst is not None and worst >= B1P_PRECISION_TARGET:
            v += f" (provisional, {u} of {len(scored)} rows not judged; met even if all of them are wrong)"
        elif best is not None and best < B1P_PRECISION_TARGET:
            v += f" (provisional, {u} of {len(scored)} rows not judged; missed even if all of them are correct)"
        else:
            v += f" (provisional, {u} of {len(scored)} rows not judged; can still change)"
    return {"k": k, "n": n, "unjudged": u, "best": best, "worst": worst, "verdict": v}


def category(lab):
    return "rules" if lab.kind == "rules" else lab.decline_reason


def cohen_kappa(cats_a, cats_b):
    """Cohen's kappa in exact integer arithmetic -> dict with n, agree, po, pe, kappa (None if not defined), reason."""
    n = len(cats_a)
    agree = sum(a == b for a, b in zip(cats_a, cats_b))
    row, col = Counter(cats_a), Counter(cats_b)
    s = sum(row[c] * col[c] for c in row)
    out = {"n": n, "agree": agree, "po": agree / n if n else None, "pe": s / (n * n) if n else None,
           "kappa": None, "reason": ""}
    if n == 0:
        out["reason"] = "no overlap line has a valid row from both labellers"
    elif s == n * n:
        out["reason"] = ("both labellers used the same single category on every line, so expected agreement is 1 "
                         "and kappa would divide by zero")
    else:
        out["kappa"] = (n * agree - s) / (n * n - s)
    return out


def kappa_verdict(k):
    if k["kappa"] is None:
        return "target not judged (kappa not defined)"
    return "target met" if k["kappa"] >= B2_KAPPA_TARGET else "target missed"


def score_b2(overlap, preksha, pranav, decisions):
    """B2 on the overlap lines from the two labellers' files, before reconciliation."""
    # a B2 comparison has no AI side, so a term decision applies in either column order (the direct order wins)
    sym = {**{(s, g, a): v for (s, a, g), v in decisions.items()}, **decisions}
    used, invalid, missing = [], Counter(), 0
    rule = {"lines": 0, "pairs": 0, "preksha": 0, "pranav": 0, "k": 0, "n": 0}
    pending = []
    for sid in sorted(overlap):
        p, r = preksha.get(sid), pranav.get(sid)
        if p is None or r is None:
            missing += 1
            continue
        bad = [who for who, lab in (("Preksha", p), ("Pranav", r)) if lab.kind == "invalid"]
        if bad:
            invalid[" and ".join(bad)] += 1
            continue
        used.append((sid, category(p), category(r)))
        if p.kind == r.kind == "rules":
            ok_p, ok_r, pend = score_line(sid, p.rules, r.rules, sym)
            pairs = sum(ok_p)
            rule["lines"] += 1
            rule["pairs"] += pairs
            rule["preksha"] += len(p.rules)
            rule["pranav"] += len(r.rules)
            rule["k"] += pairs
            rule["n"] += pairs + (len(p.rules) - pairs) + (len(r.rules) - pairs)
            pending += pend
    kap = cohen_kappa([c for _, c, _ in used], [c for *_, c in used])
    return {"overlap": len(overlap), "used": used, "invalid": invalid, "missing": missing, "kappa": kap,
            "rule": rule, "pending": sorted(set(pending))}


# ---------- provenance

def git_info(files):
    def run(*args):
        try:
            return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True,
                                  check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return ""
    head = run("rev-parse", "--short", "HEAD") or "unknown"
    rows = []
    for f in files:
        r = rel(f)
        status = run("status", "--porcelain", "--", r)
        rows.append((r, run("log", "-1", "--format=%h", "--", r) or "not committed",
                     "untracked" if status.startswith("??") else ("uncommitted changes" if status else "clean")))
    return head, rows


def dvc_md5(path):
    lock = REPO_ROOT / "dvc.lock"
    if not lock.exists():
        return "unknown"
    for stage in (yaml.safe_load(lock.read_text()) or {}).get("stages", {}).values():
        for out in stage.get("outs", []) or []:
            if out.get("path") == path:
                return out.get("md5", "unknown")
    return "unknown"


# ---------- report

def run(paths, today=None):
    """Score everything; returns (report markdown, pending rows)."""
    b1_ready = require_inputs(paths)
    sheet_rows = read_csv(paths["sheet"], ("sheet_id", "sample", "overlap", "nct_id", "line_no", "section"))
    sheet = {r["sheet_id"]: r for r in sheet_rows}
    overlap = {sid for sid, r in sheet.items() if r["overlap"] == "yes"}
    errors = []
    preksha, e = check_label_file(read_csv(paths["preksha"], LABEL_COLUMNS), sheet, set(sheet), "golden_labels_preksha.csv")
    errors += e
    pranav, e = check_label_file(read_csv(paths["pranav"], LABEL_COLUMNS), sheet, overlap, "golden_labels_pranav.csv")
    errors += e
    reconciled = {}
    if b1_ready:
        reconciled, e = check_label_file(read_csv(paths["reconciled"], LABEL_COLUMNS), sheet, overlap,
                                         "golden_labels.csv", reconciled=True)
        errors += e
    decisions, equiv_by_sid, e, equiv_exists = load_equivalence(paths["equivalence"])
    errors += e

    b1 = score_b1_all(paths, sheet_rows, sheet, overlap, preksha, reconciled, decisions) if b1_ready else None
    b2 = score_b2(overlap, preksha, pranav, decisions)

    # every open text-term pair, once, with the comparison(s) it comes from
    pending = defaultdict(list)
    for key in (b1["pending"] if b1 else []):
        pending[key].append(B1_CMP)
    for key in b2["pending"]:
        pending[key].append(B2_CMP)
    pending = dict(sorted(pending.items()))

    prec_rows = read_csv(paths["precision"], ("sheet_id", "section", "field", "correct", "note"))
    b1p = score_b1p(prec_rows, equiv_by_sid)
    b1p_open = [r for r in b1p if r["status"] == "open_question"]
    pending_rows = ([{"sheet_id": s, "ai_term": a, "gold_term": g, "same": "", "reason": ""} for s, a, g in pending]
                    + [{"sheet_id": r["sheet_id"], "ai_term": r.get("item") or r.get("value", ""), "gold_term": "",
                        "same": "", "reason": ""} for r in b1p_open])

    md = render(paths, sheet, errors, b1, b2, pending, b1p, b1p_open, equiv_exists, today or date.today())
    return md, pending_rows


def score_b1_all(paths, sheet_rows, sheet, overlap, preksha, reconciled, decisions):
    gold, counts = {}, Counter()
    for sid in sheet:
        lab = (reconciled if sid in overlap else preksha).get(sid)
        if lab is None:
            counts["missing"] += 1
        elif lab.kind in ("no_agreement", "invalid"):
            counts[lab.kind] += 1
        else:
            gold[sid] = lab
            counts["reconciled" if sid in overlap else "preksha"] += 1

    ai, coverage = {}, {}
    for sample in ("diabetes30", "wide"):
        lines = {(r["nct_id"], int(r["line_no"])) for r in sheet_rows if r["sample"] == sample}
        ai.update(load_ai_rules(paths["rules"][sample], lines))
        coverage.update(load_coverage(paths["coverage"][sample], lines))

    primary = score_b1(sheet, gold, ai, ("rule",), decisions)
    secondary = score_b1(sheet, gold, ai, ("rule", "low_confidence"), decisions)
    loose = score_b1(sheet, gold, ai, ("rule",), decisions, cmp=lenient)
    return {"gold": gold, "counts": counts, "coverage": coverage, "primary": primary, "secondary": secondary,
            "loose": loose, "pending": sorted(set(primary["pending"]) | set(secondary["pending"]))}


def _by(items, idx):
    groups = defaultdict(list)
    for it in items:
        groups[it[idx]].append(it)
    return dict(sorted(groups.items()))


def render_b1(sheet, b1):
    gold, counts, coverage = b1["gold"], b1["counts"], b1["coverage"]
    primary, secondary, loose, pending = b1["primary"], b1["secondary"], b1["loose"], b1["pending"]
    L = []
    n_sheet = len(sheet)
    L += ["", "## B1: golden set", "", "### Gold standard (plan section 4)", "",
          f"- Lines in the sheet: {n_sheet}.",
          f"- Scored: {len(gold)} ({counts['preksha']} from Preksha outside the overlap, {counts['reconciled']} "
          f"reconciled overlap lines).",
          f"- Left out: {counts['no_agreement']} with no agreement (NO_AGREEMENT), {counts['invalid']} invalid, "
          f"{counts['missing']} missing.",
          f"- Gold lines with rules: {sum(l.kind == 'rules' for l in gold.values())}; gold declines: "
          f"{sum(l.kind == 'decline' for l in gold.values())}.", ""]
    provisional = f" (provisional: {len(pending)} text-term pair(s) need a decision)" if pending else ""
    pk, pn = kn(primary["ai"])
    rk, rn = kn(primary["gold"])
    L += ["### Primary (rule-category AI rules)", "",
          f"- **Recall:** {fmt(rk, rn)}. **{verdict(rk, rn, B1_RECALL_TARGET)}** against {B1_RECALL_TARGET:.2f}"
          f"{provisional}.",
          f"- **Precision (second precision, no target):** {fmt(pk, pn)}{provisional}.", "",
          "| Sample | Precision | Recall |", "|---|---|---|"]
    for sample in ("diabetes30", "wide"):
        L.append(f"| {sample} | {fmt(*kn(primary['ai'], lambda r: r[1] == sample))} | "
                 f"{fmt(*kn(primary['gold'], lambda r: r[1] == sample))} |")
    L += ["", "| Field | Precision (AI field) | Recall (gold field) |", "|---|---|---|"]
    for f in CATALOG:
        a, g = kn(primary["ai"], lambda r: r[2] == f), kn(primary["gold"], lambda r: r[2] == f)
        if a[1] or g[1]:
            L.append(f"| {f} | {fmt(*a, small_ok=True)} | {fmt(*g, small_ok=True)} |")
    on_decline = [r for r in primary["ai"] if gold[r[0]].kind == "decline"]
    no_ai = Counter()
    for sid, sample, f, _ in primary["gold"]:
        s = sheet[sid]
        cat = coverage.get((s["nct_id"], int(s["line_no"])), "missing")
        if cat != "rule":
            no_ai[cat] += 1
    L += ["", f"- AI rules on gold-decline lines (they count against precision): {len(on_decline)} on "
              f"{len({r[0] for r in on_decline})} line(s).",
          "- Gold rules on lines where the AI line category is not `rule` (they count against recall): "
          + (", ".join(f"{c} {n}" for c, n in sorted(no_ai.items())) if no_ai else "none") + ".", ""]

    sk, sn = kn(secondary["ai"])
    srk, srn = kn(secondary["gold"])
    lk, ln = kn(loose["ai"])
    coarse, exact, n_lines, other = line_agreement(sheet, gold, coverage)
    notes = Counter(c for lab in gold.values() for c in NOTE_CODES if has_code(lab.note, c))
    L += ["### Secondary (no target)", "",
          f"- Precision with low_confidence rules added: {fmt(sk, sn)}.",
          f"- Recall with low_confidence rules added: {fmt(srk, srn)}.",
          f"- Lenient precision (field and op only): {fmt(lk, ln)}.",
          f"- Line decision, rules or decline: {fmt(coarse, n_lines)}.",
          f"- Line decision, exact (rules, or the same decline reason): {fmt(exact, n_lines)}.",
          "- Lines whose AI category is neither rules nor a decline (counted as disagreement): "
          + (", ".join(f"{c} {n}" for c, n in sorted(other.items())) if other else "none") + ".",
          "- Note codes on scored gold lines: " + ", ".join(f"{c} {notes[c]}" for c in NOTE_CODES)
          + f"; NO_AGREEMENT lines {counts['no_agreement']}.", ""]
    return L


def render(paths, sheet, errors, b1, b2, pending, b1p, b1p_open, equiv_exists, today):
    L = ["# Part 10: B1 golden set, B1-P precision sample and B2 inter-labeller agreement", ""]
    if paths["fixture"]:
        L += ["**Constructed fixture (tests/fixtures/golden).** Every number below comes from constructed test data, "
              "not from real labels. Nothing here is a measurement of Eligo.", ""]
    L += [f"Scored by `src/eligo/eval_golden.py` on {today.isoformat()}. Spec: `docs/evaluation_plan.md` sections 4, "
          "4a, 5 and the appendix. Every number is measured from the input files below.", "",
          "## Targets (fixed in the plan before labelling)", "",
          "| Benchmark | Metric | Target |", "|---|---|---|",
          f"| B1 | primary recall (rule-category AI rules) | at least {B1_RECALL_TARGET:.2f} (target) |",
          "| B1 | primary precision on the 120 lines (second precision) | none |",
          f"| B1-P | precision of the 78 judged AI rules | at least {B1P_PRECISION_TARGET:.2f} (target, README 9.1) |",
          f"| B2 | Cohen's kappa on the 40 overlap lines | at least {B2_KAPPA_TARGET:.2f} (target) |", ""]
    files = [paths[k] for k in ("sheet", "preksha", "pranav")]
    files += [paths["reconciled"]] if b1 else []
    files += [paths["precision"]]
    files += [paths["equivalence"]] if equiv_exists else []
    if b1:
        files += list(paths["coverage"].values())
        if paths["fixture"]:
            files += list(paths["rules"].values())
    head, rows = git_info(files)
    L += ["## Inputs", "", f"HEAD: `{head}`", "", "| File | Last commit | Working tree |", "|---|---|---|"]
    L += [f"| `{f}` | `{c}` | {s} |" for f, c, s in rows]
    if b1 and not paths["fixture"]:
        for p in ("data/rules", "data/rules_wide"):
            L.append(f"| `{rel(paths['rules']['diabetes30' if p == 'data/rules' else 'wide'])}` | DVC md5 "
                     f"`{dvc_md5(p)}` (dvc.lock) | |")
    if not b1:
        L += ["", f"`{rel(paths['reconciled'])}` is not committed yet: B2 and B1-P are scored, B1 waits. The AI rules "
                  "and coverage were not read."]
    if not equiv_exists:
        L += ["", f"`{rel(paths['equivalence'])}` does not exist yet, so no text-term decision is applied."]

    L += ["", "## Validation", ""]
    if errors:
        L += [f"{len(errors)} problem(s). Invalid rows are left out of scoring; nothing was fixed.", "",
              "| File | sheet_id | Problem |", "|---|---|---|"]
        L += [f"| {f} | {s} | {m.replace('|', chr(92) + '|')} |" for f, s, m in errors]
    else:
        L.append("No problems found in the label files or the equivalence file.")

    if b1:
        L += render_b1(sheet, b1)
    else:
        L += ["", "## B1: golden set", "",
              f"Waiting for the reconciled overlap labels: `{rel(paths['reconciled'])}` is not committed yet. "
              "B1 is scored after reconciliation (plan section 2).", ""]

    L += ["## Needs decision (text terms)", "",
          "The script does not decide synonyms. Decide each pair with the plan's equivalence rules, then copy the row "
          f"into `golden_equivalence.csv` (same = yes or no, with a reason). The list is also in "
          f"`{rel(paths['out_pending'])}`. For a B2 pair, the ai_term column holds Preksha's term and gold_term "
          "Pranav's; a B2 decision is applied in either column order.", ""]
    if pending or b1p_open:
        L += ["| sheet_id | Compared | ai_term | gold_term or question |", "|---|---|---|---|"]
        L += [f"| {s} | {' and '.join(c)} | {a} | {g} |" for (s, a, g), c in pending.items()]
        L += [f"| {r['sheet_id']} | B1-P judge note | {r.get('item') or r.get('value', '')} | {r['note']} |"
              for r in b1p_open]
    else:
        L.append("None.")

    summ = b1p_summary(b1p)
    st = Counter(r["status"] for r in b1p)
    L += ["", "## B1-P: precision sample (plan section 4a)", "",
          f"- Rows in the sheet: {len(b1p)}. Judged: {summ['n']} (correct {st['yes']}, wrong {st['no']}). "
          f"Not judged: {st['unjudged']} blank, {st['open_question']} with an open equivalence question, "
          f"{st['invalid']} invalid.",
          f"- **Precision:** {fmt(summ['k'], summ['n'])}. **{summ['verdict']}** against {B1P_PRECISION_TARGET:.2f}."]
    if summ["unjudged"]:
        L.append(f"- If every row not judged were correct: {summ['best']:.3f}; if every one were wrong: "
                 f"{summ['worst']:.3f}.")
    judged = [r for r in b1p if r["status"] in ("yes", "no")]
    L += ["", "| Field | Precision |", "|---|---|"]
    for f, rs in _by([(r["field"], r["status"] == "yes") for r in judged], 0).items():
        L.append(f"| {f} | {fmt(sum(m for _, m in rs), len(rs), small_ok=True)} |")
    L += ["", "| Section | Precision |", "|---|---|"]
    for s, rs in _by([(r["section"], r["status"] == "yes") for r in judged], 0).items():
        L.append(f"| {s} | {fmt(sum(m for _, m in rs), len(rs))} |")
    bad = [r for r in b1p if r["status"] in ("unjudged", "invalid", "open_question")]
    if bad:
        L += ["", "Rows not judged (reported, not dropped):", "", "| sheet_id | Status | correct as written |",
              "|---|---|---|"]
        L += [f"| {r['sheet_id']} | {r['status']} | {r['correct']} |" for r in bad]
    noted = [r for r in b1p if r["note"]]
    if noted:
        L += ["", "Judge notes:", "", "| sheet_id | Status | Decision | Note |", "|---|---|---|---|"]
        L += [f"| {r['sheet_id']} | {r['status']} | {r['decided'] or ''} | {r['note'].replace('|', chr(92) + '|')} |"
              for r in noted]

    L += render_b2(b2)
    return "\n".join(L)


def render_b2(b2):
    k, rule = b2["kappa"], b2["rule"]
    left = ", ".join(f"{n} with an invalid row from {who}" for who, n in sorted(b2["invalid"].items()))
    L = ["", "## B2: inter-labeller agreement (plan section 5)", "",
         "Preksha's and Pranav's committed label files, before reconciliation. Each line gets one category per "
         "labeller: rules, or one of the 5 decline reasons.", "",
         f"- Lines used: n = {k['n']} of {b2['overlap']} overlap lines. Left out: "
         f"{sum(b2['invalid'].values())} invalid ({left or 'none'}), {b2['missing']} with no usable row in one file "
         "(see Validation)."]
    if k["kappa"] is None:
        L.append(f"- **Cohen's kappa: not defined** ({k['reason']}). **{kappa_verdict(k)}** against "
                 f"{B2_KAPPA_TARGET:.2f}.")
    else:
        L.append(f"- **Cohen's kappa:** {k['kappa']:.3f} (observed agreement {k['po']:.3f}, expected agreement "
                 f"{k['pe']:.3f}, n = {k['n']}). **{kappa_verdict(k)}** against {B2_KAPPA_TARGET:.2f}.")
    L += ["- Kappa has no Wilson interval: it is not a proportion.",
          f"- Raw agreement (no target): {fmt(k['agree'], k['n'])}."]
    open_b2 = len(b2["pending"])
    prov = f" (provisional: {open_b2} text-term pair(s) need a decision)" if open_b2 else ""
    L += [f"- Rule-level agreement on the {rule['lines']} line(s) where both wrote rules (no target): "
          f"{fmt(rule['k'], rule['n'])}{prov}. Formula: matched pairs / (matched pairs + unpaired Preksha rules + "
          f"unpaired Pranav rules), paired one to one with the B1 equivalence rules. Preksha {rule['preksha']} "
          f"rules, Pranav {rule['pranav']} rules, {rule['pairs']} matched pair(s).", "",
          "Confusion table (rows Preksha, columns Pranav):", "",
          "| Preksha \\ Pranav | " + " | ".join(CATEGORIES) + " | total |",
          "|---|" + "---|" * (len(CATEGORIES) + 1)]
    cells = Counter((p, r) for _, p, r in b2["used"])
    for p in CATEGORIES:
        L.append(f"| {p} | " + " | ".join(str(cells[(p, r)]) for r in CATEGORIES)
                 + f" | {sum(cells[(p, r)] for r in CATEGORIES)} |")
    L.append("| total | " + " | ".join(str(sum(cells[(p, r)] for p in CATEGORIES)) for r in CATEGORIES)
             + f" | {len(b2['used'])} |")
    diff = [(s, p, r) for s, p, r in b2["used"] if p != r]
    L += ["", "Lines where the categories differ:", ""]
    if diff:
        L += ["| sheet_id | Preksha | Pranav |", "|---|---|---|"]
        L += [f"| {s} | {p} | {r} |" for s, p, r in diff]
    else:
        L.append("None.")
    L.append("")
    return L


def write_outputs(paths, md, pending_rows):
    out = Path(paths["out_md"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8", newline="\n")
    with open(paths["out_pending"], "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=EQUIV_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(pending_rows)


def run_cli(paths):
    try:
        md, pending_rows = run(paths)
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2
    write_outputs(paths, md, pending_rows)
    if not Path(paths["reconciled"]).exists():
        print(f"labels not committed yet: {rel(paths['reconciled'])} (B2 and B1-P written; B1 waits)",
              file=sys.stderr)
    print(f"wrote {rel(paths['out_md'])} and {rel(paths['out_pending'])} ({len(pending_rows)} pending)")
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
