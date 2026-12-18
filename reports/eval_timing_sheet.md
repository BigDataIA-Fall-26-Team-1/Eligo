# B5 timing sheet: screening with and without Eligo (Part 10, #124)

Drawn 2026-12-17 by `src/eligo/eval_timing.py`, as fixed in `docs/evaluation_plan.md` section 11, with section 14 item 6 (input: the current `reports/match_summary.csv`). The draw query is in `reports/eval_timing.md` once the sheet is filled. This file holds no Eligo output.

**Sample.** The first 10 pairs in `md5('b5:' || patient_id || nct_id)` order, rollup excluded, possible_needs_info or possible_match, not in B3 or B4. Drawn: 10 of 5,003 eligible.

| step | pairs | source |
|---|---|---|
| rows in match_summary.csv | 5,670 | measured, `reports/match_summary.csv` |
| rollup not excluded, possible_needs_info or possible_match (removed) | 567 | measured, `reports/match_summary.csv` |
| pool (the three rollups) | 5,103 | measured, `reports/match_summary.csv` |
| B3, 3 December: in the pool / removed | 20 of 20 / 20 | measured, the plan's 3 December list |
| B3 extended (the plan's B3 query, 60 pairs drawn): in the pool / removed | 60 / 60 | measured, `reports/match_summary.csv` |
| B4: in the pool / removed | 20 / 20 | measured, `reports/eval_baseline_check.md` |
| eligible after the three filters | 5,003 | measured |

"In the pool" counts the pairs a filter covers on its own; "removed" counts what it removes after the filters above it.

**How to fill it.**
- Do pairs 1 to 5 first (text arm): decide from this file only, the patient facts and the trial's criteria text. Do not open the app, the API, the MCP tools or `reports/match_*.csv` for them.
- Then pairs 6 to 10 (Eligo arm): the same facts, plus the app's Screen a patient view (tab "1. Screen a patient"): pick the patient by short id, then the trial.
- minutes: from opening the pair to your decision, a number (decimals allowed).
- my decision: excluded, needs information or possible match.
- note: optional.
- Once any cell is filled, a rerun keeps this file unchanged. When every row has minutes and a decision, a rerun writes `reports/eval_timing.md`.
- Patients in both arms: 0; trials in both arms: 2 (NCT06180837, NCT06805786).

**Facts shown.** Age in completed years at 2026-12-01; sex is Synthea `GENDER`. Mapped conditions: the patient's conditions whose SNOMED CT code is in `mappings/conditions_v2_expanded.csv` (other conditions are not shown), active (no stop date) or resolved. Recent lab values: the most recent numeric result on or before the reference date for each LOINC in `mappings/labs_v1.csv`. Criteria text: `raw_text` of `data/flat/20261201T0531Z/criteria_lines.parquet` in line order.

| # | arm | patient (short id in the app) | trial | minutes | my decision (excluded / needs information / possible match) | note |
|---|---|---|---|---|---|---|
| 1 | text | 4c7fd028 | NCT06805786 | 0.75 | needs information | |
| 2 | text | 6ea170e1 | NCT06180837 | 0.8 | excluded | trial excludes diabetes, patient has it |
| 3 | text | 6fbddf55 | NCT04101669 | 0.4 | excluded | age outside the range |
| 4 | text | d56e0694 | NCT07911007 | 1 | needs information | |
| 5 | text | 9aaa6406 | NCT07659574 | 1.03 | needs information | |
| 6 | Eligo | d8d74606 | NCT07702890 | 0.82 | excluded | local; most of the time went to finding the trial in the list |
| 7 | Eligo | 7512bbb4 | NCT07053293 | 0.88 | excluded | local |
| 8 | Eligo | 8c022e9c | NCT06180837 | 0.47 | excluded | local |
| 9 | Eligo | cee1a231 | NCT06329375 | 0.3 | possible match | local |
| 10 | Eligo | 75d6a35c | NCT06805786 | 0.27 | possible match | local |
## Pair 1 (text arm): patient 4c7fd028, NCT06805786

- Patient id: `4c7fd028-6b70-4e2d-e8c0-ba1697316393`
- Age: 52; sex: F
- Mapped conditions:
  - Body mass index 30+ - obesity (finding) (162864005), active
  - Chronic kidney disease stage 1 (disorder) (431855005), active
  - Chronic kidney disease stage 2 (disorder) (431856006), active
  - Chronic kidney disease stage 3 (disorder) (433144002), active
  - Diabetes mellitus type 2 (disorder) (44054006), active
  - Nonproliferative diabetic retinopathy due to type II diabetes mellitus (1551000119108), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 28.1 kg/m2 on 2026-11-19
  - Body Weight (29463-7): 78.2 kg on 2026-11-19
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 47.8 % on 2024-05-30
  - Hemoglobin [Mass/volume] in Blood (718-7): 13.9 g/dL on 2024-05-30
  - Hemoglobin A1c/Hemoglobin.total in Blood (4548-4): 4 % on 2026-11-19
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 185.9 mg/dL on 2026-11-19

### Criteria text of NCT06805786

Inclusion Criteria:

* 18 years or older
* Clinical diagnosis of T2D ≥ one year
* Using insulin for ≥ 6 months
* Continued FreeStyle Libre® 2 isCGM device (isCGM cohort) as of the study start date
* Would like to switch from a FreeStyle Libre® 2 isCGM device to a Dexcom® G7 rtCGM device (rtCGM switch cohort) as of the study start date
* Baseline HbA1c ≥ 7.5%
* Known rtCGM/isCGM start date (month and year)
* Exclusive use of isCGM for ≥ 3 months
* Data on LibreView platforms have percent sensor capture ≥ 70% for 14 days of available data up to 6 months prior to index date
* ≥ 1 value for TIR (%) up to 6 months (± 6 weeks) prior to index date
* ≥ 1 value for HbA1c (%) up to 6 months (± 6 weeks) prior to index date
* Data consent

Exclusion Criteria:

* Have a prior history of rtCGM within 12 months of the index date
* Recent or expectant change to antihyperglycemic medications or doses within 30 days of index date
* Recent or expectant titration of insulin dose ≥ 20% within 30 days of index date
* Are pregnant at the time of study enrollment or intending to become pregnant during the study
* Used the isCGM or rtCGM for \< 3 months
* Using continuous subcutaneous insulin infusion

---

## Pair 2 (text arm): patient 6ea170e1, NCT06180837

- Patient id: `6ea170e1-a0b6-4037-66a4-6c64b8457415`
- Age: 23; sex: M
- Mapped conditions:
  - Diabetes mellitus type 2 (disorder) (44054006), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 27.6 kg/m2 on 2025-11-12
  - Body Weight (29463-7): 86.1 kg on 2025-11-12
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 35.7 % on 2025-11-12
  - Hemoglobin [Mass/volume] in Blood (718-7): 10.7 g/dL on 2025-11-19
  - Hemoglobin A1c/Hemoglobin.total in Blood (4548-4): 6.9 % on 2025-11-12
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 122.5 mg/dL on 2025-11-12

### Criteria text of NCT06180837

Inclusion Criteria:

1. Age: 18-45 years old; equal numbers of men and women
2. Body mass index (BMI): 27.5-34.9 kg/m2
3. Sleep Habits: habitual self-reported average total sleep time (TST) \<6.5 hours per night for prior 6 months

Exclusion Criteria:

1. Clinically diagnosed sleep disorder or major psychiatric illness
2. Evidence of significant organ dysfunction or disease (e.g., heart disease, kidney disease)
3. Clinically diagnosed diabetes or fasting plasma glucose ≥126 mg/dL or HbA1c ≥6.5%
4. Use of prescription drugs or substances known to influence sleep or glucose metabolism, or anticoagulant medications.
5. Cancer that has been in remission less than 5 years
6. Pregnant/nursing, experiencing menopause or post-menopausal
7. Shift-work: current or history of within last year
8. Weight change: \>10% of body weight over prior six months
9. Current enrollment in weight loss or physical activity program like the Diabetes Prevention Program
10. Currently smoking
11. Alcohol intake\>14 drinks per week or \>3 drinks per day

---

## Pair 3 (text arm): patient 6fbddf55, NCT04101669

- Patient id: `6fbddf55-7096-b883-7cd3-260f27953080`
- Age: 76; sex: F
- Mapped conditions:
  - Body mass index 30+ - obesity (finding) (162864005), active
  - Idiopathic atrophic hypothyroidism (disorder) (83664006), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 27.8 kg/m2 on 2026-10-29
  - Body Weight (29463-7): 75.5 kg on 2026-10-29
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 46.1 % on 2022-10-06
  - Hemoglobin [Mass/volume] in Blood (718-7): 16.4 g/dL on 2022-10-06
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 126.4 mg/dL on 2026-10-29

### Criteria text of NCT04101669

Inclusion Criteria:

1. Age ≥22 years and ≤ 65 years
2. Have understood and signed the approved informed consent form
3. Diagnosis of type 2 diabetes
4. HbA1c ≥ 7.5% and ≤10%
5. BMI ≥30kg/m2 and ≤ 50kg/m2
6. Willing and able to comply with study requirements
7. Documented negative pregnancy test in women of childbearing potential
8. Women of childbearing potential not intending to become pregnant (continue to be on an approved form of birth control) for the duration of their trial participation, including post explant period. Women of child-bearing age without known sterilization will be placed on 1 form of birth-control to prevent unwanted pregnancies
9. At least one year of medical records available, including detailed medical therapy and dosing information
10. Failed to achieve adequate HbA1c reduction (\<7.5%) after dual therapy for at least 3-month stable dosage of diabetes medication(s), including insulin, metformin, SGLT-2 inhibitor, GLP-1 RA, Dual GLP-1/GIPR agonist or, other medications including meglitinides, sulfonylureas, thiazolidinediones, or DPP-4s.

Exclusion Criteria:

1. Previous treatment with the RESET System
2. Previous GI surgery that could preclude the ability to place the RESET Liner or affect the function of the RESET Liner, or abnormal GI anatomical finding that could preclude the ability to place the RESET Liner or affect the function of the RESET Liner
3. Hypoglycemia and/or DKA/HHNK in the last 6 months requiring 3rd party assistance.
4. Known history of liver disease (e.g., viral or autoimmune etiology, METAVIR grade 2 or higher fibrosis/cirrhosis from a biopsy within the past 6 months, but not including incidental fatty liver)
5. eGFR of less than 45 ml/min/1.73 m2
6. Prior history of an abscess requiring hospitalization, intravenous antibiotics or drainage
7. Previous treatment for severe liver disease and/or biliary tract disease, including but not limited to, surgery, bile duct dilatation, and stent placement
8. Diagnosis of type 1 diabetes mellitus or having any history of ketoacidosis
9. Fasting C-peptide \< 1.0 ng/mL
10. Triglyceride level \> 600 mg/dL
11. Vitamin D deficiency (\<20ng/ml)
12. Uncorrectable bleeding diathesis, platelet dysfunction, thrombocytopenia with platelet count less than 100,000/microliter, or known coagulopathy
13. Height \< 5 feet (152.4 cm)
14. Current alcohol addiction, current drug addiction or usage, of drugs such as, narcotics, opiates, or benzodiazepines and other addictive tranquilizers
15. History of pancreatitis, including gallstone related pancreatitis (subsequent to which patient has cholecystectomy)
16. Diagnosis of osteopenia or osteoporosis or currently taking denosumab, romosozumab-aqqg, bisphosphonates or teriparatide
17. Diagnosis of autoimmune connective tissue disorder (e.g. lupus erythematosus, scleroderma)
18. Active or recent (less than 12 months) gastroesophageal reflux disease (GERD), unless treated with H2Ras not PPI.
19. Uncontrolled thyroid disease, including a history of thyroid cancer, hyperthyroidism, or taking thyroid hormone for any reason other than primary hypothyroidism (TSH level must be between 0.4-4)
20. Currently taking prescription antithrombotic therapy (e.g. anticoagulant or antiplatelet agent) within 10 days prior to randomization and/or there is a need or expected need to use during the trial 9 months post implant procedure
21. Currently taking the following medications (within 30 days prior to randomization) and/or there is a need or expected need to use these medications during the trial 12 months post index procedure: Restricted Medications/Supplements Systemic corticosteroids Proton Pump Inhibitor (PPI) Drugs known to affect GI motility (e.g.metoclopramide) Prescription or over-the-counter weight loss medication(s) Non-Steroidal Anti-Inflammatory Drugs (NSAIDs), aspirin, ibuprofen, and other anti-inflammatory medication for study duration Medications known to cause significant weight gain or weight loss (e.g. chemotherapeutics) Supplements that are known or suspected to increase bleeding risk including but not limited to: Gingko biloba Ginseng Vitamins C \& E Turmeric St. John's wort Evening primrose oil Feverfew Green Tea Extract
22. Active H. pylori
23. History of Crohn's disease, atresias or untreated stenoses
24. Abnormal pathologies or conditions of the gastrointestinal tract, including ulcers or upper gastrointestinal bleeding conditions within 3 months of randomization
25. Patients may be disqualified for study inclusion for any condition determined by the PI that places patient at undue risk.
26. Poor dentition not allowing complete chewing of food
27. Enrolled in another investigational study within 3 months of screening for this study (enrollment in observational studies is permitted)
28. Residing in a location without ready access to study site medical resources
29. Documented weight loss of 5% total body weight (TBW) anytime during the 3 months preceding randomization
30. Positive Fecal Immunochemical Test (FIT)
31. History or observation of psychological disorder or behavior which could preclude compliance to the treatment and follow up plan
32. No access to an active telephone and internet service for provision of Follow Up Schedule calls and electronic diary
33. Having donated blood or received a blood transfusion in the 90 days prior to baseline labs. Patients should agree not to donate blood during the study
34. Any condition that increases red cell turnover, such as thalassemia
35. Existence of (\>5 cm string test) Pseudomonas aeruginosa, Stenotrophomonas maltophilia and/or Klebsiella pneumoniae serotype K1 and K36. A known sensitivity to nickel or titanium

37\. Do not meet the screening criteria for Fibroscan (i.e., Fibroscan unsafe, or Fibroscan conditional but not appropriate for the region of interest 38. History of myocardial infarction, stroke, or hospitalization for heart failure 39. History Afib and/or cardiac arrythmias 40. History of unstable angina 41.History of new or worsening signs or symptoms of CAD within the last 3 months 42.Any contraindication to general anesthesia or high risk for general anesthesia as determined by anesthesiologist (e.g., ASA score 4 or higher)

---

## Pair 4 (text arm): patient d56e0694, NCT07911007

- Patient id: `d56e0694-9374-425c-c4ce-a1d659d60c3a`
- Age: 29; sex: F
- Mapped conditions:
  - Major depressive disorder (disorder) (370143000), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 26.3 kg/m2 on 2025-08-05
  - Body Weight (29463-7): 78.5 kg on 2025-08-05
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 46.1 % on 2025-08-05
  - Hemoglobin [Mass/volume] in Blood (718-7): 14 g/dL on 2025-08-05

### Criteria text of NCT07911007

Inclusion Criteria:

* for people with LADA:

  * age at diabetes diagnosis \>30years
  * insulin independence for at least 6 months after DM diagnosis and presence of any islet Ab
  * diabetes duration \>12 months
  * willingness to participate in the study
* for participants with T2D:

  * diagnosis of T2D made according to the ADA criteria
  * diabetes duration \>12 months
  * willingness to participate in the study.
* for healthy controls:

  * age \>30 years
  * no previous diagnosis of any form of diabetes
  * willingness to participate in the study

Exclusion Criteria:

* cardiac magnetic resonance contraindications
* positive history of acute CV disease
* cardiomyopathies other than diabetic cardiomyopathy
* constrictive pericarditis
* cardiac tumor
* severe valve disease
* active neoplastic disease on ongoing chemotherapy or chest radiotherapy

---

## Pair 5 (text arm): patient 9aaa6406, NCT07659574

- Patient id: `9aaa6406-d7f4-668e-af5a-05ec7faa09f3`
- Age: 50; sex: F
- Mapped conditions:
  - Body mass index 30+ - obesity (finding) (162864005), active
  - Pulmonary emphysema (disorder) (87433001), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 28.6 kg/m2 on 2026-02-11
  - Body Weight (29463-7): 76.6 kg on 2026-02-11
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 45.7 % on 2026-02-11
  - Hemoglobin [Mass/volume] in Blood (718-7): 17.1 g/dL on 2026-02-11
  - Hemoglobin A1c/Hemoglobin.total in Blood (4548-4): 6.2 % on 2026-02-11
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 140.4 mg/dL on 2026-02-11

### Criteria text of NCT07659574

Inclusion Criteria:

1. Aged 18-75 years (inclusive) at the time of signing the informed consent form (ICF), regardless of gender;
2. Diagnosed with type 2 diabetes mellitus (T2DM) for at least 3 months in accordance with the 2019 World Health Organization (WHO) criteria;
3. Managed solely through diet and exercise intervention (without the use of any glucose-lowering medications) for at least 3 months prior to screening;
4. Glycated hemoglobin (HbA1c) level ≥7.5% and ≤10.5% at screening;
5. Body mass index (BMI) ≥23.0 kg/m² at screening, and stable body weight (change \<5%, which may be based on the participant's self-report) within 3 months prior to screening;
6. Trial participants (including their partners) have no plan for pregnancy from screening to 6 months after trial completion, and are willing to comply with the contraceptive measures specified in the trial, and have no plan for sperm or egg donation within 6 months after trial completion;
7. Have been fully informed about this study and voluntarily sign a written informed consent form.

Exclusion Criteria:

1. Known history of hypersensitivity to this study drug, its drug product excipients, or other similar active drugs;
2. History of medication use within 3 months prior to screening that meets any of the following conditions:

1\) Use of any glucose-lowering medications, including glucagon-like peptide-1 (GLP-1) analogues, oral antidiabetic drugs (OADs) (including but not limited to metformin, sulfonylureas, dipeptidyl peptidase-4 (DPP-4) inhibitors, alpha-glucosidase inhibitors, thiazolidinediones, glinides, sodium-glucose cotransporter 2 (SGLT-2) inhibitors), insulin (except for short-term use ≤14 days for acute conditions, such as perioperative or inpatient use), traditional Chinese medicines, or health supplements with glucose-lowering effects; 2) Use of medications that may affect glucose metabolism, such as systemic glucocorticoids, growth hormone, etc. (except for cumulative use \<7 days with the last dose administered more than 7 half-lives prior to the first day of screening); 3) Use of weight-loss medications (including but not limited to orlistat, liraglutide, or other similar prescription or over-the-counter medications for weight loss); 3.History or evidence of any of the following diseases:

