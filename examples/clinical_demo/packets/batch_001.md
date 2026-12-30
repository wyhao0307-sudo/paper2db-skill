# Extraction Batch 001 (2 papers: P0003, P0002)

Domain: `clinical_meta` | Entity per row: `one study arm comparison or reported clinical endpoint`

## Strict Rules (Zero Hallucination)
- Return ONLY a valid JSON object mapping each `paper_id` to its extraction object:
  `{"<paper_id>": {"is_off_topic": false, "records": [ {... , "evidence_quote": "verbatim sentence or table row from source"} ]}}`
- Use `null` if a field is not explicitly reported. NEVER guess, interpolate, or copy from cited prior work.
- Every numeric value in a record MUST appear verbatim in the paper text/table above, and `evidence_quote` MUST be an exact snippet.
- Keep separate rows for distinct primary/secondary clinical endpoints or subgroup arms.
- Never invent confidence intervals or convert OR/HR/RR across metrics.

## Target Schema Fields
- `study_design` (string): MUST be one of ['RCT', 'Prospective_Cohort', 'Retrospective_Cohort', 'Case_Control', 'Cross_Sectional'] — Clinical study design
- `sample_size_total` (integer) — Total enrolled or analyzed participants
- `intervention_name` (string) — Intervention, drug, or exposure group
- `control_name` (string) — Comparator or placebo group
- `primary_outcome` (string) — Measured clinical endpoint
- `effect_metric` (string): MUST be one of ['OR', 'HR', 'RR', 'MD', 'SMD', 'Rate_Pct', 'Other'] — Statistical effect metric reported
- `effect_size` (number) — Point estimate of effect size
- `ci_95_low` (number) — Lower bound of 95% confidence interval
- `ci_95_high` (number) — Upper bound of 95% confidence interval
- `p_value` (number) — Reported p-value
- `follow_up_months` (number) [unit: months] — Follow-up duration in months

## Squeezed Source Papers

### PAPER P0003 | Year: 2026 | DOI: 10.1093/cid/ciag335
Title: Metformin on the Presence of COVID-19 Symptoms 6 Months After Infection: The ACTIV-6 Randomized Clinical Trial

## Abstract
AbstractBackgroundWe conducted a quadruple-blinded, randomized, placebo-controlled trial of metformin for treating acute SARS-CoV-2 infection to prevent long COVID symptoms in low-risk adults.MethodsThe ACTIV-6 platform evaluated repurposed medications for mild to moderate COVID-19. Between 19 September 2023 and 1 May 2024, 2983 outpatient adults ≥30 years with confirmed SARS-CoV-2 infection and ≥2 COVID-19 symptoms were included within 7 days of symptom onset from 90 sites. Participants were randomized to metformin or placebo for 14 days. Postacute sequelae of SARS-CoV-2 or death (PASCD) was ascertained by asking whether participants had symptoms they attributed to COVID-19 on day 180. Secondary outcomes included clinician-diagnosed long COVID.ResultsThe median age was 47 years (interquartile range 38–57); 63% were female; 47% were Hispanic/Latino; 83% reported ≥1 prior COVID-19 infections or ≥2 SARS-CoV-2 vaccines. There were no deaths. Overall, 96 (3.2%) reported COVID-19 symptoms on day 90, 101 (3.4%) on day 120, and 79 (2.6%) on day 180. The adjusted risk of symptoms on day 180 was 0.8 percentage points lower with metformin (95% credible interval [CrI] −2.2 to 0.6) with a posterior probability of efficacy (PPE) for preventing symptoms of 0.83, risk ratio 0.79 (95% CrI 0.474 to 1.230). Compared with placebo, the risk of clinician-diagnosed long COVID was 0.7 percentage points lower with metformin (95% CrI −1.5 to 0.1); PPE 0.96; risk ratio 0.495 (95% CrI 0.155–0.995).ConclusionsIn low-risk adults, most with prior immunity, metformin did not exceed the efficacy threshold of 0.975 for PASC. Metformin reduced the risk of clinician-diagnosed long COVID.Clinical Trail Registration ClinicalTrials.gov (NCT04885530).
Treating acute COVID-19 with 14 days of metformin has a 63%–98% probability of cutting the risk in half of having any symptoms, more severe symptoms, or a clinician diagnosis of long COVID at 90–180 days after infection.

## Table 1. — Baseline Characteristics of Participants With Acute SARS-COV-2 Infection by Randomized Arm [TSV]
	Metformin (n = 1439)	Placebo (n = 1544)	Overall (n = 2983)
