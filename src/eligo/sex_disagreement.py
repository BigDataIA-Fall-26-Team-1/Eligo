"""Part 4 close-out: why sex agreement on the wide sample is low, and a hand-check sheet.

Reads the sex rows with outcome 'disagree' in reports/agreement_wide.csv, the LLM's sex rules for those trials
(line_category rule or low_confidence, as crosscheck uses) from data/rules_wide/<snapshot>/rules.parquet, the
line text and section from data/flat/<snapshot>/criteria_lines.parquet, and the matching outcomes from
reports/match_results_wide.csv. Each trial gets one cause, applied in this order:

    cohort      after polarity (crosscheck.SEX_RULE) the trial's sex rules imply both sexes
    all_whole   registry ALL, the rules imply one sex, no subgroup keyword in the rule lines
    all_sub     registry ALL, the rules imply one sex, a subgroup keyword in a rule line (SUBGROUP_RE)
    other       the registry gives one sex and the rules imply the other

Writes reports/sex_disagreement_wide.md (counts, examples, effect on matching) and
reports/sex_disagreement_check.md (20 trials for a person to judge; the judgment columns stay empty).
Read-only on every input.

Usage (from the repo root, real snapshot only):
    python src/eligo/sex_disagreement.py
"""

import collections
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from eligo.config import load_params, parse_args  # noqa: E402
from eligo.crosscheck import INCLUDED_CATEGORIES, SEX_RULE  # noqa: E402

SUBGROUP_TEXT = ("pregnan, lactat, breastfeed / breast feed / breast-feed, nursing, childbearing / child-bearing, "
                 "contracep, menopaus")
SUBGROUP_RE = re.compile(r"pregnan|lactat|breast-?\s?feed|nursing|child-?\s?bearing|contracep|menopaus", re.I)
CAUSES = [
    ("cohort", "1. Cohort lines: after polarity the LLM's sex rules imply both sexes"),
    ("all_whole", "2 (i). Registry ALL vs an LLM sex rule, line with no subgroup keyword"),
    ("all_sub", "2 (ii). Registry ALL vs an LLM sex rule, subgroup line (keyword list)"),
    ("other", "3. Other: the registry gives one sex, the LLM rules give the other"),
]
CHECK_ROWS, CHECK_FLOOR = 20, 2


def md5(s):
    return hashlib.md5(s.encode()).hexdigest()


def cell(s):
    """Text safe inside a Markdown table cell."""
    return (s or "").replace("|", "\\|").replace("\n", " ")


def implied_sexes(rules):
    """The sexes a trial admits according to its sex rules, after polarity."""
    return {SEX_RULE[(r["section"], r["value_text"])] for r in rules}


def classify(registry_value, rules):
    """One cause key from CAUSES for a disagreeing trial."""
    if len(implied_sexes(rules)) > 1:
        return "cohort"
    if registry_value == "ALL":
        return "all_sub" if any(SUBGROUP_RE.search(r["clean_text"] or "") for r in rules) else "all_whole"
    return "other"


def classify_all(disagreements, rules_by_trial):
    """disagreements: agreement_wide rows (nct_id, registry_value, llm_bound). -> rows with cause and sort key."""
    rows = []
    for d in disagreements:
        rs = rules_by_trial[d["nct_id"]]
        rows.append({"nct_id": d["nct_id"], "registry": d["registry_value"], "llm": d["llm_bound"],
                     "cause": classify(d["registry_value"], rs), "rules": rs,
                     "key": (md5(d["nct_id"]), d["nct_id"])})
    return rows


def group(rows):
    """{cause: rows in md5(nct_id), nct_id order} for every cause in CAUSES."""
    by = {k: [] for k, _ in CAUSES}
    for r in rows:
        by[r["cause"]].append(r)
    for k in by:
        by[k].sort(key=lambda r: r["key"])
    return by


