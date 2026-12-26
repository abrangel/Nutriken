#!/usr/bin/env python3
"""Inventario de procedencia (guía §13/§14). Solo lectura; todo draft.

Genera reports/provenance_inventory.csv como cola de revisión médica: cada
fila lleva el contenido de la afirmación (fármaco/clase, severidad, texto,
mecanismo, evidencia y fuente), no solo conteos. Ningún registro se marca
revisado aquí: los PMID actuales vienen de búsqueda automática y no
respaldan la afirmación hasta verificar la cita textual (guía §13).

Uso:
    python scripts/provenance_inventory.py           # regenera el CSV
    python scripts/provenance_inventory.py --check   # verifica contra
        tests/baseline.json y contra el CSV en disco; exit 1 si difiere
"""
import csv
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "reports" / "provenance_inventory.csv"
BASELINE_PATH = ROOT / "tests" / "baseline.json"

COLUMNS = [
    "kind", "slug", "name", "drug_or_class", "severity", "claim_text",
    "mechanism", "evidence", "source", "pmids", "pmid_count",
    "has_source", "review_status",
]

# kind -> clave de conteo en tests/baseline.json
BASELINE_KEYS = {
    "dose": "supplement_dosing_items",
    "interaction": "herb_drug_interaction_lines",
    "herb_evidence": "herbs_evidence",
}


def load(name):
    return json.loads((ROOT / "local_db" / name).read_text(encoding="utf-8"))


def _row(kind, slug, name="", drug_or_class="", severity="", claim_text="",
         mechanism="", evidence="", source="", pmids=None):
    pmids = [str(p) for p in (pmids or [])]
    return {
        "kind": kind,
        "slug": slug or "",
        "name": name or "",
        "drug_or_class": drug_or_class or "",
        "severity": severity or "",
        "claim_text": claim_text or "",
        "mechanism": mechanism or "",
        "evidence": evidence or "",
        "source": source or "",
        "pmids": ";".join(pmids),
        "pmid_count": len(pmids),
        "has_source": bool(source),
        "review_status": "draft",
    }


def rows():
    out = []

    dosing = load("supplement_dosing.json")
    entries = dosing.get("items", dosing) if isinstance(dosing, dict) else dosing
    if isinstance(entries, dict):
        entries = list(entries.values())
    for e in entries if isinstance(entries, list) else []:
        if not isinstance(e, dict):
            continue
        claim = " | ".join(
            str(e[k]) for k in ("standard_dose", "therapeutic_dose") if e.get(k)
        )
        out.append(_row(
            "dose", e.get("slug", ""), name=e.get("name", ""),
            claim_text=claim, evidence=e.get("evidence", ""),
            source=e.get("reference", ""), pmids=e.get("pubmed_pmids"),
        ))

    inter = load("herb_drug_interactions.json")
    herbs = inter.get("interactions_by_herb", inter) if isinstance(inter, dict) else {}
    if isinstance(herbs, dict):
        for slug, items in herbs.items():
            for it in items if isinstance(items, list) else []:
                if not isinstance(it, dict):
                    continue
                out.append(_row(
                    "interaction", slug,
                    drug_or_class=it.get("drug_class", ""),
                    severity=it.get("severity", ""),
                    claim_text=it.get("effect", ""),
                    mechanism=it.get("mechanism", ""),
                    evidence=it.get("evidence", ""),
                    source=it.get("source", "") or "",
                ))

    ev = load("herbs_evidence.json")
    vals = ev.values() if isinstance(ev, dict) else ev
    for e in vals:
        if not isinstance(e, dict):
            continue
        out.append(_row(
            "herb_evidence", e.get("slug", ""), name=e.get("name", ""),
            claim_text=e.get("scientific_name", ""),
            source=e.get("reference", ""), pmids=e.get("pubmed_pmids"),
        ))

    return out


def counts(row_list):
    result = {}
    for r in row_list:
        result[r["kind"]] = result.get(r["kind"], 0) + 1
    return result


def check(row_list=None, baseline=None, csv_path=CSV_PATH):
    """Devuelve lista de errores (vacía = OK).

    Verifica de verdad: (1) conteos por kind contra el baseline,
    (2) que el CSV en disco sea exactamente el que generan los datos
    actuales (cabecera y filas), para detectar CSV obsoleto o editado.
    """
    errors = []
    if row_list is None:
        row_list = rows()
    if baseline is None:
        baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    base_counts = baseline.get("counts", {})

    actual = counts(row_list)
    for kind, key in BASELINE_KEYS.items():
        expected = base_counts.get(key)
        if expected is None:
            errors.append(f"baseline sin clave {key} para kind={kind}")
        elif actual.get(kind, 0) != expected:
            errors.append(
                f"kind={kind}: {actual.get(kind, 0)} filas != baseline {key}={expected}"
            )
    extra = set(actual) - set(BASELINE_KEYS)
    if extra:
        errors.append(f"kinds sin baseline: {sorted(extra)}")

    if not pathlib.Path(csv_path).exists():
        errors.append(f"no existe {csv_path}; regenerar sin --check")
        return errors
    with pathlib.Path(csv_path).open(newline="", encoding="utf-8") as f:
        disk = list(csv.reader(f))
    expected_rows = [COLUMNS] + [
        [str(r[c]) for c in COLUMNS] for r in row_list
    ]
    if disk != expected_rows:
        errors.append(
            f"{csv_path} difiere de los datos actuales "
            f"({len(disk) - 1} filas en disco vs {len(row_list)} generadas); "
            "regenerar con: python scripts/provenance_inventory.py"
        )
    return errors


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    row_list = rows()
    print(counts(row_list), "total", len(row_list))
    if "--check" in argv:
        errors = check(row_list)
        for e in errors:
            print("FALLO:", e)
        if errors:
            return 1
        print("OK: conteos = baseline y CSV en disco al día")
        return 0
    CSV_PATH.parent.mkdir(exist_ok=True)
    with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(row_list)
    print(CSV_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
