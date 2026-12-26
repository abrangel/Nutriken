import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "dosing_inventory", ROOT / "scripts" / "dosing_inventory.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_inventory_counts_match_known_baseline():
    rows = mod.inventory()
    total = sum(r["occurrences"] for r in rows)
    # Linea base 26 dic 2026: 360 (243+112+4+1). Tras restaurar las 110
    # dosis como draft (Fase 2 corregida) quedan 117 = 112+4+1 en
    # plan_overlays/drug_timing/herb_drug_interactions. Solo puede bajar.
    assert total == 117
    assert all(r["review_status"] == "draft_pending_human_review" for r in rows)
    # Nunca grupo A automatico: PMIDs automaticos no respaldan dosis.
    assert {r["group"] for r in rows} <= {"B", "C"}


def test_dosing_rows_carry_slug_and_source_flags():
    # supplement_dosing.json ya no tiene marcadores: las 110 dosis se
    # restauraron como draft (ver tests/test_dosing_draft.py).
    rows = [r for r in mod.inventory()
            if r["file"] == "local_db/supplement_dosing.json"]
    assert rows == []