def allocate(counts, total=CHECK_ROWS, floor=CHECK_FLOOR):
    """Rows per cause for the hand-check sheet: `floor` each, the rest in proportion (rounded down), any rows
    left over to the largest remainders (ties in CAUSES order). counts: {cause: n} in CAUSES order."""
    order = list(counts)
    alloc = {k: floor for k in order}
    rest = total - sum(alloc.values())
    n = sum(counts.values())
    shares = {k: rest * counts[k] / n for k in order}
    for k in order:
        alloc[k] += int(shares[k])
    left = total - sum(alloc.values())
    for k in sorted(order, key=lambda k: (-(shares[k] - int(shares[k])), order.index(k)))[:left]:
        alloc[k] += 1
    return alloc


def cohort_kinds(rows):
    """(trials whose rules name both sexes, trials whose rules name one sex on inclusion and exclusion lines)."""
    both = sum(1 for r in rows if len({x["value_text"] for x in r["rules"]}) > 1)
    return both, len(rows) - both


def _lines_text(r, sep="<br>"):
    return sep.join(f"line {x['line_no']} ({x['section']}, rule says {x['value_text']}): \"{cell(x['clean_text'])}\""
                    for x in r["rules"])


def _example_table(rs):
    out = ["| nct_id | registry | LLM (after polarity) | lines (section, rule value, full line text) |",
           "|---|---|---|---|"]
    out += [f"| {r['nct_id']} | {r['registry']} | {cell(r['llm'])} | {_lines_text(r)} |" for r in rs]
    return out


def _each(a, b):
    return f"{a} each" if a == b else f"{a} and {b}"


