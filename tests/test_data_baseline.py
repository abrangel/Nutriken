"""Fase 0 baseline guard: data counts must never drop silently.

Reads only JSON in local_db/; imports no engine code.
If a count legitimately changes, update tests/baseline.json in the same PR.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCAL_DB = ROOT / "local_db"
BASELINE = json.loads((ROOT / "tests" / "baseline.json").read_text(encoding="utf-8"))["counts"]


def _load(name):
    return json.loads((LOCAL_DB / name).read_text(encoding="utf-8"))


def current_counts():
    interactions = _load("herb_drug_interactions.json").get("interactions_by_herb", {})
    return {
        "supplement_dosing_items": len(_load("supplement_dosing.json").get("items", [])),
        "herbs_evidence": len(_load("herbs_evidence.json")),
        "botanical_index": len(_load("botanical_index.json")),
        "herb_drug_interaction_lines": sum(
            len(v) if isinstance(v, (list, dict)) else 1 for v in interactions.values()
        ),
        "herbs_with_interactions": len(interactions),
        "drug_classes": len(_load("drug_classes.json")),
        "pharmgkb_nutrition": len(_load("pharmgkb_nutrition.json")),
        "pharmgkb_genes_nutrition": len(_load("pharmgkb_genes_nutrition.json")),
    }


def test_counts_do_not_drop_below_baseline():
    current = current_counts()
    dropped = {k: (current[k], BASELINE[k]) for k in BASELINE if current[k] < BASELINE[k]}
    assert not dropped, f"Conteos por debajo del baseline (actual, baseline): {dropped}"
