from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "paper2db" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from lib.auditor import run_audit, run_ingest, validate_record
from lib.config import load_domain_pack
from lib.db import connect_db, init_schema, upsert_paper
from lib.fetcher import register_document
from lib.packer import run_pack
from lib.prefilter import run_prefilter
from lib.squeezer import parse_jats_xml, run_squeeze, squeeze_parsed_paper


SAMPLE_JATS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<article>
  <front>
    <article-meta>
      <abstract>
        <p>Sludge-derived biochar catalyst SBC-700 achieved 95.4% bisphenol A degradation in 30 min using PMS.</p>
      </abstract>
    </article-meta>
  </front>
  <body>
    <sec>
      <title>1. Introduction</title>
      <p>Water pollution is a global challenge cited by many prior studies [1-20]. Previous authors reported various materials.</p>
    </sec>
    <sec>
      <title>2. Materials and Methods</title>
      <p>Sewage sludge was pyrolyzed at 700 °C for 120 min. Catalytic tests used 0.2 g/L catalyst, 1.0 mM PMS, 20 mg/L bisphenol A at pH 6.5.</p>
      <table-wrap id="T1">
        <label>Table 1</label>
        <caption>BET surface area and performance</caption>
        <table>
          <thead><tr><th>Catalyst</th><th>BET (m2/g)</th><th>Removal (%)</th><th>k_obs (min-1)</th></tr></thead>
          <tbody>
            <tr><td>SBC-700</td><td>245.8</td><td>95.4</td><td>0.112</td></tr>
            <tr><td>SBC-500</td><td>118.2</td><td>61.0</td><td>0.032</td></tr>
          </tbody>
        </table>
      </table-wrap>
    </sec>
    <sec>
      <title>3. Results and Discussion</title>
      <p>SBC-700 reached 95.4% BPA removal within 30 min with k_obs = 0.112 min-1. Pure adsorption removed only 14.2%.</p>
    </sec>
    <sec>
      <title>Acknowledgements</title>
      <p>Supported by National Science Grant 123456.</p>
    </sec>
    <sec>
      <title>References</title>
      <p>[1] Smith et al. 2019.</p>
    </sec>
  </body>