1. Diagnosis of other types of diabetes: such as type 1 diabetes mellitus (T1DM), other specific types of diabetes (e.g., genetic defects in beta-cell function, genetic defects in insulin action, diseases of the exocrine pancreas, etc.);
2. History of acute or chronic pancreatitis, or pancreatic surgery;
3. History of symptomatic gallbladder disease within 1 year before screening (excluding trial participants who have undergone cholecystectomy \[completed at least 3 months before screening\] without long-term complications), or abdominal ultrasound at screening indicating large gallstones (diameter ≥2 cm), gallbladder polyps (diameter ≥1 cm), or other gallbladder lesions that the study physician determines may affect trial participant safety;
4. Personal or family history (within first-degree relatives, i.e., parents, children, or siblings) of medullary thyroid carcinoma (MTC) or multiple endocrine neoplasia type 2 (MEN2);
5. History of hematological disorders that may affect HbA1c test results or increase the risk to trial participants (e.g., aplastic anemia, myelodysplastic syndromes, etc.), or any diseases causing hemolysis or erythrocyte instability (e.g., sickle cell disease, thalassemia, etc.);
6. History of moderate to severe depression or severe psychiatric disorders (including but not limited to suicidal ideation or attempt, schizophrenia, bipolar disorder, etc.);
7. History of clinically significant cardiovascular or cerebrovascular disease within 6 months before screening
8. Severe retinal or macular disease (including but not limited to proliferative retinopathy, macular edema, retinal detachment, etc.) at screening or in the past, requiring urgent treatment as determined by the study physician;
9. Severe hypoglycemia (hypoglycemia accompanied by severe cognitive impairment requiring assistance from others to recover) or recurrent symptomatic hypoglycemia (≥2 episodes in 6 months) within 6 months prior to screening;
10. History of acute metabolic complications of diabetes (including but not limited to diabetic ketoacidosis \[DKA\], hyperosmolar hyperglycemic state \[HHS\] requiring hospitalization, hyperosmolar coma, lactic acidosis, etc.) or diabetic foot within 6 months prior to screening;
11. History of malignancy; 4.Blood loss ≥400 mL (including trauma, blood draw, blood donation) within 3 months before screening, or receipt of blood or blood component transfusion; 5.Lactating women or pregnant women;