Age, median (IQR), y	47 (38–57)	48.0 (37–58)	47 (38–58)
Age <50 y, No. (%)	796 (55.3)	843 (54.6)	1639 (54.9)
Sex, No. (%)			
Female	917 (63.7)	973 (63.02)	1890 (63.4)
Male	519 (36.1)	566 (36.66)	1085 (36.4)
Undifferentiated, unknown, prefer not to answer	3 (0.2)	5 (0.32)	8 (0.3)
Race,a No. (%)			
American Indian or Alaska Native	18 (1.3)	7 (0.45)	25 (0.8)
Asian	37 (2.6)	40 (2.59)	77 (2.6)
Black or African American	164 (11.4)	184 (11.92)	348 (11.7)
Middle Eastern or North African	35 (2.4)	23 (1.49)	58 (1.9)
Native Hawaiian or Other Pacific Islander	4 (0.3)	4 (0.26)	8 (0.3)
White	1158 (80.5)	1232 (79.79)	2390 (80.1)
None of the above	31 (2.2)	37 (2.40)	68 (2.3)
Prefer not to answer	25 (1.7)	28 (1.81)	53 (1.8)
Hispanic/Latino, No. (%)	679 (47.2)	712 (46.1)	1391 (46.6)
Region,b No. (%)			
Midwest	295 (20.5)	308 (20.0)	603 (20.2)
Northeast	117 (8.1)	133 (8.6)	250 (8.4)
South	888 (61.7)	942 (61.0)	1830 (61.3)
West	139 (9.7)	161 (10.43)	300 (10.1)
Recruited via call center,c No. (%)	41 (2.8)	42 (2.72)	83 (2.8)
Medical historyd
BMI, median (IQR), kg/m2	28.6 (25.4–32.6)	28.3 (25.1–31.9)	28.4 (25.2–32.2)
BMI >30 kg/m2, No. (%)	576 (40.0)	563 (36.5)	1139 (38.2)
Heart disease, No./total (%)	41/1382 (3.0)	48/1479 (3.2)	89/2861 (3.1)
Diabetes, No./total (%)	30/1382 (2.2)	27/1479 (1.8)	57/2861 (2.0)
High blood pressure, No./total (%)	281/1382 (20.3)	316/1479 (21.37)	597/2861 (20.9)
COPD, No./total (%)	30/1382 (2.2)	28/1479 (1.9)	58/2861 (2.0)
Asthma, No./total (%)	141/1382 (10.2)	135/1479 (9.13)	276/2861 (9.6)
Chronic kidney disease, No./total (%)	1/1382 (0.1)	6/1479 (0.4)	7/2861 (0.2)
Smoker, past year, No./total (%)	196/1382 (14.2)	229/1479 (15.5)	425/2861 (14.9)
Malignant cancer, No./total (%)	29/1380 (2.10)	31/1474 (2.10)	60/2854 (2.10)
Prior infection, No./total (%)	739/1350 (54.74)	764/1459 (52.36)	1503/2809 (53.51)
SARS-CoV-2 vaccine doses, No. (%)			
None	462 (32.1)	479 (31.0)	941 (31.5)
1	2 (0.14)	2 (0.13)	4 (0.13)
2+	975 (67.8)	1063 (68.9)	2038 (68.3)
Any immunity (prior infection or any vaccine), No./total (%)	1170/1401 (83.5)	1252/1505 (83.2)	2422/2906 (83.3)
Days between symptom onset and receipt of drug, median (IQR)	5 (4–7)	5 (4–7)	5 (4–7)
Days between symptom onset and enrollment, median (IQR)	3 (2–5) [n = 1407]	3 (2–5) [n = 1509]	3 (2–5) [n = 2916]
Symptom burden on/before day of drug receipt,e No./total (%)
None	67/1405 (4.8)	71/1508 (4.7)	138/2913 (4.7)
Mild	624/1405 (44.4)	675/1508 (44.8)	1299/2913 (44.6)
Moderate	668/1405 (47.5)	711/1508 (47.1)	1379/2913 (47.3)
Severe	46/1405 (3.3)	51/1508 (3.4)	97/2913 (3.3)
Use of remdesivir, No. (%)	1 (0.07)	0 (0.00)	1 (0.03)
Use of nirmatrelvir/ritonavir, No. (%)	204 (14.2)	229 (14.8)	433 (14.5)
Use of monoclonal antibodies, No. (%)	31 (2.2)	43 (2.8)	74 (2.5)
Use of molnupiravir, No. (%)	10 (0.7)	13 (0.8)	23 (0.8)

