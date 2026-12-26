"""Auditoria PR#7: marcador nunca al usuario; quotes literales."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
VER = json.loads((ROOT/"local_db"/"dose_verification.json").read_text(encoding="utf-8"))

def test_sanitize_marker_recursive():
    import nutriken_engine as eng
    out = eng.sanitize_public({"a":"Dosis [DOSIS_CLINICA_REMOVIDA]/dia","b":["x [DOSIS_CLINICA_REMOVIDA] y"]})
    dumped=json.dumps(out,ensure_ascii=False)
    assert "DOSIS_CLINICA_REMOVIDA" not in dumped
    assert "dosis en revisión" in dumped

def test_clinical_description_no_marker():
    import nutriken_engine as eng
    for key in eng.CLINICAL_MAP:
        assert "DOSIS_CLINICA_REMOVIDA" not in eng.sanitize_public(eng.get_description(key))

def test_quotes_literal_with_section_and_date():
    assert len(VER["items"])>=20
    for slug,item in VER["items"].items():
        for s in item.get("sources",[]):
            assert s.get("section"), (slug,s)
            assert s.get("retrieved_at")=="2026-12-26", slug
            assert s["quote"] in s["source_text_excerpt"], slug
            assert len(s["source_text_excerpt"])>len(s["quote"]), slug
