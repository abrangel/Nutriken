"""Fase 1 (guía de mejora segura): seguridad del motor de interacciones.

Tests escritos antes de la corrección (rojo -> verde):
1. Una alerta leve de una hierba no oculta la crítica de otra (seen_drugs).
2. Nombres en español y marcas comerciales coinciden (alias ES/EN).
3. Un fármaco desconocido se reporta como no evaluado, nunca como seguro.
4. Todas las líneas relevantes de un par (hierba, fármaco), crítica primero.
5. Negaciones ("no bleeding risk") no disparan severidad crítica.

Nota clínica: Sintrom es acenocumarol, NO warfarina. La guía lo ponía como
alias de warfarina en su ejemplo; aquí se prueba como su propio fármaco para
no inventar una equivalencia clínica falsa.
"""
import nutriken_engine as eng


def herb(name, lines):
    return {
        "name": name,
        "drug_interactions": lines,
        "drug_interactions_raw": " ".join(lines),
        "food_interactions": [],
        "clinical_summary": "",
        "url": "https://example.org/herb",
    }


def test_critical_not_hidden_by_mild_alert():
    a = herb("HerbA", ["Warfarin: monitor INR"])
    b = herb("HerbB", ["Warfarin: may increase bleeding; avoid"])
    out = eng.analyze_interactions([a, b], ["warfarin"])
    assert any(
        x["severity_tone"] == "crit" and x["herb"] == "HerbB"
        for x in out["drug_alerts"]
    )
    # Ambas hierbas aparecen: la deduplicación es por par (hierba, fármaco).
    assert {x["herb"] for x in out["drug_alerts"]} == {"HerbA", "HerbB"}


def test_spanish_and_brand_names_match():
    h = herb("HerbB", ["Warfarin: may increase bleeding; avoid"])
    for name in ["warfarin", "warfarina", "Coumadin", "WARFARINA"]:
        out = eng.analyze_interactions([h], [name])
        assert out["drug_alerts"], name
        assert out["not_evaluated"] == [], name


def test_sintrom_is_acenocoumarol_not_warfarin():
    h = herb("HerbB", ["Warfarin: may increase bleeding; avoid"])
    out = eng.analyze_interactions([h], ["Sintrom"])
    # No debe fingir una alerta de warfarina para otro fármaco.
    assert out["drug_alerts"] == []
    # Pero sí es un fármaco reconocido (evaluado, sin alerta en estas hierbas).
    assert out["not_evaluated"] == []
    h2 = herb("HerbC", ["Acenocoumarol: may increase bleeding; avoid"])
    out2 = eng.analyze_interactions([h2], ["Sintrom"])
    assert out2["drug_alerts"]


def test_unknown_drug_is_not_reported_as_safe():
    h = herb("HerbB", ["Warfarin: avoid"])
    out = eng.analyze_interactions([h], ["fármacoinexistente"])
    assert out["drug_alerts"] == []
    assert out["not_evaluated"] == ["fármacoinexistente"]


def test_known_drug_without_alert_is_evaluated():
    h = herb("HerbB", ["Aspirin: increases bleeding risk."])
    out = eng.analyze_interactions([h], ["warfarina"])
    assert out["drug_alerts"] == []
    assert out["not_evaluated"] == []


def test_all_lines_per_pair_critical_first():
    h = herb("HerbA", [
        "Warfarin: interaction documented in case reports.",
        "Warfarin: may increase bleeding; avoid combination.",
        "Warfarin: may increase INR, monitor closely.",
    ])
    out = eng.analyze_interactions([h], ["warfarin"])
    tones = [x["severity_tone"] for x in out["drug_alerts"]]
    assert tones == ["crit", "warn", "info"]


def test_negation_does_not_trigger_critical():
    h = herb("HerbA", ["Warfarin: no bleeding risk was observed in the study."])
    out = eng.analyze_interactions([h], ["warfarin"])
    assert out["drug_alerts"]
    assert out["drug_alerts"][0]["severity_tone"] != "crit"


def test_duplicate_drug_input_deduped_by_canonical():
    h = herb("HerbA", ["Warfarin: may increase bleeding; avoid"])
    out = eng.analyze_interactions([h], ["warfarin", "Warfarina", "Coumadin"])
    assert len(out["drug_alerts"]) == 1


def test_accented_spanish_alias_matches():
    h = herb("HerbA", ["Apixaban: may increase bleeding; avoid"])
    out = eng.analyze_interactions([h], ["apixabán"])
    assert out["drug_alerts"]
    assert out["not_evaluated"] == []


# --- Auditoría Claude 26 dic 2026, punto 2: negaciones que bajaban la
# severidad. Un no/not en la línea suprimía cualquier término de riesgo;
# la negación solo debe afectar al término inmediato de su cláusula.

def test_negation_in_other_clause_does_not_suppress_avoid():
    h = herb("HerbA", ["Warfarin: no evidence of safety; avoid combination"])
    out = eng.analyze_interactions([h], ["warfarin"])
    assert out["drug_alerts"][0]["severity_tone"] == "crit"


def test_should_not_be_combined_is_critical():
    h = herb("HerbA", ["Warfarin: should not be combined"])
    out = eng.analyze_interactions([h], ["warfarin"])
    assert out["drug_alerts"][0]["severity_tone"] == "crit"


def test_not_recommended_is_critical():
    h = herb("HerbA", ["Warfarin: not recommended with anticoagulants"])
    out = eng.analyze_interactions([h], ["warfarin"])
    assert out["drug_alerts"][0]["severity_tone"] == "crit"


def test_immediate_negation_still_suppresses():
    # La negación inmediata sí cuenta: no debe disparar crítica.
    for line in ["Warfarin: no bleeding risk was observed in the study.",
                 "Warfarin: without increased bleeding risk in trials."]:
        h = herb("HerbA", [line])
        out = eng.analyze_interactions([h], ["warfarin"])
        assert out["drug_alerts"][0]["severity_tone"] != "crit", line


# --- Auditoría Claude 26 dic 2026, punto 3: "reconocido" no es "cubierto".
# Fármaco reconocido sin datos para esa hierba debe decir "sin datos para
# este par", nunca leerse como "sin interacción".

def test_known_drug_no_data_for_pair_is_explicit():
    h = herb("HerbB", ["Aspirin: increases bleeding risk."])
    out = eng.analyze_interactions([h], ["warfarina"])
    assert out["drug_alerts"] == []
    assert out["not_evaluated"] == []
    assert out["no_data_pairs"] == [{
        "herb": "HerbB", "drug": "warfarina",
        "status": "sin_datos_para_este_par",
    }]


def test_no_data_pairs_only_for_pairs_without_alert():
    a = herb("HerbA", ["Warfarin: may increase bleeding; avoid"])
    b = herb("HerbB", ["Aspirin: increases bleeding risk."])
    out = eng.analyze_interactions([a, b], ["warfarin", "aspirin"])
    pairs = {(p["herb"], p["drug"]) for p in out["no_data_pairs"]}
    # HerbA+aspirin y HerbB+warfarin no tienen datos; los otros dos pares sí.
    assert pairs == {("HerbA", "aspirin"), ("HerbB", "warfarin")}


def test_unknown_drug_stays_not_evaluated_not_no_data():
    h = herb("HerbB", ["Warfarin: avoid"])
    out = eng.analyze_interactions([h], ["fármacoinexistente"])
    assert out["not_evaluated"] == ["fármacoinexistente"]
    assert out["no_data_pairs"] == []
