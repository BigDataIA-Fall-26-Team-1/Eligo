"""Part 6, data layer: read-only access to Eligo's files for the MCP tools.

Nothing here writes a file and nothing here decides eligibility. Matching is eligo.match.match(),
unchanged. Every function returns plain dicts shaped like the output models in mcp_contracts.py
(without snapshot_id and call_id, which the tools add).

Files read (normal mode; --fixture swaps each for the committed or generated fixture file):
    data/flat/<snapshot>/trials, conditions, mesh, sites, criteria_lines .parquet
    mcp.rules_paths (default data/rules/<snapshot>/rules.parquet)
    reports/coverage.csv, reports/manifest.json
    data/patients/csv/patients.csv, conditions.csv, observations.csv (lab results; the fixture has none)
    patients.lab_mapping (mappings/labs_v1.csv): lab_range matching, exactly as match.py main() does it
    patients.conditions_mapping (mappings/conditions_v1.csv): condition labels and patient summaries
    patients.match_mapping (mappings/conditions_v2_expanded.csv): matching (Part 3 ontology)

Three small pieces are copied from demo_data.py instead of imported (demo_data imports pandas, which the
server does not need); tests/test_mcp_data.py checks each copy gives the same answer as the original:
manual_review (add_manual_review), condition_labels (condition_options), inline_patient (form_patient).
"""

import csv
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from eligo import match as m
from eligo.config import REPO_ROOT, load_params

LINE_COLUMNS = ("nct_id", "line_no", "section", "section_qualifier", "kind", "depth", "parent_line_no",
                "raw_text", "clean_text")
RULE_KEY = ("nct_id", "line_no", "rule_index")


class UnknownConditionLabel(ValueError):
    """An inline patient named a condition that is not a description in the mapping."""

    def __init__(self, unknown, allowed):
        self.unknown, self.allowed = sorted(unknown), sorted(allowed)
        super().__init__(f"unknown condition label(s) {self.unknown}; allowed: {self.allowed}")


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _query(sql, args=()):
    import duckdb
    cur = duckdb.connect().execute(sql, list(args))
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def _parquet(path):
    """A path for DuckDB's read_parquet, with forward slashes (Windows paths work too)."""
    return Path(path).as_posix().replace("'", "''")


def resolve_paths(params):
    """Every file the server reads, as absolute Paths. Fixture paths follow extract.py and match.py."""
    fixture = params["data"]["use_fixture"]
    fx = params["data"]["fixture_dir"]
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    if fixture:
        rules_paths = [REPO_ROOT / fx / "out" / "rules" / snapshot_id / "rules.parquet"]
        patients_dir = REPO_ROOT / fx / "patients"
    else:
        rules_paths = [REPO_ROOT / p for p in params["mcp"]["rules_paths"]]
        patients_dir = REPO_ROOT / params["patients"]["dir"]
    return {
        "snapshot_id": snapshot_id,
        "flat": REPO_ROOT / params["paths"]["flat"] / snapshot_id,
        "coverage": reports / "coverage.csv",
        "rules": rules_paths,
        "patients": patients_dir / "patients.csv",
        "conditions": patients_dir / "conditions.csv",
        "observations": patients_dir / "observations.csv",
        "mapping": REPO_ROOT / params["patients"]["conditions_mapping"],
        "lab_mapping": REPO_ROOT / params["patients"]["lab_mapping"],
        "match_mapping": REPO_ROOT / params["patients"]["match_mapping"],
    }


# ---------------------------------------------------------------- copies of demo_data.py helpers

def manual_review(lines_in, rule_lines, not_a_criterion_lines):
    """Same formula as demo_data.add_manual_review."""
    return lines_in - rule_lines - not_a_criterion_lines


def condition_labels(mapping_rows):
    """Same as demo_data.condition_options: mapping description -> sorted SNOMED codes."""
    opts = defaultdict(set)
    for r in mapping_rows:
        opts[r["description"].strip()].add(r["snomed_code"].strip())
    return {k: sorted(v) for k, v in sorted(opts.items())}