---

## Pair 6 (Eligo arm): patient d8d74606, NCT07702890

**Use the app's Screen a patient view** (tab "1. Screen a patient"): patient `d8d74606`, trial NCT07702890.

- Patient id: `d8d74606-0ab3-28af-461e-dc1ab280b2a7`
- Age: 44; sex: M
- Mapped conditions:
  - Acute infective cystitis (disorder) (307426000), resolved 2023-07-29
  - Body mass index 30+ - obesity (finding) (162864005), active
  - Chronic kidney disease stage 1 (disorder) (431855005), active
  - Chronic kidney disease stage 2 (disorder) (431856006), active
  - Chronic kidney disease stage 3 (disorder) (433144002), active
  - Essential hypertension (disorder) (59621000), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 30 kg/m2 on 2026-08-12
  - Body Weight (29463-7): 90.8 kg on 2026-08-12
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 46.1 % on 2025-05-21
  - Hemoglobin [Mass/volume] in Blood (718-7): 13 g/dL on 2025-05-21
  - Hemoglobin A1c/Hemoglobin.total in Blood (4548-4): 3.3 % on 2026-08-12
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 119.5 mg/dL on 2025-05-21

### Criteria text of NCT07702890

Inclusion Criteria:

Part 1

* Signed and dated informed consent obtained before any trial-related activities
* Males and female participants, aged between 18-55 years
* Body Mass Index (BMI) between 20.0 and 29.9 kg/m\^2, inclusive
* Considered generally healthy upon completion of medical history and screening safety assessments

