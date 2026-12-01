"""Part 2: flatten the raw snapshot into five Parquet tables.

Reads every page of the snapshot named in reports/manifest.json and writes:
    trials, conditions, mesh, sites, criteria_lines   (data/flat/<snapshot_id>/*.parquet)
plus reports/flatten_stats.json (row counts, lossless-check failures, age parsing).

Contact details of people (location contacts, central contacts, officials)
are never read: they are not needed for screening.

Usage (from the repo root):
    python src/eligo/flatten.py
"""

import hashlib
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402

# ---------- pure helpers (unit-tested in tests/test_flatten.py) ----------

AGE_UNITS = {"year": 1.0, "month": 1 / 12, "week": 7 / 365.25, "day": 1 / 365.25,
             "hour": 1 / 8766, "minute": 1 / 525960}
AGE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s+([A-Za-z]+?)s?\s*$")
HEADING_RE = re.compile(
    r"^(?P<pre>[a-z][a-z /&,()-]{0,40}?\s+)?(?P<sec>inclusion|exclusion)"
    r"(?P<crit>\s+criteria)?(?P<post>\s+(?:for|in|of)\s+[a-z][a-z /&,()-]{0,40}?)?\s*:?\s*$")
ESCAPE_RE = re.compile(r"\\([^\w\s])")          # markdown escapes such as \> \< \[ \&
MARKER_RE = re.compile(r"^\s*(?:[*\-\u2022\u25cf\u25aa]|\(?\d+[.)])\s+")
HEAD_MARKER_RE = re.compile(r"^\s*(?:[*\-\u2022\u25cf\u25aa]+\s*|\(?\d+[.)]\s+)")


def parse_age(raw):
    """'18 Years' -> (18.0, 'year'); None -> (None, None); unparseable -> (None, 'unparsed')."""
    if raw is None:
        return None, None
    m = AGE_RE.match(raw)
    if not m:
        return None, "unparsed"
    unit = m.group(2).lower()
    if unit not in AGE_UNITS:
        return None, "unparsed"
    return round(float(m.group(1)) * AGE_UNITS[unit], 4), unit


def normalize_heading(line):
    """Fold a possible heading to plain lowercase ASCII-like text: undo markdown
    escapes and bold, drop a leading bullet or number, NFKC (full-width colon -> ':'),
    and map Turkish dotted/dotless i to plain i."""
    t = ESCAPE_RE.sub(r"\1", line).replace("**", "")
    t = HEAD_MARKER_RE.sub("", t)
    t = unicodedata.normalize("NFKC", t).replace("\u0130", "I").replace("\u0131", "i")
    t = t.lower().replace("\u0307", "")
    return t.strip()


NON_INCLUSION_RE = re.compile(r"\bnon[\s-]*inclusion\b")
CRITERIA_FOR_RE = re.compile(r"^criteria\s+(?:for|of)\s+(inclusion|exclusion)\b")


def heading_info(line):
    """Return (section, qualifier) if the line is an inclusion/exclusion heading, else None.
    'Caregiver Inclusion Criteria:'  -> ('inclusion', 'caregiver')
    'Non-inclusion criteria:'        -> ('exclusion', 'non-inclusion')   (French usage)
    'No exclusion criteria'          -> ('exclusion', 'none_declared')   (a statement)"""
    t = normalize_heading(line)
    if len(t) > 80:
        return None
    non_inclusion = bool(NON_INCLUSION_RE.search(t))
    t = NON_INCLUSION_RE.sub("exclusion", t)
    t = CRITERIA_FOR_RE.sub(r"\1 criteria", t)
    m = HEADING_RE.match(t)
    if not m:
        return None
    if not m.group("crit") and (m.group("pre") or m.group("post")):
        return None  # "Exclusion of pregnancy" is a criterion, not a heading
    pre = (m.group("pre") or "").strip()
    if pre == "no":
        return m.group("sec"), "none_declared"
    qual = " ".join(x for x in (pre, (m.group("post") or "").strip()) if x)
    if non_inclusion:
        qual = " ".join(x for x in ("non-inclusion", qual) if x)
    return m.group("sec"), qual or None

