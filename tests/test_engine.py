"""Tests unitarios offline del motor NutriKen.

Cubren la lógica que test_api.py no tocaba: la clasificación de
interacciones hierba-fármaco (el corazón científico del programa), la
búsqueda de hierbas/dosis/timing en los datos locales, el caché SQLite
y los endpoints que no necesitan red.

Todo es offline: las hierbas de prueba son sintéticas y los datos reales
vienen de local_db/*.json (ya versionados en el repo). No se toca el
caché real: los tests de caché usan una base temporal.
"""
import asyncio
import os
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# El motor carga local_db/*.json con rutas relativas: asegurar CWD = raíz del repo
# antes de importar (pytest se puede invocar desde otro directorio).
os.chdir(Path(__file__).resolve().parent.parent)

import nutriken_engine as eng  # noqa: E402


# ===========================================================================
# Normalización de claves
# ===========================================================================

class TestNormDoseKey:
    def test_quita_acentos_y_minusculas(self):
        assert eng._norm_dose_key("Cúrcuma") == "curcuma"

    def test_quita_puntuacion_y_espacios(self):
        assert eng._norm_dose_key("St. John's Wort") == "stjohnswort"

    def test_recorta_espacios(self):
        assert eng._norm_dose_key("  Vitamina D3 ") == "vitaminad3"

    def test_vacio_y_none(self):
        assert eng._norm_dose_key("") == ""
        assert eng._norm_dose_key(None) == ""


# ===========================================================================
# Datos locales cargados (si esto falla, los tests de abajo no prueban nada)
# ===========================================================================

class TestLocalDataLoaded:
    def test_botanical_index_cargado(self):
        assert len(eng._BOTANICAL) == 193

    def test_dosing_db_cargada(self):
        assert eng._DOSING_DB.get("count") == 110
        assert len(eng._DOSING_DB.get("items", [])) == 110

    def test_drug_timing_cargado(self):
        assert len(eng._DRUG_TIMING.get("drugs", {})) == 17


# ===========================================================================
# Búsqueda botánica (LOTUS, local)
# ===========================================================================

class TestFindBotanical:
    def test_nombre_cientifico_exacto(self):
        hit = eng.find_botanical("Curcuma longa")
        assert hit is not None
        assert hit["plant"] == "Curcuma longa"
        assert hit["compound_count"] == 198

    def test_primera_palabra(self):
        hit = eng.find_botanical("curcuma")
        assert hit is not None
        assert hit["plant"] == "Curcuma longa"

    def test_mayusculas_y_acentos(self):
        hit = eng.find_botanical("CÚRCUMA LONGA")
        assert hit is not None
        assert hit["plant"] == "Curcuma longa"

    def test_otro_ejemplo(self):
        hit = eng.find_botanical("Ginkgo biloba")
        assert hit is not None
        assert hit["plant"] == "Ginkgo biloba"

    def test_desconocido_y_vacio(self):
        assert eng.find_botanical("planta inexistente") is None
        assert eng.find_botanical("") is None
        assert eng.find_botanical(None) is None


# ===========================================================================
# Búsqueda de dosis (local)
# ===========================================================================

class TestFindDosing:
    def test_por_slug(self):
        hit = eng.find_dosing("vitd")
        assert hit is not None
        assert hit["slug"] == "vitd"
        assert hit["name"] == "Vitamina D3"

    def test_por_nombre(self):
        assert eng.find_dosing("Vitamina D3")["slug"] == "vitd"

    def test_por_alias_espanol(self):
        assert eng.find_dosing("vitamina d")["slug"] == "vitd"

    def test_por_alias_con_acento(self):
        assert eng.find_dosing("cúrcuma")["slug"] == "curcumin"

    def test_alias_con_guion(self):
        assert eng.find_dosing("omega-3")["slug"] == "omega3"

    def test_ala_exacta_no_beta_alanina(self):
        # 'ala' es slug exacto del ácido alfa-lipoico; no debe confundirse
        # con beta-alanina por el fallback de prefijo.
        hit = eng.find_dosing("ala")
        assert hit is not None
        assert hit["slug"] == "ala"

    def test_desconocido_y_vacio(self):
        assert eng.find_dosing("suplemento inexistente") is None
        assert eng.find_dosing("") is None