Part 2

* Signed and dated informed consent obtained before any trial-related activities
* Male participants, aged between 18-55 years
* Body Mass Index (BMI) between 30.0 and 35.0 kg/m\^2, inclusive

Part 3 (participants with obesity)

* Signed and dated informed consent obtained before any trial-related activities
* Males and female participants, aged between 18-75 years
* Body Mass Index (BMI) between 30.0 and 45.0 kg/m\^2

Part 3 (participants with T2D)

* Signed and dated informed consent obtained before any trial-related activities
* Male and female participants, aged between 18-75 years
* Body Mass Index (BMI) between 27.0 and 35.0 kg/m\^2
* Diagnosed with type 2 diabetes mellitus, HbA1c ≤ 69.0 mmol/mol (≤ 8.5%)
* Stable daily dose of antidiabetic medication

Exclusion Criteria:

* Known history of serious adverse reactions or serious hypersensitivity to drug or formulation excipients
* Presence or history of clinically significant gastrointestinal, cardiovascular, renal, hepatic, dermatological, respiratory, neurological, psychiatric, malignant, metabolic, endocrinological, hematologic or venereal disorder
* Use or planned use of concomitant medication impacting the assessment of trial endpoints
* Clinically significant abnormal laboratory parameters
* Women of childbearing potential who are not using highly effective contraception