</article>
"""


def test_installer_resolves_all_five_ides(tmp_path: Path) -> None:
    res = subprocess.run(
        ["node", str(REPO_ROOT / "install.mjs"), "--platform", "all", "--scope", "workspace", "--target", str(tmp_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "antigravity" in res.stdout
    assert "cursor" in res.stdout
    assert "claude" in res.stdout
    assert "workbuddy" in res.stdout
    assert (tmp_path / ".agents" / "skills" / "paper2db" / "SKILL.md").is_file()
    assert (tmp_path / ".cursor" / "skills" / "paper2db" / "SKILL.md").is_file()
    assert (tmp_path / ".claude" / "skills" / "paper2db" / "SKILL.md").is_file()
    assert (tmp_path / ".workbuddy" / "skills" / "paper2db" / "SKILL.md").is_file()


def test_squeezer_trims_boilerplate_and_extracts_tsv(tmp_path: Path) -> None:
    xml_path = tmp_path / "sample.xml"
    xml_path.write_text(SAMPLE_JATS_XML, encoding="utf-8")
    parsed = parse_jats_xml(xml_path)
    pack = load_domain_pack(REPO_ROOT / "skills" / "paper2db" / "domain_packs" / "01_materials_catalysis" / "domain.json")
    squeezed, metrics = squeeze_parsed_paper(parsed, pack)

    assert "1. Introduction" not in squeezed
    assert "Acknowledgements" not in squeezed
    assert "References" not in squeezed
    assert "SBC-700\t245.8\t95.4\t0.112" in squeezed
    assert metrics["squeezed_chars"] < metrics["raw_chars"]


def test_end_to_end_prefilter_pack_ingest_and_grounding_audit(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    pack_dir = REPO_ROOT / "skills" / "paper2db" / "domain_packs" / "01_materials_catalysis"
    pack_cfg = load_domain_pack(pack_dir / "domain.json")

    db_path = ws / "db" / "paper2db.sqlite"
    corpus_dir = ws / "corpus"
    exports_dir = ws / "exports"
    (corpus_dir / "raw").mkdir(parents=True, exist_ok=True)

    conn = connect_db(db_path)
    init_schema(conn)

    # 1 relevant paper + 1 off-topic review
    pid_ok = upsert_paper(
        conn,
        {
            "doi": "10.1000/test.ok",
            "pmcid": "PMC9999991",
            "title": "Sludge-derived biochar catalyst for persulfate degradation of bisphenol A",
            "year": 2024,
            "journal": "Applied Catalysis B",
            "cited_by": 25,
            "is_oa": True,
            "abstract": "Pyrolyzed sewage sludge catalyst activated PMS for 95.4% BPA removal.",
        },
    )
    upsert_paper(
        conn,
        {
            "doi": "10.1000/test.review",
            "title": "A comprehensive review on municipal solid waste management",
            "year": 2023,
            "abstract": "Review of policy frameworks.",
        },
    )
    conn.commit()

    pf = run_prefilter(conn, pack_cfg)
    assert pf == {"keep": 1, "excluded": 1}

    xml_file = corpus_dir / "raw" / f"{pid_ok}_PMC9999991.xml"
    xml_bytes = SAMPLE_JATS_XML.encode("utf-8")
    xml_file.write_bytes(xml_bytes)
    register_document(conn, pid_ok, "main", "jats_xml", "europepmc_oa", xml_file, xml_bytes)
    conn.execute("UPDATE papers SET fetch_status='fetched' WHERE paper_id=?", (pid_ok,))
    conn.commit()

    sq = run_squeeze(conn, corpus_dir, pack_cfg)
    assert sq["processed"] == 1
    assert sq["reduction_pct"] > 0

    pk = run_pack(conn, corpus_dir, pack_cfg, batch_size=5)
    assert pk["batch_count"] == 1
    pkt_file = corpus_dir / "packets" / "batch_001.md"
    assert pkt_file.is_file()

    # Simulate valid grounded batch extraction + 1 hallucinated row to verify rejection
    batch_out = {
        pid_ok: {
            "is_off_topic": False,
            "records": [
                {
                    "reaction_system": "PMS_PDS_Sulfate_Radical",
                    "system_mode": "catalytic_aop",
                    "catalyst_name": "SBC-700",
                    "precursor_material": "sewage sludge",
                    "pyrolysis_temp_C": 700,
                    "bet_surface_area_m2_g": 245.8,
                    "pollutant_name": "bisphenol A",
                    "pollutant_conc_mg_L": 20,
                    "catalyst_dosage_g_L": 0.2,
                    "oxidant_type": "PMS",
                    "oxidant_conc_mM": 1.0,
                    "initial_ph": 6.5,
                    "reaction_time_min": 30,
                    "removal_efficiency_pct": 95.4,
                    "k_obs_min_1": 0.112,
                    "dominant_mechanism": "radical",
                    "evidence_quote": "SBC-700 reached 95.4% BPA removal within 30 min with k_obs = 0.112 min-1.",
                },
                {
                    "reaction_system": "Invalid_Enum_Value",
                    "system_mode": "catalytic_aop",
                    "catalyst_name": "FAKE-CAT",
                    "pollutant_name": "bisphenol A",
                    "removal_efficiency_pct": 99.9,
                    "k_obs_min_1": 0.999,
                    "evidence_quote": "",
                },
            ],
        }
    }
    (corpus_dir / "extractions" / "batch_001.json").write_text(
        json.dumps(batch_out, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    ing = run_ingest(conn, corpus_dir, exports_dir, pack_cfg, pack_dir)
    assert ing["valid_rows"] == 1
    assert ing["flagged_rows"] == 1
    assert Path(ing["csv_path"]).is_file()

    # Check enricher injected MW for bisphenol A
    csv_text = Path(ing["csv_path"]).read_text(encoding="utf-8-sig")
    assert "228.29" in csv_text

    # Re-packing should now skip the cached P0001 paper (resumable!)
    pk_resume = run_pack(conn, corpus_dir, pack_cfg, batch_size=5)
    assert pk_resume["todo_papers"] == 0
    assert pk_resume["skipped_cached"] == 1

    audit = run_audit(conn, pack_cfg, exports_dir)
    assert audit["foreign_key_errors"] == 0
    assert audit["valid_records"] == 1
    assert audit["flagged_records"] == 1
    conn.close()


def test_hallucinated_number_is_flagged() -> None:
    pack_cfg = load_domain_pack(REPO_ROOT / "skills" / "paper2db" / "domain_packs" / "02_clinical_meta" / "domain.json")
    rec = {
        "study_design": "RCT",
        "sample_size_total": 420,
        "intervention_name": "Drug A",
        "primary_outcome": "Mortality",
        "effect_metric": "HR",
        "effect_size": 0.72,
        "p_value": 0.003,
        "evidence_quote": "In 420 patients, Drug A had HR 0.72 (p=0.003).",
    }
    status_ok, _, g_ok, q_ok = validate_record(rec, pack_cfg, "In 420 patients, Drug A had HR 0.72 (p=0.003).")
    assert status_ok == "valid"
    assert g_ok == 1.0
    assert q_ok == 1.0

    rec_fake = dict(rec)
    rec_fake["effect_size"] = 0.33
    rec_fake["sample_size_total"] = 999
    status_bad, notes_bad, g_bad, _ = validate_record(rec_fake, pack_cfg, "In 420 patients, Drug A had HR 0.72 (p=0.003).")
    assert status_bad == "flagged"
    assert g_bad < 0.75
    assert any("ungrounded_nums" in n for n in notes_bad)


def test_paraphrased_evidence_quote_is_flagged() -> None:
    pack_cfg = load_domain_pack(REPO_ROOT / "skills" / "paper2db" / "domain_packs" / "01_materials_catalysis" / "domain.json")
    source_txt = (
        "In this study, BC-700 can remove only 8% of BPAF in a 10 min catalytic process, "
        "corresponding to a pseudo-first-order reaction rate constant (kapp.) of 0.09 min−1."
    )
    rec_paraphrased = {
        "reaction_system": "PMS_PDS_Sulfate_Radical",
        "system_mode": "catalytic_aop",
        "catalyst_name": "BC-700",
        "pollutant_name": "BPAF",
        "reaction_time_min": 10,
        "removal_efficiency_pct": 8,
        "k_obs_min_1": 0.09,
        # Same numbers, but paraphrased/polished quote not verbatim from source
        "evidence_quote": "During a 10 min test, BC-700 achieved merely 8% BPAF degradation with a kinetic rate constant around 0.09 min-1.",
    }
    status, notes, g_num, q_sim = validate_record(rec_paraphrased, pack_cfg, source_txt)
    assert g_num == 1.0
    assert q_sim < 0.85
    assert status == "flagged"
    assert any(n.startswith("ungrounded_quote:") for n in notes)