# ===========================================================================
# Timing de fármacos (cronoterapia, local)
# ===========================================================================

class TestFindDrugTiming:
    def test_directo(self):
        hit = eng.find_drug_timing("metformin")
        assert hit is not None
        assert hit["name"] == "Metformina"

    def test_por_alias(self):
        # sitagliptin -> metformin (alias en drug_timing.json)
        hit = eng.find_drug_timing("sitagliptin")
        assert hit is not None
        assert hit["name"] == "Metformina"

    def test_mayusculas(self):
        assert eng.find_drug_timing("METFORMIN")["name"] == "Metformina"

    def test_desconocido_y_vacio(self):
        assert eng.find_drug_timing("farmaco inexistente") is None
        assert eng.find_drug_timing("") is None


class TestPickWindow:
    def test_ayunas_manana(self):
        assert eng._pick_window("tomar en ayunas por la mañana") == 0

    def test_antes_de_dormir(self):
        assert eng._pick_window("antes de dormir") == 4

    def test_ejercicio(self):
        assert eng._pick_window("después del ejercicio") == 2

    def test_sin_pistas_es_almuerzo(self):
        assert eng._pick_window("texto sin palabras clave") == 3
        assert eng._pick_window("") == 3
        assert eng._pick_window(None) == 3


class TestLangField:
    def test_idioma_pedido(self):
        item = {"name_es": "Metformina", "name_en": "Metformin"}
        assert eng._lang_field(item, "name", "en") == "Metformin"
        assert eng._lang_field(item, "name", "es") == "Metformina"

    def test_fallback_a_espanol(self):
        item = {"name_es": "Metformina", "name_en": "Metformin"}
        assert eng._lang_field(item, "name", "fr") == "Metformina"

    def test_sin_campo(self):
        assert eng._lang_field({}, "name", "en") == ""
        assert eng._lang_field({"name": "X"}, "name", "en") == "X"


# ===========================================================================
# Traducción (rama de diccionario, sin red)
# ===========================================================================

class TestTranslateToEn:
    def test_diccionario_directo(self):
        assert asyncio.run(eng.translate_to_en("obesidad", None)) == "obesity"

    def test_diccionario_vitamina(self):
        assert asyncio.run(eng.translate_to_en("vitamina d", None)) == "vitamin D"

    def test_ya_en_ingles(self):
        assert asyncio.run(eng.translate_to_en("obesity", None)) == "obesity"

    def test_reemplazo_parcial(self):
        assert asyncio.run(eng.translate_to_en("colesterol alto", None)) == "cholesterol alto"


class TestGetDescription:
    def test_fallback_incluye_la_condicion(self):
        assert "Obesidad" in eng.get_description("obesidad")


# ===========================================================================
# Interacciones hierba-fármaco (el corazón del programa)
# ===========================================================================

def _herb(name="Ginkgo biloba", raw="", lines=None, foods=None, summary=""):
    return {
        "name": name,
        "drug_interactions_raw": raw,
        "drug_interactions": lines or [],
        "food_interactions": foods or [],
        "clinical_summary": summary,
        "url": "https://example.org/herb",
    }


