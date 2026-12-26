#!/usr/bin/env python3
"""Fase 2 (guia Claude): inventario de solo lectura de marcadores de dosis.

Genera reports/dosing_inventory.csv con una fila por campo afectado.
No restaura ni inventa ninguna dosis: clasifica cada entrada como
B (hay referencia/PMIDs que un humano debe verificar contra la cita
textual) o C (sin fuente localizable). Nunca clasifica A automaticamente,
porque los PMIDs actuales provienen de busqueda automatica y no prueban
que respalden la dosis mostrada (guia seccion 13).
"""
import csv
import json
import pathlib
import sys

MARKER = "DOSIS_CLINICA_REMOVIDA"
ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = [
    "local_db/supplement_dosing.json",
    "local_db/plan_overlays.json",
    "local_db/drug_timing.json",
    "local_db/herb_drug_interactions.json",
]


def walk(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(node, str) and MARKER in node:
        yield path, node


def inventory(root=ROOT):
    rows = []
    dosing = json.loads((root / FILES[0]).read_text(encoding="utf-8"))
    by_slug = {it.get("slug"): it for it in dosing.get("items", [])}
    for rel in FILES:
        data = json.loads((root / rel).read_text(encoding="utf-8"))
        for path, text in walk(data):
            slug = ""
            has_pmids = has_ref = ""
            if rel == FILES[0] and path.startswith("items["):
                idx = int(path.split("[", 1)[1].split("]", 1)[0])
                item = dosing["items"][idx]
                slug = item.get("slug", "")
                has_pmids = str(bool(item.get("pubmed_pmids"))).lower()
                has_ref = str(bool(item.get("reference"))).lower()
            group = "B" if (has_pmids == "true" or has_ref == "true") else "C"
            rows.append({
                "file": rel,
                "slug": slug,
                "field_path": path,
                "occurrences": text.count(MARKER),
                "has_pubmed_pmids": has_pmids,
                "has_reference": has_ref,
                "group": group,
                "review_status": "draft_pending_human_review",
            })
    return rows


def main():
    rows = inventory()
    out = ROOT / "reports" / "dosing_inventory.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else
                                ["file", "slug", "field_path", "occurrences",
                                 "has_pubmed_pmids", "has_reference", "group",
                                 "review_status"])
        writer.writeheader()
        writer.writerows(rows)
    total = sum(r["occurrences"] for r in rows)
    print(f"filas={len(rows)} marcadores={total} -> {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
