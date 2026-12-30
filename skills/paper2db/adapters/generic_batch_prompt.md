# Generic Batch Extraction Protocol (Cursor / Claude Code / Codex / WorkBuddy / Ollama)

Use this protocol whenever `run_workflow` is unavailable.

1. Read `corpus/packets/manifest.json` to list pending `batch_XXX.md` files.
2. For each `batch_XXX.md` whose output `corpus/extractions/batch_XXX.json` does **not** yet exist:
   - Send the contents of `batch_XXX.md` in a **single, tool-free turn** (or lightweight subagent with no file/shell tools enabled).
   - Require pure JSON output matching:
     ```json
     {
       "P0001": {
         "is_off_topic": false,
         "records": [
           {
             "...schema_fields...": "...",
             "evidence_quote": "verbatim sentence or TSV row from source"
           }
         ]
       }
     }
     ```
   - Save the returned JSON directly to `corpus/extractions/batch_XXX.json`.
3. Once all batches (or a partial checkpoint) are saved, run:
   ```bash
   python "<skill_dir>/scripts/paper2db.py" ingest --workspace "<ws>"
   python "<skill_dir>/scripts/paper2db.py" audit --workspace "<ws>"
   ```
4. If interrupted mid-way, re-run `pack` — completed papers (`extractions/<paper_id>.json`) are automatically skipped.