def render_report(rows, by, effect):
    """The text of reports/sex_disagreement_wide.md. effect: dict from matching_effect()."""
    total = len(rows)
    n = {k: len(by[k]) for k, _ in CAUSES}
    pair = collections.Counter(f"{r['registry']} vs {r['llm']}" for r in rows)
    sec2 = collections.Counter((r["cause"], x["section"]) for r in rows for x in r["rules"])
    total_lines = sum(len(r["rules"]) for r in rows)
    c_both, c_one = cohort_kinds(by["cohort"])
    md = ["# Wide sample: why sex agreement is 0.525", "",
          f"Source: the {total} sex rows with outcome `disagree` in `reports/agreement_wide.csv` (measured; snapshot "
          "20261201T0531Z, extraction prompt v1). Each row is one trial. For each, the LLM's sex rules (line_category "
          "rule or low_confidence, as the crosscheck uses) come from `data/rules_wide/20261201T0531Z/rules.parquet`, "
          "and the full line text and section from `data/flat/20261201T0531Z/criteria_lines.parquet`. Every count "
          "below is measured from those files; the cause rules are mine and are written out so they can be repeated. "
          "The files were only read.", "",
          f"Sex agreement on the wide sample is 362 / 689 = 0.525 (measured, `reports/agreement_wide.md`): 362 agree and "
          f"{total} disagree among the trials where the LLM wrote a sex rule. 8,600 trials have no sex limit on either "
          "side and 629 have a registry limit but no LLM rule; both are outside the rate.", "",
          "## How the crosscheck reads a sex rule (polarity)", "",
          "The LLM writes a sex rule as the sex the line names, in the line's section. The crosscheck turns it into the "
          "sex the trial admits (`SEX_RULE` in `src/eligo/crosscheck.py`): an inclusion \"female\" means FEMALE; an "
          "exclusion \"female\" means the trial excludes women, so MALE. A registry value of ALL with any LLM sex rule "
          "is a disagreement. So an exclusion line \"Females who are pregnant\" with a rule `sex = female` is read as "
          "\"this trial is male only\".", "",
          "## Causes", "",
          "Rules, applied in this order, so each row is counted once:", "",
          "1. **Cohort lines:** after polarity, the LLM's sex rules for the trial imply both sexes.",
          "2. **Registry ALL vs an LLM sex rule:** the registry says ALL and the LLM rules imply one sex. Split by the "
          "full text of the line(s):",
          "   - (i) no subgroup keyword in the line;",
          f"   - (ii) a subgroup line: the line contains one of these word stems (case ignored): {SUBGROUP_TEXT}.",
          "3. **Other:** the registry gives one sex and the LLM rules imply the other.", "",
          f"| cause | trials | share of {total} |", "|---|---|---|"]
    md += [f"| {label} | {n[k]} | {n[k] / total:.1%} |" for k, label in CAUSES]
    md += [f"| total | {sum(n.values())} | 100.0% |", "",
           "Registry value against the LLM's sex after polarity (measured):", "",
           "| registry vs LLM | trials |", "|---|---|"]
    md += [f"| {cell(k)} | {v} |" for k, v in pair.most_common()]
    md += ["", f"The {total} trials hold {total_lines} sex rules. By cause and section (measured):", "",
           "| cause | inclusion rules | exclusion rules |", "|---|---|---|"]
    md += [f"| {label.split(':')[0]} | {sec2[(k, 'inclusion')]} | {sec2[(k, 'exclusion')]} |" for k, label in CAUSES]
    md += ["", "What the split shows (a reading of the line texts, not a judgment of each trial):", "",
           f"- **2 (ii), {n['all_sub']} trials ({n['all_sub'] / total:.0%} of the disagreements).** "
           f"{sec2[('all_sub', 'exclusion')]} of their {sec2[('all_sub', 'exclusion')] + sec2[('all_sub', 'inclusion')]} "
           "sex rules are on exclusion lines about pregnant, breastfeeding or nursing women (\"Females who are pregnant "
           "or breastfeeding\"): the line excludes a subgroup of women, but the rule `sex = female` on an exclusion line "
           f"excludes all women. The other {sec2[('all_sub', 'inclusion')]} are on inclusion lines that set a condition "
           "for women who join (\"If female, is not pregnant or breastfeeding ...\", \"Female patients of childbearing "
           "potential must have negative pregnancy test ...\"), which the rule turns into \"women only\". In both, the "
           "rule is stricter than the line; the line is not stricter than the registry. Pregnancy itself is a separate "
           "field that matching leaves unknown.",
           f"- **2 (i), {n['all_whole']} trials.** These are the candidates for real \"text stricter than registry\" "
           "cases: lines such as \"Male sex\", \"Male participants only\", \"Be female.\" or \"Female sex and age 18 "
           "years or older.\" under a registry value of ALL. The keyword rule does not catch every subgroup, so this "
           "group also holds subgroup lines without a keyword (\"Males with hypogonadism\", \"CK levels > 3 x ULN in "
           "women over 70 years\", \"Women with positive blood human chorionic gonadotropin (hCG) ...\") and header "
           "lines (\"Female patient must:\"). All of them are listed below.",
           f"- **1, {n['cohort']} trials.** Two kinds, {_each(c_both, c_one)} (measured): rules that name both sexes, "
           "from lines giving per-sex values or arms (\"For men: 13.8 - 17.2 g/dL\" and \"For women: 12.1 - 15.1 "
           "g/dL\"; \"Female between 18 and 37 years old and male between 18 and 45 years old\"), and rules that name "
           "one sex on both inclusion and exclusion lines (\"Women aged between 18-50 ...\" and \"Women younger than 18 "
           "or older than 50 years.\"), where polarity reads the exclusion as the other sex. One sex rule per line "
           "cannot express either.",
           f"- **3, {n['other']} trials.** The registry gives one sex, and every sex rule here is on an exclusion line. "
           # The 13 / 2 split of cause 3 is a hand reading of its 15 line texts (15 December 2026): in all 15 the
           # rule names the trial's own sex, so no field tells the two kinds apart.
           "In 13 trials the line excludes a subgroup of the trial's own sex (\"Women who are pregnant or "
           "breastfeeding\", \"Women with untreated hyperparathyroidism.\" in FEMALE trials), which polarity turns into "
           "the other sex. In 2 the line excludes the other sex but the rule names the trial's own sex "
           "(\"Males will be excluded (hyperandrogenism is unique to females)\" and \"Not female\", both with rule "
           "value female).",
           "", "## Examples", "",
           "The first 3 trials of each cause in md5(nct_id) order (the order `src/eligo/sample_wide.py` uses).", ""]
    for k, label in CAUSES:
        md += [f"### {label}", ""] + _example_table(by[k][:3]) + [""]
    md += ["## Every trial of cause 2 (i)", "",
           f"All {n['all_whole']} trials, in md5(nct_id) order.", ""] + _example_table(by["all_whole"]) + [""]
    md += ["## Effect on matching (cause 2 (ii))", "",
           "Matching reads the LLM's sex rules, not the registry sex field (`_sex` in `src/eligo/match.py`; only "
           "line_category rule is matched). Measured from `reports/match_results_wide.csv` for the "
           f"{n['all_sub']} trials of cause 2 (ii), against the {effect['patients']} living Synthea patients:", "",
           f"- {effect['trials_with_rule']} of the trials have a sex rule that matching uses (line_category rule); the "
           "others have only low_confidence sex rules, which matching does not use (`data/rules_wide/.../rules.parquet`).",
           f"- {effect['sex_fail_pairs']:,} of their {effect['pairs']:,} patient x trial pairs have a failed sex rule.",
           f"- In {effect['only_sex_pairs']:,} pairs the sex rule is the only failed rule, so the sex rule alone makes "
           "the rollup excluded.", "",
           "So most of these pairs are excluded because a pregnancy or breastfeeding line became a whole-sex rule. "
           "Whether each such rule is wrong is for the hand check.", "",
           "## What this does not say", "",
           "- Which side is right for each trial. That needs a person to read the trial; 20 trials are set out for "
           "that in `reports/sex_disagreement_check.md`.", ""]
    return "\n".join(md)