---

## Pair 7 (Eligo arm): patient 7512bbb4, NCT07053293

**Use the app's Screen a patient view** (tab "1. Screen a patient"): patient `7512bbb4`, trial NCT07053293.

- Patient id: `7512bbb4-b22b-0979-6edc-389e16607ac7`
- Age: 54; sex: F
- Mapped conditions:
  - Body mass index 30+ - obesity (finding) (162864005), active
  - Essential hypertension (disorder) (59621000), active
  - Idiopathic atrophic hypothyroidism (disorder) (83664006), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 32.7 kg/m2 on 2026-03-30
  - Body Weight (29463-7): 85.7 kg on 2026-03-30
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 45.8 % on 2024-03-18
  - Hemoglobin [Mass/volume] in Blood (718-7): 14.2 g/dL on 2024-03-18
  - Hemoglobin A1c/Hemoglobin.total in Blood (4548-4): 6.4 % on 2026-03-30
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 117.1 mg/dL on 2025-03-24

### Criteria text of NCT07053293

Patients with T2D

Inclusion Criteria:

* Ages 30-75
* BMI (Body Mass Index) 21-45 kg/m2
* HbA1c = 7.0-11%
* eGFR (estimated glomerular filtration rate)\> 60 ml/min/1.73m2
* Blood Pressure (BP)≤160/90 mmHg
* Participants must be in general good health based on medical history, physical exam, screening blood chemistries, CBC (Complete Blood Count), TSH/T4 (thyroid/thyroxine hormone), EKG (electrocardiogram), and urinalysis (UA)
* Stable body weight (±1.5 kg) over the last 3 months and must not participate in an excessively heavy exercise program
* Patients treated with diet, Sulfonylureas, Metformin, or Sulfonylureas/Metformin (Sulfo/MET)
* Participants receiving a Glucagon like peptide -1 receptor agonist (GLP1-RA) must be on a stable dose for at least three months prior to study enrollment.
* Participants receiving a Dipeptidyl peptidase 4 inhibitors (DPP-4 inhibitor) must be on a stable dose for at least two months prior to study enrollment.
* SGLT2 inhibitors must be discontinued at least two months prior to study enrollment.

