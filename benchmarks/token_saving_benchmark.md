# Token & Quota Benchmark Report

## 1. Baseline Diagnosis (Real 273-Paper Dialogue Log)

Source observation from a real 12-round literature database construction session:
- **Main conversation**: 12 rounds, `482,102` extracted text chars, `195` parent tool calls (writing/editing ETL, scraper, ingestion, and audit scripts iteratively in chat).
- **Stage 3 extraction**: ~297 single-paper `research` subagent calls (`run_workflow` with `model="flash"`), embedding raw full-text Markdown (up to `70.7 KB` per paper) plus full agent system prompt and tool schemas on every single paper.
- **Wasted calls**:
  - 24 pilot papers were extracted twice (Schema v1 -> v2 rework).
  - 16 out of 273 papers were discovered to be off-topic *after* full LLM extraction.
  - Hit `HTTP 429 ResourceExhausted` twice (at 66/273 and 222/273), requiring manual user intervention and 4-hour waits.

## 2. Live Measured Demo (`paper2db-skill`, `01_materials_catalysis`)

Real open-access run against Europe PMC (`query="biochar persulfate bisphenol"`, `--limit 8 --oa-only`):
1. **Stage 1 (`search`)**: 8 unique papers indexed into SQLite + FTS5 (`0` LLM tokens).
2. **Stage 1.5 (`prefilter`)**: Kept `2` relevant papers, excluded `6` off-topic/review papers (`0` LLM tokens).
3. **Stage 2 (`fetch`)**: Downloaded `2` official Europe PMC JATS XMLs (`153,723` bytes + `134,227` bytes = `287,950` bytes total).
4. **Stage 2.5 (`squeeze`)**:
   - Parsed full text (`81,001` chars) compressed to `32,512` chars (**`59.86%`** text reduction; **`88.71%`** reduction vs raw XML bytes).
   - `Materials and Methods` ordered before `Results and Discussion` so MDPI-style trailing Methods sections are never truncated.
   - Tables extracted natively into compact TSV instead of verbose Markdown pipes.
5. **Stage 3.0 (`pack`)**: Both papers merged into `1` single tool-free Batch Packet (`batch_001.md`) instead of `2` heavy subagent launches.
6. **Stage 4 (`ingest` + `audit`)**:
   - `P0003` (secondary ML meta-study) cleanly marked `is_off_topic=true`.
   - `P0002` yielded `5` structured experimental rows (`4` catalytic + `1` adsorption control).
   - `foreign_key_errors = 0`, `valid_records = 5`, `flagged_records = 0`, `avg_numeric_grounding = 1.0`, `avg_quote_grounding = 1.0` (`100%`).

## 3. Cross-Disciplinary Live Demo (`02_clinical_meta`)

Real open-access run against Europe PMC (`query="randomized placebo metformin mortality"`, `--limit 8 --oa-only`):
1. **Stage 1 (`search`)**: 8 unique papers indexed (`0` LLM tokens).
2. **Stage 1.5 (`prefilter`)**: Kept `3` relevant clinical papers, excluded `5` off-topic/review papers (`0` LLM tokens).
3. **Stage 2 (`fetch`, `--limit 2`)**: Downloaded `2` official Europe PMC JATS XMLs (`179,508` bytes + `179,129` bytes = `358,637` bytes total).
4. **Stage 2.5 (`squeeze`)**: Parsed full text (`113,941` chars) compressed to `32,429` chars (**`71.54%`** text reduction; **`90.96%`** vs raw XML bytes).
5. **Stage 3.0 (`pack`)**: Both papers packed into `1` single Batch Packet (`batch_001.md`).
6. **Stage 4 (`ingest` + `audit`)**:
   - `P0002` (narrative framework paper) cleanly marked `is_off_topic=true`.
   - `P0003` (ACTIV-6 RCT, `n=2983`) yielded `3` clinical endpoint rows (Day 180 PASCD RR `0.79`, Clinician-diagnosed long COVID RR `0.495`, Day 120 Symptom burden OR `0.65`).
   - `foreign_key_errors = 0`, `valid_records = 3`, `flagged_records = 0`, `avg_numeric_grounding = 1.0`, `avg_quote_grounding = 1.0` (`100%`).