## Table 2. — Observed Counts and Percentage Points for PASC and Clinician Diagnosis of Long COVID [TSV]
	Overall (n = 2983)	Metformin (n = 1439)	Placebo (n = 1544)
PASC, n (%)
Day 90
Yes	96 (3.2)	44 (3.1)	52 (3.4)
No	2335 (78.3)	1119 (77.8)	1216 (78.8)
Missing	552 (18.5)	276 (19.2)	276 (17.9)
Day 120
Yes	101 (3.4)	40 (2.8)	61 (4.0)
No	2316 (77.7)	1119 (77.8)	1197 (77.5)
Missing	566 (19.0)	280 (19.5)	286 (18.5)
Day 180
Yes	79 (2.7)	33 (2.3)	46 (3.0)
No	2311 (77.5)	1106 (76.9)	1205 (78.0)
Missing	593 (19.9)	300 (20.9)	293 (19.0)
Clinician diagnosis of long COVID, n (%)
Day 120
Yes	29 (0.97)	13 (0.90)	16 (1.04)
No	2387 (80.0)	1146 (79.6)	1241 (80.4)
Missing	567 (19.0)	280 (19.5)	287 (18.6)
Day 180
Yes	26 (0.87)	8 (0.56)	18 (1.17)
No	2362 (79.2)	1130 (78.5)	1233 (79.9)
Missing	594 (19.9)	301 (20.9)	293 (19.0)

## Table 3. — Model-Based Estimate of the Treatment Effect on the Risk Difference Scale (Credible Interval) for the Primary and Secondary Outcomes [TSV]
Outcome	Metformin (n = 1439)	Placebo (n = 1544)	Risk Difference, Percentage Points,a (95% CrI)b	Posterior P (efficacy)
Primary endpoint: PASCc,d				
Day 180	2.9% (2.0, 3.9)	3.6% (2.7, 4.7)	−0.8 (−2.2, 0.6)	0.83
Secondary time points				
Day 90	3.9% (2.9, 5.0)	4.3% (3.3, 5.5)	−0.3 (−1.9, 1.2)	0.66
Day 120	3.6% (2.5, 4.6)	4.7% (3.7, 5.9)	−1.1 (−2.7, 0.4)	0.93
PASCd,e				
Day 90	3.9% (2.8, 5.0)	4.1% (3.1, 5.3)	−0.3 (−1.9, 1.3)	0.63
Day 120	3.5% (2.5, 4.6)	4.8% (3.7, 6.0)	−1.2 (−2.8, 0.4)	0.94
Day 180	2.9% (2.0, 3.9)	3.6% (2.6, 4.6)	−0.7 (−2.1, 0.6)	0.85
Secondary endpoints:				
Clinician diagnosis of long COVIDd,e				
Day 120	1.1% (0.6, 1.7)	1.2% (0.7, 1.9)	−0.1 (−1.0, 0.7)	0.63
Day 180	0.7% (0.3, 1.2)	1.4% (0.8, 2.1)	−0.7 (−1.5, 0.1)	0.96
Symptom burden, relative risk scalee	…	…	Odds Ratio (95% CrI) f	…
Day 90 (n = 2431)	…	…	0.90 (0.57, 1.34)	0.69
Day 120 (n = 2417)	…	…	0.65 (0.43, 0.95)	0.98
Day 180 (n = 2390)	…	…	0.86 (0.51, 1.32)	0.74