EXCLUSION CRITERIA

An individual who meets any of the following criteria will be excluded from participation in this study:

* Patients treated with Thiazolidinediones (TZDs), or Insulin are excluded.
* Patients taking medications other than Sulfonylureas/Metformin (SU/MET), stable dose of GLP1-RA and DPP4i known to affect glucose metabolism are excluded. Patients taking SGLT2i within 2 months of screening visit will be excluded from participating in this study, however they may be asked whether they would agree to discontinue the medication for two months to become eligible. (Please see clarification below.) \*
* Subjects with evidence of proliferative retinopathy or estimated glomerular filtration rate (eGFR) \< 60 are excluded
* Women of childbearing potential are excluded unless they are taking/using appropriate contractive medications/devices \* Only participants who are taking SGLT2 inhibitors during the prescreening period will be asked to discontinue the medication at least two months prior to the screening visit. If they agree, they will return for an HbA1c measurement four weeks after stopping the SGLT2 inhibitor.

If their HbA1c rises to greater than 10%, treatment will be initiated with either metformin, a DPP-4 inhibitor, or a sulfonylurea. We do not anticipate any adverse effects during this initial period, provided the HbA1c remains below 10%.

HbA1c will be measured using a fingerstick test, which requires only a minimal amount of blood. No compensation will be provided during this phase.

