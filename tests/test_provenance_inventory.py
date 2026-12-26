"""Fase 9 (guía §13/§14) + correcciones auditoría Claude 26 dic 2026.

El inventario debe servir como cola de revisión médica (contenido, no solo
conteos) y --check debe verificar de verdad contra el baseline y el CSV.
"""
import csv
import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).parent.parent
spec = importlib.util.spec_from_file_location(
    "prov", ROOT / "scripts" / "provenance_inventory.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_counts_match_baseline():
    baseline = json.loads((ROOT / "tests" / "baseline.json").read_text())
    actual = mod.counts(mod.rows())
    for kind, key in mod.BASELINE_KEYS.items():
        assert actual[kind] == baseline["counts"][key], kind
    assert sum(actual.values()) == 1009


def test_all_draft():
    assert all(r["review_status"] == "draft" for r in mod.rows())


def test_interaction_rows_carry_review_content():
    inter = [r for r in mod.rows() if r["kind"] == "interaction"]
    assert inter
    for r in inter:
        assert r["slug"] and r["drug_or_class"] and r["severity"]
        assert r["claim_text"] and r["source"]
    # Ejemplo conocido: hierba de San Juan + anticoagulantes, severidad alta.
    hyper = [r for r in inter if r["slug"] == "hypericum"
             and r["drug_or_class"] == "anticoagulantes"]
    assert hyper and hyper[0]["severity"] == "alta"
    assert "warfarina" in hyper[0]["claim_text"].lower()


def test_dose_and_evidence_rows_carry_source_and_pmids():
    for kind in ("dose", "herb_evidence"):
        sample = [r for r in mod.rows() if r["kind"] == kind]
        assert sample
        assert any(r["source"] and r["pmid_count"] > 0 and r["pmids"]
                   for r in sample), kind


def test_check_passes_on_current_data_and_csv():
    assert mod.check() == []
    assert mod.main(["--check"]) == 0


def test_check_fails_when_count_drifts_from_baseline(tmp_path):
    row_list = mod.rows()[:-1]  # una fila menos: debe fallar, no pasar
    errors = mod.check(row_list=row_list)
    assert errors and any("baseline" in e for e in errors)


def test_check_fails_when_csv_is_stale(tmp_path):
    stale = tmp_path / "provenance_inventory.csv"
    with stale.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(mod.COLUMNS)
        w.writerow(["dose", "x"] + [""] * (len(mod.COLUMNS) - 2))
    errors = mod.check(csv_path=stale)
    assert errors and any("difiere" in e for e in errors)


def test_csv_on_disk_has_content_columns():
    with (ROOT / "reports" / "provenance_inventory.csv").open(
            newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == mod.COLUMNS
        rows = list(reader)
    assert len(rows) == 1009
    assert any(r["kind"] == "interaction" and r["drug_or_class"]
               and r["severity"] and r["claim_text"] and r["source"]
               for r in rows)