## METHODS
ACTIV-6 was a quadruple-blinded, randomized, placebo-controlled, decentralized platform trial of repurposed medications in outpatient adults with mild to moderate COVID-19 [12]. The patients, investigators, outcome assessors, and diagnosing clinicians were blinded to treatment allocation. The protocol and statistical analysis plan are provided with this manuscript [13]. The protocol was approved by a central institutional review board [12]. The ACTIV-6 platform enrolled participants for randomization to metformin or placebo from 90 US sites between 19 September 2023 and 1 May 2024. Eligibility criteria included age ≥30 years, confirmed SARS-CoV-2 infection (positive polymerase chain reaction or home-based antigen test) within 10 days, and actively experiencing ≥2 COVID-19 symptoms for ≤7 days at the time of consent. Exclusion criteria included current hospitalization for COVID-19; current or recent use (within 14 days) of metformin, insulin, or sulfonylureas; and known allergy or contraindications to metformin (full criteria in Supplementary Appendix). The modified intention to treat (mITT) sample in this decentralized trial comprised participants who remained after excluding those who did not receive delivery of the study drug or were administratively withdrawn (Figure 1). A random number generator completed simple 1:1 randomization to metformin or placebo. Participants received metformin, immediate-release, 500 mg tablets (Aurobindo Pharma USA, Durham, NC) or exact-matching placebo. Before the exact-matching placebo was available on 9 November 2023, 134 participants in the placebo group were enrolled using generic placebo. The 14-day dosing regimen was 500 mg once daily for 1 day; 500 mg twice daily for 4 days; then 500 mg in the morning; and 1000 mg in the evening for 9 days (36 tablets total). The primary outcome was postacute sequelae of SARS-CoV-2 or death (PASCD), a composite outcome of mortality or having symptoms on day 180, assess by this question: “Please choose the response that best describes the severity of your COVID-19 symptoms today,” with options for no symptoms, mild, moderate, and severe. Except for participants who reported a new COVID-19 infection within 28 days, participants who reported any COVID-19 symptoms experienced the endpoint. The primary measure of treatment effect was summarized on the absolute scale, the difference in PASC on day 180 between the metformin group and the placebo group, with a difference less than zero indicating lower risk with metformin. The presence of PASC on days 90 and 120 were secondary outcomes. A participant might meet the criteria for PASC on follow-up day 90 but not on day 120 or day 180 if they no longer reported symptoms. Two other outcomes were obtained: symptom burden (none, mild, moderate, severe, deceased) on days 90, 120, or 180, and clinician diagnosis of long COVID. Clinician diagnosis was ascertained with the question: “Have you been told by a medical provider that you have long COVID since your last survey?” on days 120 and 180. The centralized investigational pharmacy packaged and shipped active or placebo study products to participants. Day 1 was the day of delivery, as tracked by the courier. Symptom assessments were sent to participants via the online REDCap electronic data portal on days 90, 120, 150, and 180. Two safety events of interest were added for the metformin protocol: lactic acidosis or hypoglycemia measured in a medical encounter. Participants were not instructed to monitor blood sugar, and the study did not send glucometers. The treatment effect for the primary outcome, the PASC risk difference on day 180 in the full mITT sample, was estimated from a Bayesian multivariate model of PASC based on survey outcomes collected on days 90, 120, and 180. The multivariate model leveraged all available data, incorporating (a) outcome information from every participant who contributed at least 1 long-term follow-up survey and (b) baseline covariate information from all participants. The multivariate model was constructed as a first-order Markov model, comprising 3 covariate-adjusted regression submodels: (a) day 90 outcomes; (b) day 120 outcomes adjusting for day 90; and (c) day 180 adjusting for day 120. Covariate adjustment in each submodel planned terms for randomization assignment, age as restricted cubic splines, body mass index (BMI) as restricted cubic splines with possible shift at the obesity threshold of 30 kg/m2, sex, duration of symptoms before day 1, prior infection, vaccination status, geographic region, calendar date, call center, and baseline symptom score (the symptom score on the day of drug delivery or the day before delivery if the participant received the medication and took it prior to reporting symptoms). In addition to the planned list of covariates, the plan was updated after the day 28 analysis to include a contingency if fewer than expected outcomes were observed, specifically increasing the degree of regularization via baseline covariate prior distributions, using weakly informative rather than noninformative prior distributions for the baseline covariates, and performing a sensitivity analysis using a reduced number of covariates: obesity, prior COVID-19 infection, and vaccination status (Supplementary Table 1). Computer simulations performed during the planning phase indicated an additional prior on the treatment effect was not needed to achieve type I error control. The marginal risk of PASC on day 180 was derived from the multivariate model for both groups, marginalizing the difference over the observed covariate distribution. Participant-reported clinician diagnosis of long COVID was modeled with the first-order Markov model among participants responding to the day 120 or day 180 surveys, using the same methods for missing outcomes, priors, and calculation of treatment effect estimates on the absolute and relative risk scales. Unadjusted counts, proportions, and ratios of PASC and clinician diagnosis of long COVID were tabulated for each follow-up survey. A predefined assessment of treatment effect heterogeneity (HTE) encompassed age, symptom duration, BMI, symptom severity on day 1, calendar time, sex, and vaccination status. Because PPE is inherently a 1-sided measure, the threshold for declaring efficacy was updated after the day 28 analysis to require a PPE of 0.975 for the risk difference of PASC on day 180. Analyses were performed with R10 version 4.5 with the following primary packages: rstan and rstanarm [14].

## Supplementary Material
Supplementary Materialciag335_Supplementary_Data