After two months of medication discontinuation, participants will return for a screening visit. If they meet all eligibility criteria, they will be enrolled in the study and payment done by protocol.

---

## Pair 8 (Eligo arm): patient 8c022e9c, NCT06180837

**Use the app's Screen a patient view** (tab "1. Screen a patient"): patient `8c022e9c`, trial NCT06180837.

- Patient id: `8c022e9c-91f0-0037-9081-fa6419fd3d44`
- Age: 82; sex: M
- Mapped conditions:
  - Acute infective cystitis (disorder) (307426000), resolved 2024-09-09
  - Body mass index 30+ - obesity (finding) (162864005), active
  - Ischemic heart disease (disorder) (414545008), active
  - Major depressive disorder (disorder) (370143000), active
  - Non-small cell carcinoma of lung TNM stage 1 (disorder) (424132000), active
  - Non-small cell lung cancer (disorder) (254637007), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 27.7 kg/m2 on 2026-10-23
  - Body Weight (29463-7): 86.3 kg on 2026-10-23
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 39 % on 2026-10-23
  - Hemoglobin [Mass/volume] in Blood (718-7): 16.3 g/dL on 2026-10-23
  - Hemoglobin A1c/Hemoglobin.total in Blood (4548-4): 6.1 % on 2026-10-23
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 141.4 mg/dL on 2026-10-23

### Criteria text of NCT06180837

Inclusion Criteria:

1. Age: 18-45 years old; equal numbers of men and women
2. Body mass index (BMI): 27.5-34.9 kg/m2
3. Sleep Habits: habitual self-reported average total sleep time (TST) \<6.5 hours per night for prior 6 months

Exclusion Criteria:

1. Clinically diagnosed sleep disorder or major psychiatric illness
2. Evidence of significant organ dysfunction or disease (e.g., heart disease, kidney disease)
3. Clinically diagnosed diabetes or fasting plasma glucose ≥126 mg/dL or HbA1c ≥6.5%
4. Use of prescription drugs or substances known to influence sleep or glucose metabolism, or anticoagulant medications.
5. Cancer that has been in remission less than 5 years
6. Pregnant/nursing, experiencing menopause or post-menopausal
7. Shift-work: current or history of within last year
8. Weight change: \>10% of body weight over prior six months
9. Current enrollment in weight loss or physical activity program like the Diabetes Prevention Program
10. Currently smoking
11. Alcohol intake\>14 drinks per week or \>3 drinks per day

---

## Pair 9 (Eligo arm): patient cee1a231, NCT06329375