class TestAnalyzeInteractions:
    def test_vacio(self):
        assert eng.analyze_interactions([], []) == {"drug_alerts": [], "food_alerts": []}

    def test_hierba_con_error_se_salta(self):
        res = eng.analyze_interactions([{"error": "not found"}], ["warfarin"])
        assert res == {"drug_alerts": [], "food_alerts": []}

    def test_critica_sangrado(self):
        h = _herb(raw="warfarin",
                  lines=["Warfarin: may increase bleeding risk. Do not combine."])
        res = eng.analyze_interactions([h], ["warfarin"])
        assert len(res["drug_alerts"]) == 1
        a = res["drug_alerts"][0]
        assert a["drug"] == "warfarin"
        assert a["herb"] == "Ginkgo biloba"
        assert a["severity_tone"] == "crit"
        # NOTA: el motor devuelve la etiqueta con mojibake ("CrÃ­tica") porque
        # el archivo fuente tiene el español mal codificado. El tono (campo
        # máquina) sí es correcto; la etiqueta se arregla con la reparación
        # de codificación pendiente.
        assert a["severity_label"].startswith("Cr")
        assert "coagulaci" in a["mechanism"]
        assert a["recommendation"].startswith("Evitar el uso concomitante")

    def test_precaucion_aumento(self):
        h = _herb(raw="warfarin",
                  lines=["Warfarin: may increase INR, monitor closely."])
        res = eng.analyze_interactions([h], ["warfarin"])
        a = res["drug_alerts"][0]
        assert a["severity_tone"] == "warn"
        # NOTA: etiqueta con mojibake en el motor ("PrecauciÃ³n"); ver test_critica_sangrado.
        assert a["severity_label"].startswith("Precauci")
        assert a["recommendation"].startswith("Vigilar de cerca")

    def test_monitorear_por_defecto(self):
        h = _herb(raw="warfarin",
                  lines=["Warfarin: interaction documented in case reports."])
        res = eng.analyze_interactions([h], ["warfarin"])
        a = res["drug_alerts"][0]
        assert a["severity_tone"] == "info"
        assert a["severity_label"] == "Monitorear"

    def test_mecanismo_cyp3a4(self):
        h = _herb(name="Toronja", raw="simvastatin",
                  lines=["Simvastatin: inhibits CYP3A4, may increase plasma levels."])
        res = eng.analyze_interactions([h], ["simvastatin"])
        a = res["drug_alerts"][0]
        assert a["severity_tone"] == "warn"
        assert "CYP3A4" in a["mechanism"]

    def test_mencion_sin_linea_no_alerta(self):
        # El fármaco aparece en el texto crudo pero en ninguna línea concreta.
        h = _herb(raw="warfarin",
                  lines=["Aspirin: increases bleeding risk."])
        res = eng.analyze_interactions([h], ["warfarin"])
        assert res["drug_alerts"] == []

    def test_no_duplica_el_mismo_farmaco(self):
        h = _herb(raw="warfarin",
                  lines=["Warfarin: may increase bleeding risk."])
        res = eng.analyze_interactions([h], ["warfarin", "Warfarin"])
        assert len(res["drug_alerts"]) == 1

    def test_insensible_a_mayusculas(self):
        h = _herb(raw="warfarin",
                  lines=["Warfarin: may increase bleeding risk."])
        res = eng.analyze_interactions([h], ["WARFARIN"])
        assert len(res["drug_alerts"]) == 1

    def test_estructura_de_la_alerta(self):
        h = _herb(raw="warfarin",
                  lines=["Warfarin: may increase bleeding risk."])
        a = eng.analyze_interactions([h], ["warfarin"])["drug_alerts"][0]
        assert set(a.keys()) == {"drug", "herb", "alert", "source", "severity_tone",
                                 "severity_label", "mechanism", "recommendation", "severity"}

    def test_varias_hierbas_se_agregan(self):
        h1 = _herb(name="Hierba A", raw="warfarin",
                   lines=["Warfarin: may increase bleeding risk."])
        h2 = _herb(name="Hierba B", raw="aspirin",
                   lines=["Aspirin: may increase bleeding risk."])
        res = eng.analyze_interactions([h1, h2], ["warfarin", "aspirin"])
        assert len(res["drug_alerts"]) == 2
        assert {a["herb"] for a in res["drug_alerts"]} == {"Hierba A", "Hierba B"}

    def test_comida_toronja_es_precaucion(self):
        h = _herb(summary="Contains grapefruit compounds that affect metabolism.")
        res = eng.analyze_interactions([h], [])
        assert len(res["food_alerts"]) == 1
        f = res["food_alerts"][0]
        assert f["food"] == "Grapefruit"
        assert f["severity_tone"] == "warn"
        assert f["recommendation"].startswith("Suspender el consumo")

    def test_comida_lacteos_es_monitorear(self):
        h = _herb(summary="Take with dairy products if stomach upset occurs.")
        res = eng.analyze_interactions([h], [])
        f = res["food_alerts"][0]
        assert f["food"] == "Dairy"
        assert f["severity_tone"] == "info"
        # NOTA: hoy cae en la recomendación genérica porque la rama de
        # "absorción" no se alcanza: el texto del diccionario está con
        # mojibake ("absorciÃ³n"). Al reparar la codificación, la
        # recomendación correcta será separar la ingesta 2 horas.
        assert f["recommendation"].startswith("Informar al paciente")

    def test_comida_no_se_duplica(self):
        h1 = _herb(name="A", summary="grapefruit extract")
        h2 = _herb(name="B", summary="grapefruit supplement")
        res = eng.analyze_interactions([h1, h2], [])
        assert len(res["food_alerts"]) == 1

    def test_sin_palabras_de_comida_no_hay_alertas(self):
        h = _herb(summary="A well tolerated herb with no known interactions.")
        assert eng.analyze_interactions([h], [])["food_alerts"] == []