## RESULTS
Of the 3214 participants randomized, 231 (7.2%) were administratively withdrawn or excluded because study drug was not delivered within 7 days. Thus, the mITT analysis included 2983 participants, of whom 1439 (48.2%) received metformin and 1544 (51.8%) received placebo (Figure 1). The median age of the mITT population was 47 years (interquartile range, 38–57); 63.4% were female, 80.1% were White, 11.7% were Black, 0.8% were American Indian or Alaska Native, and 46.5% identified as Hispanic/Latino. Overall, 2% had diabetes, 2% had high blood pressure, and 38.2% had obesity, 40.0% in the metformin group and 36.5% in the placebo group. At baseline, 68.3% reported having had at least 2 doses of a SARS-CoV-2 vaccine, and 48.4% (70.7% of those who had been vaccinated) had been vaccinated >6 months prior to baseline. Overall, 53.5% reported having had at least 1 prior COVID-19 infection, with 83% reporting either prior vaccination or infection (Table 1). Baseline Characteristics of Participants With Acute SARS-COV-2 Infection by Randomized Arm
Abbreviations: BMI, body mass index (kg/m2); COPD, chronic obstructive pulmonary disease. dMedical history was provided by participants responding to the following prompts: “Has a doctor told you that you have any of the following?” “Have you ever experienced any of the following? eEach day, participants were asked, “Please choose the response that best describes the severity of your COVID-19 symptoms today.”. The proportion of the mITT population who completed the day 90, 120, and 180 surveys ranged from 79% to 81% (Table 2 and Supplementary Tables 2–4). Observed Counts and Percentage Points for PASC and Clinician Diagnosis of Long COVID
PASC was the primary endpoint: symptoms attributed to COVID-19 on day 180 or mortality. Overall, 79 (2.6%) participants reported having symptoms that they attributed to COVID-19 on day 180, and there were no observed deaths in the trial. Among participants randomized to metformin, 33 (2.3%) reported symptoms on day 180; among participants randomized to placebo, 46 (3.0%) reported symptoms on day 180. The covariate-adjusted risk of PASC was 0.8 percentage points lower with metformin (95% CrI −2.2 to 0.6), PPE for preventing PASC was 0.83 (Table 3, Figure 2 and Supplementary Figure 1). Relative differences in long COVID outcomes among those receiving metformin or placebo during acute COVID illness. The rows for symptom burden report the odds ratios at each time poi
...[TRUNCATED_AT_MAX_CHARS]

---

### PAPER P0002 | Year: 2026 | DOI: 10.3390/ijms272310636
Title: A Mechanism-Based Framework for Precision Use of Metformin in Heart Failure: Molecular Rationale, Biomarkers, and Future Directions

## Abstract
AbstractHeart failure is a heterogeneous syndrome driven by interacting cardiometabolic, vascular, inflammatory, mitochondrial, and fibrotic mechanisms. Contemporary care integrates disease stage, aetiology, comorbidities, phenotype, imaging, and therapies with established clinical benefit. Metformin modulates several relevant pathways, but biological plausibility and observational associations do not establish an incremental heart failure benefit. Updated randomized studies demonstrate metabolic or selected surrogate effects without consistent improvement in cardiac function; the 2026 Metformin and Chronic Heart Failure (Met-HeFT) congress report was neutral for its clinical primary endpoint in patients with reduced ejection fraction. Historical observational cohorts also provide limited information about metformin on top of current sodium–glucose cotransporter 2 (SGLT2) inhibitor, mineralocorticoid receptor antagonist, and incretin-based treatment. We therefore present an evidence-weighted, hypothesis-generating framework that distinguishes established glucose-lowering indications from unvalidated heart failure response prediction. Five candidate biological domains and an exploratory epigenetic layer are evaluated across preserved and reduced ejection fraction, including ischaemic and dilated cardiomyopathy. Confounding affects safety as well as effectiveness inference; renal instability, hypoxic decompensation, lactic acidosis risk, and vitamin B12 deficiency require explicit attention. A staged programme of mechanistic and event-driven trials is proposed to test incremental effects and prespecified treatment-by-biomarker interactions. Metformin should not be prescribed as a heart failure disease-modifying therapy on the basis of this framework.Keywords: heart failure, metformin, precision medicine, cardiometabolic dysfunction, endothelial dysfunction, inflammation, mitochondrial dysfunction, biomarkers