def render_check(by):
    """The text of reports/sex_disagreement_check.md: CHECK_ROWS trials, judgment columns empty."""
    n = {k: len(by[k]) for k, _ in CAUSES}
    alloc = allocate(n)
    labels = dict(CAUSES)
    pick = [r for k, _ in CAUSES for r in by[k][:alloc[k]]]
    chk = ["# Sex disagreements: hand-check sheet (wide sample)", "",
           "For a person to fill in. The two right-hand columns are empty on purpose; Claude did not judge these rows.",
           "",
           f"Source: the {sum(n.values())} sex `disagree` rows of `reports/agreement_wide.csv`, grouped into causes as in "
           "`reports/sex_disagreement_wide.md` (rules, sections and line texts from "
           "`data/rules_wide/20261201T0531Z/rules.parquet` and `data/flat/20261201T0531Z/criteria_lines.parquet`).", "",
           f"Selection rule (deterministic): {CHECK_ROWS} rows. Each cause (1, 2 (i), 2 (ii), 3) gets {CHECK_FLOOR} "
           f"rows; the other {CHECK_ROWS - CHECK_FLOOR * len(CAUSES)} are shared "
           "in proportion to the number of rows per cause, rounded down, and any row left over goes to the largest "
           "remainder. Within a cause, rows are taken in md5(nct_id) order, then nct_id. Result: "
           + ", ".join(f"{label.split(':')[0]} {alloc[k]} of {n[k]}" for k, label in CAUSES) + ".", "",
           "\"LLM (after polarity)\" is the sex the crosscheck reads from the LLM's rules: an exclusion rule "
           "`sex = female` reads as MALE. \"section\" and \"line text\" give every sex rule of the trial.", "",
           "| # | cause | nct_id | registry | LLM (after polarity) | section | line text | who is right (registry / LLM / "
           "both partly) | note |",
           "|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(pick, 1):
        secs = "<br>".join(f"line {x['line_no']}: {x['section']} ({x['value_text']})" for x in r["rules"])
        texts = "<br>".join(f"line {x['line_no']}: \"{cell(x['clean_text'])}\"" for x in r["rules"])
        cause = labels[r["cause"]].split(":")[0]
        chk.append(f"| {i} | {cause} | {r['nct_id']} | {r['registry']} | {cell(r['llm'])} | {secs} | {texts} | | |")
    return "\n".join(chk) + "\n"


def load(con, reports, flat, rules_path):
    """-> (disagreement rows, {nct_id: sex rules with line text}) from the files named in the module docstring."""
    with open(reports / "agreement_wide.csv", newline="", encoding="utf-8") as f:
        dis = [r for r in csv.DictReader(f) if r["field"] == "sex" and r["outcome"] == "disagree"]
    con.execute("CREATE TEMP TABLE dis_ids(nct_id VARCHAR)")
    con.executemany("INSERT INTO dis_ids VALUES (?)", [[i] for i in sorted({r["nct_id"] for r in dis})])
    cats = ", ".join(f"'{c}'" for c in INCLUDED_CATEGORIES)
    cur = con.execute(f"""
        SELECT r.nct_id, r.line_no, r.rule_index, r.section, r.value_text, r.source_span, r.line_category,
               c.clean_text, c.section_qualifier
        FROM read_parquet('{rules_path.as_posix()}') r
        JOIN dis_ids USING (nct_id)
        LEFT JOIN read_parquet('{(flat / 'criteria_lines.parquet').as_posix()}') c
          ON c.nct_id = r.nct_id AND c.line_no = r.line_no
        WHERE r.field = 'sex' AND r.line_category IN ({cats})
        ORDER BY r.nct_id, r.line_no, r.rule_index""")
    cols = [d[0] for d in cur.description]
    by = collections.defaultdict(list)
    for row in cur.fetchall():
        rec = dict(zip(cols, row))
        by[rec["nct_id"]].append(rec)
    return dis, by


def matching_effect(con, reports, rules_path, nct_ids):
    """Counts for the trials in nct_ids from match_results_wide.csv and the wide rules."""
    con.execute("CREATE TEMP TABLE effect_ids(nct_id VARCHAR)")
    con.executemany("INSERT INTO effect_ids VALUES (?)", [[i] for i in sorted(nct_ids)])
    results = (reports / "match_results_wide.csv").as_posix()
    pairs, sex_fail, only_sex = con.execute(f"""
        WITH f AS (
          SELECT patient_id, nct_id,
                 sum(CASE WHEN outcome = 'fail' THEN 1 ELSE 0 END) AS nf,
                 sum(CASE WHEN outcome = 'fail' AND field = 'sex' THEN 1 ELSE 0 END) AS nsex
          FROM read_csv('{results}', all_varchar = true) JOIN effect_ids USING (nct_id)
          GROUP BY patient_id, nct_id)
        SELECT count(*), count(*) FILTER (WHERE nsex > 0), count(*) FILTER (WHERE nsex > 0 AND nf = nsex)
        FROM f""").fetchone()
    patients = con.execute(f"SELECT count(DISTINCT patient_id) FROM read_csv('{results}', all_varchar = true)"
                           ).fetchone()[0]
    with_rule = con.execute(f"""
        SELECT count(DISTINCT nct_id) FROM read_parquet('{rules_path.as_posix()}') JOIN effect_ids USING (nct_id)
        WHERE field = 'sex' AND line_category = 'rule'""").fetchone()[0]
    return {"pairs": pairs, "sex_fail_pairs": sex_fail, "only_sex_pairs": only_sex, "patients": patients,
            "trials_with_rule": with_rule}


def main():
    args = parse_args(lambda ap: None)
    params = load_params(fixture=args.fixture)
    if params["data"]["use_fixture"]:
        sys.exit("sex_disagreement runs on the real snapshot only (the wide sample)")
    import duckdb
    reports = REPO_ROOT / params["paths"]["reports"]
    snapshot_id = json.loads((reports / "manifest.json").read_text())["snapshot_id"]
    flat = REPO_ROOT / params["paths"]["flat"] / snapshot_id
    rules_path = REPO_ROOT / (params["paths"]["rules"] + "_wide") / snapshot_id / "rules.parquet"
    con = duckdb.connect()
    dis, rules_by_trial = load(con, reports, flat, rules_path)
    rows = classify_all(dis, rules_by_trial)
    by = group(rows)
    effect = matching_effect(con, reports, rules_path, {r["nct_id"] for r in by["all_sub"]})
    (reports / "sex_disagreement_wide.md").write_text(render_report(rows, by, effect), encoding="utf-8", newline="\n")
    (reports / "sex_disagreement_check.md").write_text(render_check(by), encoding="utf-8", newline="\n")
    print(json.dumps({"disagreements": len(rows), "causes": {k: len(v) for k, v in by.items()},
                      "check_rows": allocate({k: len(v) for k, v in by.items()}), "effect": effect}))


if __name__ == "__main__":
    main()