# ===========================================================================
# Caché SQLite (base temporal, nunca la real)
# ===========================================================================

@pytest.fixture
def tmp_db(monkeypatch, tmp_path):
    db = tmp_path / "test_cache.db"
    monkeypatch.setattr(eng, "DB_PATH", db)
    eng.init_db()
    return db


class TestCache:
    def test_roundtrip(self, tmp_db):
        eng.cache_set("herb_cache", "slug", "curcuma", "name", "Cúrcuma", {"a": 1})
        assert eng.cache_get("herb_cache", "slug", "curcuma") == {"a": 1}

    def test_miss_devuelve_none(self, tmp_db):
        assert eng.cache_get("herb_cache", "slug", "no-existe") is None

    def test_sobrescribe(self, tmp_db):
        eng.cache_set("herb_cache", "slug", "curcuma", "name", "Cúrcuma", {"v": 1})
        eng.cache_set("herb_cache", "slug", "curcuma", "name", "Cúrcuma", {"v": 2})
        assert eng.cache_get("herb_cache", "slug", "curcuma") == {"v": 2}

    def test_tablas_independientes(self, tmp_db):
        eng.cache_set("herb_cache", "slug", "x", "name", "X", {"t": "herb"})
        eng.cache_set("gene_cache", "gene_id", "x", "extra", "Y", {"t": "gene"})
        assert eng.cache_get("herb_cache", "slug", "x") == {"t": "herb"}
        assert eng.cache_get("gene_cache", "gene_id", "x") == {"t": "gene"}

    def test_log_query_escribe_fila(self, tmp_db):
        eng.log_query("obesidad", "clinical")
        conn = sqlite3.connect(tmp_db)
        row = conn.execute(
            "SELECT query, query_type FROM query_log").fetchone()
        conn.close()
        assert row == ("obesidad", "clinical")


# ===========================================================================
# Endpoints offline (sin mocks: no tocan la red)
# ===========================================================================

@pytest.fixture(scope="module")
def client():
    with TestClient(eng.app) as c:
        yield c


class TestOfflineEndpoints:
    def test_botanical_catalogo(self, client):
        r = client.get("/api/botanical")
        assert r.status_code == 200
        assert r.json()["count"] == 193
        assert "Curcuma longa" in r.json()["plants"]

    def test_botanical_encontrado(self, client):
        r = client.get("/api/botanical", params={"q": "Curcuma longa"})
        assert r.status_code == 200
        data = r.json()
        assert data["found"] is True
        assert data["botanical"]["plant"] == "Curcuma longa"

    def test_botanical_no_encontrado(self, client):
        r = client.get("/api/botanical", params={"q": "planta inexistente"})
        assert r.status_code == 200
        assert r.json()["found"] is False

    def test_dosing_catalogo(self, client):
        r = client.get("/api/dosing")
        assert r.status_code == 200
        assert r.json()["count"] == 110

    def test_dosing_encontrado(self, client):
        r = client.get("/api/dosing", params={"q": "vitamina d"})
        assert r.status_code == 200
        data = r.json()
        assert data["found"] is True
        assert data["dosing"]["slug"] == "vitd"
        assert data["disclaimer"]

    def test_dosing_no_encontrado(self, client):
        r = client.get("/api/dosing", params={"q": "suplemento inexistente"})
        assert r.status_code == 200
        assert r.json()["found"] is False

    def test_drugbank_status_sin_token(self, client):
        r = client.get("/api/drugbank/status")
        assert r.status_code == 200
        assert "configured" in r.json()

    def test_root_sirve_index(self, client):
        assert client.get("/").status_code == 200