## Table 1 — Candidate biological domains, proposed mechanisms, evidence levels, and markers for investigation of metformin effects. None is validated for metformin response prediction. Abbreviations: HF, heart failure; AMPK, adenosine monophosphate-activated protein kinase; T2DM, type 2 diabetes mellitus; HbA1c, glycated haemoglobin; HOMA-IR, homeostatic model assessment of insulin resistance; BMI, body mass index; eNOS, endothelial nitric oxide synthase; NO, nitric oxide; FMD, flow-mediated dilation; VCAM-1, vascular cell adhesion molecule-1; ICAM-1, intercellular adhesion molecule-1; vWF, von Willebrand factor; NF-κB, nuclear factor kappa B; NLRP3, NLR family pyrin domain-containing 3; hs-CRP, high-sensitivity C-reactive protein; IL-6, interleukin-6; TNF-α, tumour necrosis factor alpha; NLR, neutrophil-to-lymphocyte ratio; RCT, randomized controlled trial; sST2, soluble ST2 (interleukin-1 receptor-like 1); PIIINP, N-terminal propeptide of type III procollagen; CMR-ECV, cardiac magnetic resonance extracellular volume. [TSV]
Predictive Evidence	Candidate Marker	Evidence in Human HF	Evidence Type	Proposed Metformin Mechanism	Biological Domain
None validated	HbA1c, HOMA-IR, BMI, triglycerides	Indirect/observational; strongest in T2DM	Experimental; human metabolic studies	Improved insulin sensitivity; AMPK-linked energy regulation [9,10,11,13,14]	Cardiometabolic
None validated	FMD, VCAM-1, ICAM-1, vWF	Limited; no response-stratified HF trial	Mainly experimental; translational vascular studies	eNOS/NO signalling; reduced oxidative stress and adhesion [9,38]	Endothelial
None validated	hs-CRP, IL-6, TNF-α, NLR	Associative biomarker evidence only	In vitro and animal; limited human studies	NF-κB and NLRP3 modulation [9,11,40]	Inflammatory
None validated	Metabolites, acylcarnitines, energetics imaging	Small mechanistic RCT; no outcome proof	Predominantly experimental	Energy sensing, autophagy and mitophagy, redox homeostasis [11,36]	Mitochondrial
None validated	Galectin-3, sST2, PIIINP, CMR-ECV	No direct treatment-response validation	Predominantly experimental	Reduced fibroblast activation and profibrotic signalling [9,11]	Fibrotic

## Table 2 — Selected metformin evidence in HF, updated through 6 October 2026. Conference-reported results are explicitly distinguished from peer-reviewed publications. Observational associations do not establish causal effectiveness or comparative safety. Historical phenotype labels follow the original studies. T2DM, type 2 diabetes mellitus; LVEF, left ventricular ejection fraction; LVMI, left ventricular mass index; TAC, total antioxidant capacity; TMAO, trimethylamine-N-oxide. HF, heart failure; HFpEF, heart failure with preserved ejection fraction; HFrEF, heart failure with reduced ejection fraction; RCT, randomized controlled trial; MDA, malondialdehyde; GLP-1, glucagon-like peptide-1; HbA1c, glycated haemoglobin; n, sample size. [TSV]
Study/Design	Population	Comparator	Principal Result	Interpretation/Limitations
Eurich 2013 [17] Observational synthesis	T2DM; mixed HF; ~34,000	Metformin vs. other/no glucose-lowering therapy	Lower mortality association	Confounding, renal selection; no causal safety or benefit proof
Halabi 2020 [16] Meta-regression	Predominantly T2DM; HFpEF	Metformin exposure vs. non-use	Lower mortality association	Study-level heterogeneity; no validated response interaction
Khan 2022 [18] Observational cohort	T2DM and HF	Metformin vs. sulfonylurea	More favorable outcomes associated with metformin	Treatment selection and comparator effects; limited modern-therapy inference
Larsen 2020 [36] Placebo-controlled RCT	Stable insulin-resistant HFrEF; no diabetes	Metformin vs. placebo	Improved myocardial efficiency	Small mechanistic study; not an HF events trial
Wang 2021 [46] Retrospective cohort	T2DM; HFpEF	Metformin vs. non-use	No independent overall association; HbA1c subgroup signal	Residual confounding; exploratory subgroup
Kamel 2024 [13] Randomized trial	HFrEF; no diabetes; n = 70	Metformin vs. standard care; 6 months	TAC/LVMI findings favored metformin; no significant LVEF/MDA difference	Small; surrogate outcomes; no event proof
Melenovský 2025 [14] Crossover RCT	HF and T2DM; n = 45 randomized, 39 completers	Metformin vs. placebo; 3-month periods	Improved glycaemia and metabolism and GLP-1; no effect on cardiac function or TMAO	Short; surrogate outcomes; cardiac-metabolic discordance
Met-HeFT 2026 [15] Congress-reported RCT	LVEF ≤ 40%; n = 940; diabetes/risk	Metformin vs. placebo	Neutral clinical primary endpoint	Official congress disclosure; full peer-reviewed report not located; no validated responder selection