def inline_patient(age_years, sex, current, past, labels, ref, pid="new-patient"):
    """Same as demo_data.form_patient, plus a check that every label is in the mapping."""
    unknown = (set(current) | set(past)) - set(labels)
    if unknown:
        raise UnknownConditionLabel(unknown, labels)
    if not 0 <= age_years <= 120:
        raise ValueError("age must be between 0 and 120")
    birth = date(ref.year - age_years, ref.month, ref.day)
    patient = {"Id": pid, "BIRTHDATE": birth.isoformat(), "DEATHDATE": "",
               "GENDER": {"male": "M", "female": "F"}.get(sex, "")}
    conds = []
    for label, stop in [(c, "") for c in current] + [(c, ref.isoformat()) for c in past]:
        for code in labels[label]:
            conds.append({"PATIENT": pid, "CODE": code, "STOP": stop})
    return patient, conds


# ---------------------------------------------------------------- the data layer

class EligoData:
    """Loads the small files once; reads the large Parquet tables per call with DuckDB."""

    labs = None   # set in __init__; None (no lab results) for a subclass that builds its own rows

    def __init__(self, params=None, fixture=False):
        self.params = params or load_params(fixture=fixture)
        self.paths = resolve_paths(self.params)
        self.snapshot_id = self.paths["snapshot_id"]
        self.ref = date.fromisoformat(str(self.params["patients"]["reference_date"]))
        mcp = self.params["mcp"]
        self.defaults = {k: mcp[k] for k in ("criteria_page_size", "criteria_page_max", "search_limit",
                                              "search_limit_max", "include_reasons")}

        self.coverage_rows = _read_csv(self.paths["coverage"])
        self.extracted = sorted({r["nct_id"] for r in self.coverage_rows})
        self._cov = m.trial_coverage(self.coverage_rows)
        self._nac = Counter(r["nct_id"] for r in self.coverage_rows if r["category"] == "not_a_criterion")
        self._line_cat = {(r["nct_id"], int(r["line_no"])): (r["category"], r["detail"] or None)
                          for r in self.coverage_rows}

        self.rules = self._load_rules(self.paths["rules"], self.paths["flat"] / "criteria_lines.parquet")
        self.mapping = m.load_mapping(self.paths["match_mapping"])
        self.mapping_rows = _read_csv(self.paths["mapping"])
        self.labels = condition_labels(self.mapping_rows)
        self._description = {r["snomed_code"].strip(): r["description"].strip() for r in self.mapping_rows}
        self.patients = {p["Id"]: p for p in _read_csv(self.paths["patients"])}
        wanted = set().union(*(v["codes"] for v in self.mapping.values())) if self.mapping else set()
        # Only the mapped codes are kept, as in match.py: no other condition of any patient is held.
        self.conditions = [c for c in _read_csv(self.paths["conditions"]) if c["CODE"] in wanted]
        # Lab results, loaded as match.py main() loads them: only the mapped LOINCs are kept. None when
        # observations.csv is absent (the fixture), so lab rules stay unknown as in the prototype. A typed-in
        # patient has no results here, so their lab rules are unknown with the "no result" reason.
        self.labs = m.load_labs(self.paths["lab_mapping"], self.paths["observations"], self.ref,
                                self.params["patients"]["lab_max_age_days"])
        self._extracted_lines = self._load_lines(self.extracted)

    # ---------- loading

    @staticmethod
    def _load_rules(paths, criteria_lines=None):
        """Rules from every file in paths. With criteria_lines (as the server loads them), each rule gets its
        line_text through match.load_rules, the loader match.py uses, so match_patient and the API match exactly
        as the pipeline does; a rule with no criteria line is an error."""
        rules = []
        for p in paths:
            if not p.exists():
                raise FileNotFoundError(f"rules file not found: {p}")
            if criteria_lines is None:
                rules += _query(f"SELECT * FROM read_parquet('{_parquet(p)}')")
            else:
                rules += m.load_rules(p, criteria_lines)
        keys = Counter(tuple(r[k] for k in RULE_KEY) for r in rules)
        dupes = [k for k, n in keys.items() if n > 1]
        if dupes:
            raise ValueError(f"the same rule appears in more than one rules file, e.g. {dupes[0]}")
        return rules

    def _load_lines(self, nct_ids):
        if not nct_ids:
            return {}
        rows = _query(f"SELECT {', '.join(LINE_COLUMNS)} FROM read_parquet('{_parquet(self.paths['flat'] / 'criteria_lines.parquet')}') "
                      "WHERE nct_id IN (SELECT unnest(?::VARCHAR[])) ORDER BY nct_id, line_no", [list(nct_ids)])
        out = defaultdict(list)
        for r in rows:
            out[r["nct_id"]].append(r)
        return dict(out)

    def _table(self, name, nct_id, columns="*", order=""):
        path = _parquet(self.paths["flat"] / f"{name}.parquet")
        return _query(f"SELECT {columns} FROM read_parquet('{path}') WHERE nct_id = ? {order}", [nct_id])

    # ---------- trials

    def trial_exists(self, nct_id):
        return bool(self._table("trials", nct_id, "nct_id"))

    def is_extracted(self, nct_id):
        return nct_id in self._cov

    def coverage_summary(self, nct_id):
        if not self.is_extracted(nct_id):
            return None
        k, nac = self._cov[nct_id], self._nac[nct_id]
        return {"lines_in": k["lines_in"], "rule_lines": k["rule_lines"],
                "low_confidence_lines": k["low_confidence_lines"], "declined_lines": k["declined_lines"],
                "triaged_lines": k["triaged_lines"], "refused_lines": k["refused_lines"],
                "not_a_criterion_lines": nac,
                "manual_review_lines": manual_review(k["lines_in"], k["rule_lines"], nac)}

    def trial(self, nct_id):
        """get_trial data, or None if the trial is not in the snapshot."""
        rows = self._table("trials", nct_id)
        if not rows:
            return None
        t = rows[0]
        keep = ("nct_id", "brief_title", "official_title", "overall_status", "study_type", "sex",
                "healthy_volunteers", "min_age_raw", "max_age_raw", "min_age_years", "max_age_years",
                "max_age_unbounded", "last_update_post_date", "has_criteria")
        out = {k: t[k] for k in keep}
        out["phases"] = list(t["phases"] or [])
        out["std_ages"] = list(t["std_ages"] or [])
        out["conditions"] = [r["condition"] for r in self._table("conditions", nct_id, "condition", "ORDER BY position")]
        out["mesh_conditions"] = [{"mesh_id": r["mesh_id"], "term": r["term"]} for r in
                                  self._table("mesh", nct_id, "mesh_id, term", "AND relation = 'condition'")]
        out["n_sites"] = self._table("sites", nct_id, "count(*) AS n")[0]["n"]
        out["extraction_status"] = "extracted" if self.is_extracted(nct_id) else "not_extracted"
        return out

    def criteria(self, nct_id, section=None, include_non_criteria=False, include_raw=False, limit=None, offset=0):
        """get_criteria data. The caller has checked that the trial exists and that limit is allowed."""
        limit = limit or self.defaults["criteria_page_size"]
        lines = self._extracted_lines.get(nct_id)
        if lines is None:
            lines = self._load_lines([nct_id]).get(nct_id, [])
        if section is not None:
            lines = [r for r in lines if r["section"] == section]
        if not include_non_criteria:
            lines = [r for r in lines if r["kind"] not in ("heading", "blank")]
        page = lines[offset:offset + limit]
        out = []
        for r in page:
            cat, detail = self._line_cat.get((nct_id, r["line_no"]), (None, None))
            out.append({"line_no": r["line_no"], "section": r["section"], "section_qualifier": r["section_qualifier"],
                        "kind": r["kind"], "depth": r["depth"], "parent_line_no": r["parent_line_no"],
                        "text": r["clean_text"], "raw_text": r["raw_text"] if include_raw else None,
                        "category": cat, "category_detail": detail})
        return {"nct_id": nct_id, "extraction_status": "extracted" if self.is_extracted(nct_id) else "not_extracted",
                "coverage": self.coverage_summary(nct_id), "total_lines": len(lines), "offset": offset,
                "limit": limit, "has_more": offset + limit < len(lines), "lines": out}

    def rules_for(self, nct_id, line_category="rule"):
        """get_rules data (rules from every file in mcp.rules_paths)."""
        rs = sorted((r for r in self.rules if r["nct_id"] == nct_id
                     and (line_category == "all" or r["line_category"] == line_category)),
                    key=lambda r: (r["line_no"], r["rule_index"]))
        fields = ("line_no", "rule_index", "section", "section_qualifier", "field", "op", "value_number",
                  "value_text", "unit", "item", "window", "source_span", "confidence", "value_years",
                  "line_category")
        any_rule = next((r for r in self.rules if r["nct_id"] == nct_id), None)
        return {"nct_id": nct_id, "extraction_status": "extracted" if self.is_extracted(nct_id) else "not_extracted",
                "prompt_version": any_rule["prompt_version"] if any_rule else None,
                "model_id": any_rule["model_id"] if any_rule else None,
                "n_rules": len(rs), "rules": [{k: r[k] for k in fields} for r in rs]}

    # ---------- patients

    def patient(self, patient_id):
        return self.patients.get(patient_id)

    def patient_summary(self, patient_id):
        """get_patient_summary data. The caller has checked the patient exists and is alive."""
        p = self.patients[patient_id]
        codes = m.patient_codes(self.conditions, set(self._description)).get(patient_id, {})
        return {"patient_id": patient_id, "short_id": patient_id[:8],
                "age_years": m.completed_units(date.fromisoformat(p["BIRTHDATE"]), self.ref, "years"),
                "sex": {"M": "male", "F": "female"}.get(p.get("GENDER"), "unknown"),
                "reference_date": self.ref.isoformat(),
                "mapped_conditions": [{"snomed_code": c, "description": self._description[c], "active": a}
                                      for c, a in sorted(codes.items())]}

    def build_inline_patient(self, age_years, sex, current, past):
        return inline_patient(age_years, sex, current, past, self.labels, self.ref)

    # ---------- matching

    def match(self, patient, conditions, nct_id=None, include_reasons=None):
        """match_patient data: eligo.match.match() for one patient, unchanged, plus coverage and evidence."""
        if include_reasons is None:
            include_reasons = self.defaults["include_reasons"]
        rules, coverage = self.rules, self.coverage_rows
        if nct_id is not None:
            rules = [r for r in rules if r["nct_id"] == nct_id]
            coverage = [r for r in coverage if r["nct_id"] == nct_id]
        results, summary = m.match([patient], conditions, rules, self.mapping, coverage, self.ref, self.labs)
        by_trial = defaultdict(list)
        for r in results:
            by_trial[r["nct_id"]].append({k: r[k] for k in ("line_no", "rule_index", "field", "outcome",
                                                             "reason", "source_span")})
        trials = []
        for s in summary:
            cov = self.coverage_summary(s["nct_id"])
            trials.append({"nct_id": s["nct_id"], "rollup": s["rollup"], "n_pass": s["n_pass"],
                           "n_fail": s["n_fail"], "n_unknown": s["n_unknown"],
                           "rules_evaluated": s["rules_evaluated"], "coverage": cov,
                           "evidence": f"{s['rules_evaluated']} rules checked; "
                                       f"{cov['manual_review_lines']} lines need manual review",
                           "rule_results": by_trial[s["nct_id"]] if include_reasons else None})
        return {"reference_date": self.ref.isoformat(), "n_trials": len(trials),
                "rollup_counts": dict(Counter(t["rollup"] for t in trials)), "trials": trials}

    # ---------- search

    def search(self, query, section=None, nct_ids=None, limit=None):
        """search_criteria data: every word of the query in clean_text, case-insensitive, extracted trials only."""
        limit = limit or self.defaults["search_limit"]
        words = query.lower().split()
        hits = []
        for nct in (nct_ids or self.extracted):
            for r in self._extracted_lines.get(nct, []):
                text = r["clean_text"] or ""
                if section is not None and r["section"] != section:
                    continue
                if text and all(w in text.lower() for w in words):
                    hits.append({"nct_id": nct, "line_no": r["line_no"], "section": r["section"], "text": text,
                                 "category": self._line_cat.get((nct, r["line_no"]), (None, None))[0]})
        return {"query": query, "scope": "extracted", "n_hits": min(len(hits), limit),
                "truncated": len(hits) > limit, "hits": hits[:limit]}