def line_kind(line):
    t = line.strip()
    if not t:
        return "blank"
    if heading_info(line):
        return "heading"
    if re.match(r"^\*\s", t):
        return "nested_star" if line[:1] in (" ", "\t") else "star"
    if re.match(r"^[-\u2022\u25cf\u25aa]\s", t):
        return "other_bullet"
    if re.match(r"^\(?\d+[.)]\s", t):
        return "numbered"
    return "plain_text"


def clean_line(line):
    """Remove markdown escapes and the leading bullet or number; keep the words."""
    return MARKER_RE.sub("", ESCAPE_RE.sub(r"\1", line)).strip()


def split_criteria(nct_id, text):
    """Every line becomes a row, blanks included, so joining raw_text with '\\n'
    reproduces the original text exactly (the lossless check)."""
    rows, section, qualifier, parent = [], "none", None, None
    for i, line in enumerate(text.split("\n"), start=1):
        kind = line_kind(line)
        if kind == "heading":
            section, qualifier = heading_info(line)
            parent = None
        elif kind in ("star", "numbered", "other_bullet", "plain_text"):
            parent = i
        rows.append({
            "nct_id": nct_id, "line_no": i, "section": section,
            "section_qualifier": qualifier, "kind": kind,
            "depth": 1 if kind == "nested_star" else 0,
            "parent_line_no": parent if kind == "nested_star" else None,
            "raw_text": line,
            "clean_text": "" if kind in ("blank", "heading") else clean_line(line),
        })
    return rows


def get(o, path):
    for k in path.split("."):
        if not isinstance(o, dict):
            return None
        o = o.get(k)
    return o


def extract_study(study, snapshot_id, source_page, source_index):
    """One raw study -> rows for all five tables, plus per-study check results."""
    nct = get(study, "protocolSection.identificationModule.nctId")
    elig = get(study, "protocolSection.eligibilityModule") or {}
    criteria = elig.get("eligibilityCriteria") or ""
    min_raw, max_raw = elig.get("minimumAge"), elig.get("maximumAge")
    min_y, min_unit = parse_age(min_raw)
    max_y, max_unit = parse_age(max_raw)
    lines = split_criteria(nct, criteria) if criteria else []
    lossless = "\n".join(r["raw_text"] for r in lines) == criteria if criteria else True

    trial = {
        "nct_id": nct,
        "brief_title": get(study, "protocolSection.identificationModule.briefTitle"),
        "official_title": get(study, "protocolSection.identificationModule.officialTitle"),
        "overall_status": get(study, "protocolSection.statusModule.overallStatus"),
        "study_type": get(study, "protocolSection.designModule.studyType"),
        "phases": get(study, "protocolSection.designModule.phases"),
        "sex": elig.get("sex"),
        "healthy_volunteers": elig.get("healthyVolunteers"),
        "std_ages": elig.get("stdAges"),
        "min_age_raw": min_raw, "max_age_raw": max_raw,
        "min_age_years": min_y, "max_age_years": max_y,
        "max_age_unbounded": max_raw is None,
        "last_update_post_date": get(study, "protocolSection.statusModule.lastUpdatePostDateStruct.date"),
        "has_criteria": bool(criteria.strip()),
        "criteria_sha256": hashlib.sha256(criteria.encode()).hexdigest() if criteria else None,
        "snapshot_id": snapshot_id, "source_page": source_page, "source_index": source_index,
    }
    conditions = [{"nct_id": nct, "position": i, "condition": c}
                  for i, c in enumerate(get(study, "protocolSection.conditionsModule.conditions") or [])]
    mesh = []
    for rel, key in (("condition", "meshes"), ("ancestor", "ancestors")):
        for m in get(study, f"derivedSection.conditionBrowseModule.{key}") or []:
            mesh.append({"nct_id": nct, "mesh_id": m.get("id"), "term": m.get("term"), "relation": rel})
    sites = []
    for i, loc in enumerate(get(study, "protocolSection.contactsLocationsModule.locations") or []):
        geo = loc.get("geoPoint") or {}
        sites.append({"nct_id": nct, "position": i, "facility": loc.get("facility"),
                      "city": loc.get("city"), "state": loc.get("state"), "zip": loc.get("zip"),
                      "country": loc.get("country"), "site_status": loc.get("status"),
                      "lat": geo.get("lat"), "lon": geo.get("lon")})
    checks = {"lossless": lossless, "min_unit": min_unit, "max_unit": max_unit,
              "top_modules": sorted((study.get("protocolSection") or {}).keys())}
    return trial, conditions, mesh, lines, sites, checks


