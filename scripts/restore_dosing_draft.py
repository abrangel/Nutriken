#!/usr/bin/env python3
"""Restaura las 110 dosis originales (commit 17ecf7c) como registros DRAFT.

Regla (correccion Fase 2, 26 dic 2026): ocultar un numero sin verificar
es distinto de borrarlo. El valor original se guarda en
``dose_review.original`` marcado "valor original, sin verificar" y NO se
muestra a usuarios: los campos publicos quedan en None hasta que un
humano apruebe el registro (review_status == "reviewed") con una fuente
que contenga la cifra y su cita textual en dose_review.verification.

Uso: python scripts/restore_dosing_draft.py [--commit 17ecf7c]
Idempotente: correrlo dos veces no duplica ni pisa verificaciones.
"""
import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOSING = ROOT / "local_db" / "supplement_dosing.json"
VERIFICATION = ROOT / "local_db" / "dose_verification.json"
ORIGINAL_FIELDS = ("standard_dose", "therapeutic_dose", "upper_limit",
                   "notes_es", "notes_en", "reference", "pubmed_pmids")
PUBLIC_DOSE_FIELDS = ("standard_dose", "therapeutic_dose", "upper_limit")
MARKER = "[DOSIS_CLINICA_REMOVIDA]"


def load_original(commit: str) -> dict:
    raw = subprocess.check_output(
        ["git", "show", f"{commit}:local_db/supplement_dosing.json"],
        cwd=ROOT, text=True)
    return {it["slug"]: it for it in json.loads(raw)["items"]}


def restore(commit: str) -> dict:
    original = load_original(commit)
    data = json.loads(DOSING.read_text(encoding="utf-8"))
    seeds = {}
    if VERIFICATION.exists():
        seeds = json.loads(VERIFICATION.read_text(encoding="utf-8")).get("items", {})
    restored = 0
    for item in data["items"]:
        slug = item["slug"]
        if slug not in original:
            continue
        prev = item.get("dose_review") or {}
        verification = prev.get("verification") or {"status": "pending", "sources": []}
        if slug in seeds and not verification.get("sources"):
            verification = seeds[slug]
        item["review_status"] = prev.get("review_status", "draft") \
            if prev.get("review_status") == "reviewed" else "draft"
        item["dose_review"] = {
            "label": "valor original, sin verificar",
            "source_commit": commit,
            "restored_at": "2026-12-26",
            "original": {f: original[slug].get(f) for f in ORIGINAL_FIELDS},
            "verification": verification,
        }
        if item["review_status"] != "reviewed":
            for field in PUBLIC_DOSE_FIELDS:
                item[field] = None
            for field in ("notes_es", "notes_en"):
                if item.get(field) and MARKER in item[field]:
                    item[field] = item[field].replace(MARKER, "dosis en revision")
        restored += 1
    DOSING.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    return {"restored": restored, "total": len(data["items"])}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", default="17ecf7c")
    args = ap.parse_args()
    result = restore(args.commit)
    print(result)
    sys.exit(0 if result["restored"] == 110 else 1)
