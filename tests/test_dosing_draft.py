"""Fase 2 corregida: dosis originales restauradas como draft, no publicadas."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "local_db" / "supplement_dosing.json").read_text(encoding="utf-8"))
ITEMS = {i["slug"]: i for i in DATA["items"]}


def test_110_doses_restored_as_draft_unverified():
    assert len(DATA["items"]) == 110
    for item in DATA["items"]:
        assert item["review_status"] == "draft", item["slug"]
        review = item["dose_review"]
        assert review["label"] == "valor original, sin verificar"
        assert review["source_commit"].startswith("17ecf7c")
        assert review["original"]["standard_dose"]


def test_no_marker_left_in_dosing_file():
    text = (ROOT / "local_db" / "supplement_dosing.json").read_text(encoding="utf-8")
    assert "DOSIS_CLINICA_REMOVIDA" not in text


def test_public_fields_hide_unverified_numbers():
    for item in DATA["items"]:
        assert item["standard_dose"] is None
        assert item["therapeutic_dose"] is None
        assert item["upper_limit"] is None


def test_engine_public_view_hides_original():
    import nutriken_engine as eng
    hit = eng.find_dosing("omega-3")
    assert hit["slug"] == "omega3"
    dumped = json.dumps(hit, ensure_ascii=False)
    assert "250" not in dumped and "dose_review" not in hit
    assert hit["dose_status"] == "en_revision_sin_verificar"


def test_seed_verification_quotes_contain_numbers():
    for slug in ("magnesium", "omega3", "vitd"):
        ver = ITEMS[slug]["dose_review"]["verification"]
        assert ver["sources"], slug
        assert any(any(ch.isdigit() for ch in s["quote"]) for s in ver["sources"])


def test_magnesium_ul_conflict_recorded():
    ver = ITEMS["magnesium"]["dose_review"]["verification"]
    assert ver["status"] == "conflict_pending_human_review"
    quotes = " ".join(s["quote"] for s in ver["sources"])
    assert "350" in quotes and "250" in quotes