# ---------- Parquet writing ----------

def schemas():
    import pyarrow as pa
    s, i, f, b = pa.string(), pa.int32(), pa.float64(), pa.bool_()
    return {
        "trials": pa.schema([("nct_id", s), ("brief_title", s), ("official_title", s),
                             ("overall_status", s), ("study_type", s), ("phases", pa.list_(s)),
                             ("sex", s), ("healthy_volunteers", b), ("std_ages", pa.list_(s)),
                             ("min_age_raw", s), ("max_age_raw", s), ("min_age_years", f),
                             ("max_age_years", f), ("max_age_unbounded", b),
                             ("last_update_post_date", s), ("has_criteria", b),
                             ("criteria_sha256", s), ("snapshot_id", s), ("source_page", s),
                             ("source_index", i)]),
        "conditions": pa.schema([("nct_id", s), ("position", i), ("condition", s)]),
        "mesh": pa.schema([("nct_id", s), ("mesh_id", s), ("term", s), ("relation", s)]),
        "criteria_lines": pa.schema([("nct_id", s), ("line_no", i), ("section", s),
                                     ("section_qualifier", s), ("kind", s),
                                     ("depth", i), ("parent_line_no", i), ("raw_text", s),
                                     ("clean_text", s)]),
        "sites": pa.schema([("nct_id", s), ("position", i), ("facility", s), ("city", s),
                            ("state", s), ("zip", s), ("country", s), ("site_status", s),
                            ("lat", f), ("lon", f)]),
    }


def main():
    import pyarrow as pa
    import pyarrow.parquet as pq

    args = parse_args()
    params = load_params(fixture=args.fixture)
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    raw = REPO_ROOT / params["paths"]["raw"] / snapshot_id
    out = REPO_ROOT / params["paths"]["flat"] / snapshot_id
    out.mkdir(parents=True, exist_ok=True)

    sch = schemas()
    writers = {name: pq.ParquetWriter(out / f"{name}.parquet", sc) for name, sc in sch.items()}
    counts, lossless_fail, units, modules = Counter(), [], Counter(), Counter()
    t0 = time.time()
    pages = sorted(raw.glob("page_*.json"))
    for n, page in enumerate(pages, start=1):
        batch = {name: [] for name in sch}
        for idx, study in enumerate(json.loads(page.read_bytes()).get("studies", [])):
            trial, conds, mesh, lines, sites, chk = extract_study(study, snapshot_id, page.name, idx)
            batch["trials"].append(trial)
            batch["conditions"] += conds
            batch["mesh"] += mesh
            batch["criteria_lines"] += lines
            batch["sites"] += sites
            if not chk["lossless"]:
                lossless_fail.append(trial["nct_id"])
            units[("min", chk["min_unit"])] += 1
            units[("max", chk["max_unit"])] += 1
            modules.update(chk["top_modules"])
        for name, rows in batch.items():
            if rows:
                writers[name].write_table(pa.Table.from_pylist(rows, schema=sch[name]))
            counts[name] += len(rows)
        if n % 50 == 0 or n == len(pages):
            print(f"page {n}/{len(pages)}  trials so far: {counts['trials']}")
    for w in writers.values():
        w.close()

    stats = {
        "snapshot_id": snapshot_id,
        "pages_read": len(pages),
        "seconds": round(time.time() - t0, 1),
        "rows": dict(counts),
        "lossless_failures": len(lossless_fail),
        "lossless_failure_examples": lossless_fail[:20],
        "age_units": {f"{side}:{unit}": c for (side, unit), c in sorted(units.items(), key=str)},
        "protocol_modules_seen": dict(modules),
    }
    (reports / "flatten_stats.json").write_text(json.dumps(stats, indent=2))
    print(json.dumps({k: stats[k] for k in ("rows", "lossless_failures", "seconds")}, indent=2))
    if lossless_fail:
        sys.exit(f"{len(lossless_fail)} trials failed the lossless check; see reports/flatten_stats.json")


if __name__ == "__main__":
    main()