## Table 3 — Clinical and investigational roles of candidate biomarkers and imaging measures. Established diagnostic or prognostic use does not establish prediction of metformin treatment response. Abbreviations: HF, heart failure; BNP, B-type natriuretic peptide; NT-proBNP, N-terminal pro-B-type natriuretic peptide; hs-cTn, high-sensitivity cardiac troponin; HbA1c, glycated haemoglobin; eGFR, estimated glomerular filtration rate; BMI, body mass index; HOMA-IR, homeostatic model assessment of insulin resistance; hs-CRP, high-sensitivity C-reactive protein; IL-6, interleukin-6; TNF-α, tumour necrosis factor alpha; VCAM-1, vascular cell adhesion molecule-1; ICAM-1, intercellular adhesion molecule-1; vWF, von Willebrand factor; sST2, soluble ST2 (interleukin-1 receptor-like 1); PIIINP, N-terminal propeptide of type III procollagen; CMR, cardiac magnetic resonance; T1, longitudinal relaxation time; ECV, extracellular volume. [TSV]
Status for Metformin Response	Current Role in HF	Examples	Category
Not predictive	Diagnosis, prognosis and monitoring in defined contexts [1,3]	BNP/NT-proBNP; hs-cTn	Validated HF biomarkers
No validated treatment interaction	Metabolic phenotype, indication and safety [47,48]	HbA1c, fasting glucose, eGFR, BMI, albuminuria	Routine metabolic/safety measures
Plausible but unvalidated	Pathway characterization; mostly associative [7,8,9,38,40]	HOMA-IR, hs-CRP, IL-6, TNF-α, VCAM-1, ICAM-1, vWF	Mechanistic biomarkers
Unvalidated	Prognosis/tissue characterization varies by measure [34,35]	Galectin-3, sST2, PIIINP; CMR T1/ECV; strain	Fibrosis and imaging
Hypothesis-generating only	Research discovery and clustering [25,26,27]	Proteomic, metabolomic, lipidomic, transcriptomic signatures	Exploratory multi-omics

## 2. Literature Search Strategy
This narrative review originally used a structured search of PubMed/MEDLINE, Scopus, and Web of Science for the literature available up to 25 August 2026. Experimental, translational, randomized and non-randomized clinical studies, observational cohorts, evidence syntheses, guidelines, and mechanistic reviews were considered. For this revision, a targeted update of publicly accessible PubMed/MEDLINE records, primary journal reports, and official ESC congress material was performed on 6 October 2026. Queries combined metformin with heart failure, heart failure with reduced ejection fraction (HFrEF), heart failure with mildly reduced ejection fraction (HFmrEF), heart failure with preserved ejection fraction (HFpEF), cardiomyopathy, randomized trials, ischaemic disease, adenosine monophosphate-activated protein kinase (AMPK), epigenetics, and epi-drugs, with emphasis on 2023–2026 clinical reports. The update identified the Kamel trial (online 2023; print 2024), the Melenovský trial (online 2024; issue 2025), and the Met-HeFT ESC 2026 report [13,14,15].