**Use the app's Screen a patient view** (tab "1. Screen a patient"): patient `cee1a231`, trial NCT06329375.

- Patient id: `cee1a231-1643-6988-7ea3-10201e662a7f`
- Age: 67; sex: M
- Mapped conditions:
  - Acute infective cystitis (disorder) (307426000), resolved 2024-01-16
  - Body mass index 30+ - obesity (finding) (162864005), active
  - Chronic congestive heart failure (disorder) (88805009), active
  - Ischemic heart disease (disorder) (414545008), active
  - Pyelonephritis (disorder) (45816000), resolved 2023-09-16
  - Recurrent urinary tract infection (disorder) (197927001), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 28.2 kg/m2 on 2026-02-25
  - Body Weight (29463-7): 89.3 kg on 2026-06-27
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 43.3 % on 2026-06-27
  - Hemoglobin [Mass/volume] in Blood (718-7): 13.3 g/dL on 2026-06-27
  - Hemoglobin A1c/Hemoglobin.total in Blood (4548-4): 5.4 % on 2026-06-27
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 112.4 mg/dL on 2026-06-27

### Criteria text of NCT06329375

Inclusion Criteria:

* Diagnosis of Type 1 or Type 2 Diabetes Mellitus
* Admitted to Stanford Healthcare inpatient unit
* Residence in California at time of enrollment
* Positive Screening for Food Insecurity
* On a Healthcare Plan covered by Mom's Meals.

Exclusion Criteria:

* Plans to be discharged to a skilled nursing facility.
* Patients who prefer a language for which a short-form consent is not available.
* No Home Address
* Pregnant Participants.
* No access to refrigerator.

---

## Pair 10 (Eligo arm): patient 75d6a35c, NCT06805786

**Use the app's Screen a patient view** (tab "1. Screen a patient"): patient `75d6a35c`, trial NCT06805786.

- Patient id: `75d6a35c-c2e1-5b9f-e7f8-6a5b05af8fc8`
- Age: 60; sex: M
- Mapped conditions:
  - Acute infective cystitis (disorder) (307426000), resolved 2026-03-01
  - Body mass index 40+ - severely obese (finding) (408512008), active
  - Diabetes mellitus type 2 (disorder) (44054006), active
  - Essential hypertension (disorder) (59621000), active
- Recent lab values:
  - Body mass index (BMI) [Ratio] (39156-5): 44.6 kg/m2 on 2026-03-21
  - Body Weight (29463-7): 149 kg on 2026-03-21
  - Hematocrit [Volume Fraction] of Blood by Automated count (4544-3): 48.7 % on 2023-03-04
  - Hemoglobin [Mass/volume] in Blood (718-7): 14.9 g/dL on 2023-03-04
  - Hemoglobin A1c/Hemoglobin.total in Blood (4548-4): 9.2 % on 2026-03-21
  - Triglyceride [Mass/volume] in Serum or Plasma (2571-8): 520.4 mg/dL on 2026-03-21

### Criteria text of NCT06805786

Inclusion Criteria:

* 18 years or older
* Clinical diagnosis of T2D ≥ one year
* Using insulin for ≥ 6 months
* Continued FreeStyle Libre® 2 isCGM device (isCGM cohort) as of the study start date
* Would like to switch from a FreeStyle Libre® 2 isCGM device to a Dexcom® G7 rtCGM device (rtCGM switch cohort) as of the study start date
* Baseline HbA1c ≥ 7.5%
* Known rtCGM/isCGM start date (month and year)
* Exclusive use of isCGM for ≥ 3 months
* Data on LibreView platforms have percent sensor capture ≥ 70% for 14 days of available data up to 6 months prior to index date
* ≥ 1 value for TIR (%) up to 6 months (± 6 weeks) prior to index date
* ≥ 1 value for HbA1c (%) up to 6 months (± 6 weeks) prior to index date
* Data consent

Exclusion Criteria:

* Have a prior history of rtCGM within 12 months of the index date
* Recent or expectant change to antihyperglycemic medications or doses within 30 days of index date
* Recent or expectant titration of insulin dose ≥ 20% within 30 days of index date
* Are pregnant at the time of study enrollment or intending to become pregnant during the study
* Used the isCGM or rtCGM for \< 3 months
* Using continuous subcutaneous insulin infusion

---
