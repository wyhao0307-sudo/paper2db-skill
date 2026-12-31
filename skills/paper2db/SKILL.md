---
name: paper2db
description: Build verifiable, low-token, cross-disciplinary literature databases from scientific papers without burning LLM quota on scripting or raw-text parsing. Works across Antigravity, Cursor, Claude Code, Codex, and WorkBuddy.
---

# paper2db: Low-Token Cross-Disciplinary Literature DB Workflow

You are orchestrating a **deterministic-first** literature database pipeline.
**CRITICAL TOKEN RULE**: NEVER hand-write ad-hoc OpenAlex/Elsevier/XML scraping, table parsing, or CSV export scripts in chat. Run `scripts/paper2db.py` directly via shell.

## 4-Step Execution Protocol

### Step 1: Lock Scope & Domain Pack (1 Turn)
- Inspect available templates under `domain_packs/` (`01_materials_catalysis`, `02_clinical_meta`, `03_social_empirical`, `_template`).
- Ask the user up to 3 boundary questions (target topic/years, target fields/enums, full-text route: OA Europe PMC vs Elsevier TDM API Key).
- Initialize workspace and lock `domain.json` **before** any LLM extraction:
  ```bash
  python "<skill_dir>/scripts/paper2db.py" init --workspace "<ws>" --pack "<pack_name_or_path>"
  ```

### Step 2: Zero-Token Retrieval, Pre-Filter, Fetch & Compression
Run the deterministic CLI pipeline in one chained command:
```bash
python "<skill_dir>/scripts/paper2db.py" search --workspace "<ws>" --query "<query>" --limit 30
python "<skill_dir>/scripts/paper2db.py" prefilter --workspace "<ws>"
python "<skill_dir>/scripts/paper2db.py" fetch --workspace "<ws>" --limit 30
python "<skill_dir>/scripts/paper2db.py" squeeze --workspace "<ws>"
python "<skill_dir>/scripts/paper2db.py" pack --workspace "<ws>" --batch-size 5
```
- `prefilter` drops off-topic papers at **0 LLM cost**.
- `squeeze` extracts XML tables into compact **TSV** and trims `Introduction` / `References` / boilerplate.
- `pack` merges 4–5 compressed papers into `corpus/packets/batch_*.md` and skips already-extracted papers (resumable).

### Step 3: Batch JSON Extraction (IDE-Adaptive)
Do **NOT** spawn heavy tool-enabled agents per single paper. Process `corpus/packets/batch_*.md` using the prompt protocol in `adapters/generic_batch_prompt.md`:
- **Antigravity**: Use `adapters/antigravity_workflow.py` via `run_workflow` (batch-packed `flash` calls + HTTP 429 circuit breaker).
- **Cursor / Claude Code / Codex / WorkBuddy**: Feed each `batch_XXX.md` to your IDE's lightweight subagent or batch turn and save JSON output to `corpus/extractions/batch_XXX.json`.

### Step 4: Zero-Token Grounding Audit & Export
```bash
python "<skill_dir>/scripts/paper2db.py" ingest --workspace "<ws>"
python "<skill_dir>/scripts/paper2db.py" audit --workspace "<ws>"
```
Report only the concise `audit_report.json` metrics (`valid_records`, `avg_numeric_grounding`, `avg_quote_grounding`, `token_payload_reduction_pct`) and spot-check 2 records with the user.