## 3. Beyond Ejection Fraction: Why Biology Matters
The 2026 ESC framework characterizes HF through disease stage, clinical status, aetiology, comorbidities, imaging, and treatment needs rather than relying primarily on rigid LVEF categories [1]. LVEF remains clinically relevant, particularly for selected therapies and devices, but SGLT2 inhibitors and MRAs are recommended as foundational medical therapy in symptomatic HF independent of LVEF [1]. This evolution strengthens the rationale for studying additional biological heterogeneity: patients with similar stage, LVEF, and symptoms may still differ in metabolic status, endothelial function, inflammatory activation, mitochondrial homeostasis, and myocardial remodelling [4,7,8]. Cardiometabolic and microvascular-inflammatory mechanisms are especially prominent in many patients with HFpEF, whereas HFrEF more often includes primary myocardial injury, ischaemic disease, and adverse ventricular remodelling; substantial overlap nevertheless exists [4,7,28,29]. These observations support a paradigm shift from phenotype-based classification toward mechanism-based characterization [4,7]. Rather than relying exclusively on LVEF, future therapeutic strategies may benefit from identifying the dominant biological processes driving disease in individual patients [25,26]. Within this framework, five interconnected mechanistic domains are candidates for investigating possible heterogeneity in metformin effects: cardiometabolic dysfunction, endothelial dysfunction, chronic inflammation, mitochondrial dysfunction, and fibrosis [6,9,11]. These pathways form an integrated biological network in which metabolic stress promotes endothelial injury and inflammation, leading to mitochondrial dysfunction, extracellular matrix remodeling, and ultimately progressive cardiac dysfunction [8,29,30]. This mechanism-oriented perspective provides the conceptual basis for precision medicine in HF [25,26]. Whether metformin effects differ according to biological profiles in patients with HF remains to be tested [9,10,31]. Under the 2026 ESC classification, HFrEF encompasses LVEF < 50% and HFpEF LVEF ≥ 50%; LVEF remains clinically important but does not fully capture underlying biological heterogeneity [1]. The proposed framework shifts the focus toward dominant mechanistic domains-including cardiometabolic dysfunction, endothelial dysfunction, chronic inflammation, mitochondrial dysfunction and fibrosis-to formulate hypotheses about possible biological alignment [6,30,32]. This conceptual model illustrates how integrating disease biology may support research on metformin within established indications alongside guideline-directed heart failure care [9,26,27]. The framework is hypothesis-generating and requires prospective clinical validation [25,26]. Figure 1 summarizes the relationship between contemporary HF assessment and the complementary mechanism-based research layer. Contemporary ESC 2026 assessment with a complementary mechanism-based research layer. The five biological domains are unvalidated candidate stratifiers for future metformin trials; metformin is not FMT or AMT and should be used only within established indications [1,9,11,25]. In HFrEF, ischaemic injury, loss of viable myocardium, neurohormonal activation, inherited or acquired myocardial disease, and replacement or interstitial fibrosis may dominate. A metabolic phenotype can coexist with these drivers, but correcting insulin resistance cannot be assumed to reverse infarct scar or advanced dilated cardiomyopathy [7,30,33,34,35]. Direct HFrEF evidence includes the Larsen mechanistic trial, the Kamel trial, and the recent Melenovský trial, which investigated physiological or metabolic endpoints rather than definitive clinical benefit [13,14,36]. The larger Met-HeFT report did not demonstrate a clinical outcome benefit in a population with LVEF ≤ 40% [15]. In adjacent ischaemic evidence, the Glycometabolic Intervention as Adjunct to Primary Percutaneous Coronary Intervention in ST-Segment Elevation Myocardial Infarction (GIPS-III) trial did not improve LVEF after myocardial infarction in patients without diabetes; this was a post-infarction population and cannot be treated as a trial of established chronic HF [37]. No dedicated randomized outcome evidence supporting metformin in a biomarker-selected dilated cardiomyopathy population was identified in the targeted update.

## 4. Metformin as a Systems Cardiometabolic Modulator
Although metformin has long been established as a widely used pharmacological therapy for type 2 diabetes, accumulating evidence indicates that its biological actions extend substantially beyond glycaemic control [9,10,12]. Rather than acting through a single molecular target, metformin influences multiple interconnected metabolic, vascular, inflammatory, and cellular stress-response pathways that are implicated in the development and progression of heart failure (HF), supporting its emerging role as a systems cardiometabolic modulator [9,11,38]. At the metabolic level, metformin improves insulin sensitivity, suppresses hepatic gluconeogenesis, and promotes metabolic homeostasis and flexibility [10,11,12]. However, its potential cardiovascular effects extend beyond systemic glucose regulation [9,10]. Experimental and translational studies suggest that metformin can improve endothelial function, at least in part through enhanced nitric oxide bioavailability, attenuation of oxidative stress, and suppression of vascular inflammatory signaling [9,38,39]. In parallel, metformin modulates inflammatory pathways, influences mitochondrial function and quality control through both AMPK-dependent and AMPK-independent mechanisms, and may attenuate adverse cardiac remodeling by targeting pathways involved in fibroblast activation and extracellular matrix deposition [9,11,30]. These interrelated actions provide a mechanistic rationale for investigation, but do not establish additive cardioprotection in treated HF [6,9,30]. Improvement in a metabolic pathway or circulating marker can occur without an improvement in cardiac function or clinical events [13,14,15]. A systems perspective can generate hypotheses about treatment heterogeneity, provided that plausible pathway alignment is distinguished from demonstrated treatment response [9,25,26]. The proposed metabolic, vascular, inflammatory, mitochondrial, and fibrotic actions are summarized in Figure 2. Insulin resistance, obesity, inflammatory activation, or endothelial dysfunction are cand
...[TRUNCATED_AT_MAX_CHARS]
