"""Writes the constructed brat fixture for tests/test_eval_chia.py (not committed; output is)."""
import csv, json, sys
from pathlib import Path

root = Path(sys.argv[1])
brat = root / "brat" / "without_scope"
brat.mkdir(parents=True, exist_ok=True)


def write(nct, part, lines, ents, rels, crlf=False):
    """ents: [(id, type, line index, substring or [substrings])]; rels: [(id, type, arg1, arg2)]."""
    eol = "\r\n" if crlf else "\n"
    text = eol.join(lines) + eol
    starts, pos = [], 0
    for l in lines:
        starts.append(pos)
        pos += len(l) + len(eol)
    ann = []
    for eid, typ, li, sub in ents:
        subs = sub if isinstance(sub, list) else [sub]
        segs, frm = [], 0
        for s in subs:
            last = s.startswith("@last:")
            s = s[len("@last:"):] if last else s
            k = lines[li].rindex(s) if last else lines[li].index(s, frm)
            segs.append((starts[li] + k, starts[li] + k + len(s)))
            frm = k + len(s)
        clean = [s.replace("@last:", "") for s in subs]
        ann.append(f"{eid}\t{typ} " + ";".join(f"{a} {b}" for a, b in segs) + "\t" + " ".join(clean))
    ann += [f"{rid}\t{typ} Arg1:{a} Arg2:{b}\t" for rid, typ, a, b in rels]
    with open(brat / f"{nct}_{part}.txt", "w", newline="") as fh:
        fh.write(text)
    with open(brat / f"{nct}_{part}.ann", "w", newline="") as fh:
        fh.write("\n".join(ann) + "\n")


write("NCT90000011", "inc",
      ["Age 18 years or older", "Women or men", "Type 2 diabetes.", "HbA1c between 7% and 10%"],
      [("T1", "Person", 0, "Age"), ("T2", "Value", 0, "18 years or older"),
       ("T3", "Person", 1, "Women"), ("T4", "Person", 1, "@last:men"),
       ("T5", "Condition", 2, ["Type", "diabetes"]),            # discontinuous span
       ("T6", "Measurement", 3, "HbA1c"), ("T7", "Value", 3, "between 7% and 10%")],
      [("R1", "Has_value", "T1", "T2"), ("R2", "Has_value", "T6", "T7")])
write("NCT90000011", "exc",
      ["No history of stroke", "Pregnant women", "Insulin use within 3 months", "Surgery in the past 6 months",
       "Aspirin allergy"],
      [("T1", "Negation", 0, "No"), ("T2", "Condition", 0, "stroke"),
       ("T3", "Condition", 1, "Pregnant"), ("T4", "Person", 1, "women"),
       ("T5", "Drug", 2, "Insulin"), ("T6", "Temporal", 2, "within 3 months"),
       ("T7", "Procedure", 3, "Surgery"), ("T8", "Temporal", 3, "in the past 6 months"),
       ("T9", "Drug", 4, "Aspirin")],
      [("R1", "Has_negation", "T2", "T1"), ("R2", "Has_temporal", "T5", "T6"), ("R3", "Has_temporal", "T7", "T8")],
      crlf=True)
write("NCT90000012", "inc", ["Adults with asthma"],
      [("T1", "Person", 0, "Adults"), ("T2", "Condition", 0, "asthma")], [])
write("NCT90000012", "exc", ["Current smoker"], [("T1", "Observation", 0, "smoker")], [])
write("NCT90000013", "inc", ["Age over 65"],
      [("T1", "Person", 0, "Age"), ("T2", "Value", 0, "over 65")], [("R1", "Has_value", "T1", "T2")])
write("NCT90000013", "exc", ["Dementia"], [("T1", "Condition", 0, "Dementia")], [])
write("NCT90000014", "inc", ["Healthy volunteers"], [("T1", "Person", 0, "Healthy volunteers")], [])
write("NCT90000014", "exc", ["Smokers"], [("T1", "Observation", 0, "Smokers")], [])


def table(name, cols, rows):
    with open(root / name, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


table("trials.csv", ["nct_id", "overall_status"],
      [("NCT90000011", "RECRUITING"), ("NCT90000012", "RECRUITING"), ("NCT90000013", "COMPLETED")])
lines = [
    ("NCT90000011", 1, "inclusion", "Inclusion Criteria:"),
    ("NCT90000011", 2, "inclusion", "age 18  years or OLDER"),        # case and spacing differ: matches
    ("NCT90000011", 3, "inclusion", "Women or men"),
    ("NCT90000011", 4, "inclusion", "Type 2 diabetes"),               # Chia has a trailing ".": no exact match
    ("NCT90000011", 5, "inclusion", "HbA1c between 7% and 10%"),
    ("NCT90000011", 6, "exclusion", "No history of stroke"),
    ("NCT90000011", 7, "exclusion", "Pregnant women"),
    ("NCT90000011", 8, "exclusion", "Insulin use within 3 months"),
    ("NCT90000011", 9, "inclusion", "Surgery in the past 6 months"),  # Chia exc, ours inclusion: mismatch
    ("NCT90000011", 10, "exclusion", "Aspirin allergy"),
    ("NCT90000012", 1, "inclusion", "Adults with asthma"),
    ("NCT90000012", 2, "exclusion", "Current smoker"),
    ("NCT90000013", 1, "inclusion", "Age over 65"),
    ("NCT90000013", 2, "exclusion", "Dementia"),
]
table("criteria_lines.csv", ["nct_id", "line_no", "section", "clean_text"], lines)
(root / "sample_wide.json").write_text(json.dumps({"nct_ids": ["NCT90000011", "NCT90000012", "NCT99999999"]},
                                                   indent=1) + "\n")
rules = [
    ("NCT90000011", 2, "age", "rule"),
    ("NCT90000011", 2, "age", "rule"),
    ("NCT90000011", 4, "condition_present", "rule"),
    ("NCT90000011", 5, "lab_range", "rule"),
    ("NCT90000011", 6, "condition_absent", "rule"),
    ("NCT90000011", 7, "pregnancy", "rule"),
    ("NCT90000011", 8, "medication_within", "rule"),
    ("NCT90000011", 9, "procedure_within", "low_confidence"),
    ("NCT90000011", 10, "condition_present", "rule"),
    ("NCT90000012", 1, "condition_present", "rule"),
]
table("rules_wide.csv", ["nct_id", "line_no", "field", "line_category"], rules)
table("coverage_wide.csv", ["nct_id", "line_no", "category", "detail", "cache_key"],
      [("NCT90000011", 1, "not_a_criterion", "", ""), ("NCT90000011", 2, "rule", "", ""),
       ("NCT90000011", 3, "decline:ambiguous", "", ""), ("NCT90000011", 4, "rule", "", ""),
       ("NCT90000011", 5, "rule", "", ""), ("NCT90000011", 6, "rule", "", ""), ("NCT90000011", 7, "rule", "", ""),
       ("NCT90000011", 8, "rule", "", ""), ("NCT90000011", 9, "low_confidence", "", ""),
       ("NCT90000011", 10, "rule", "", ""), ("NCT90000012", 1, "rule", "", ""),
       ("NCT90000012", 2, "decline:out_of_catalog", "", "")])
(root / "batch_spend.json").write_text(json.dumps({"runs": [{"entries_written": 1000, "estimated_usd": 0.06}]},
                                                  indent=1) + "\n")
(root / "README.md").write_text(
    "Constructed brat fixture for tests/test_eval_chia.py. Made-up NCT9xxxxxxx trials and short invented lines in "
    "Chia's brat format; no text from the Chia corpus. Numbers from it are not measurements.\n")
