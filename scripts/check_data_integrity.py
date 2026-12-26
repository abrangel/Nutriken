#!/usr/bin/env python3
"""Guard: fail if placeholder markers remain in local_db JSON files.

Fase 0: expected to FAIL today (103/110 dosing items carry the marker).
CI runs it with continue-on-error until Fase 2 closes; then remove that flag.
"""
import pathlib
import sys

BAD = ["DOSIS_CLINICA_REMOVIDA", "TODO_DOSE", "PLACEHOLDER_DOSE"]


def main(root: pathlib.Path) -> int:
    bad = []
    for p in sorted(root.glob("*.json")):
        text = p.read_text(encoding="utf-8", errors="replace")
        for marker in BAD:
            count = text.count(marker)
            if count:
                bad.append((p.name, marker, count))
    if bad:
        for name, marker, count in bad:
            print(f"FALLO: {name} contiene {marker} x{count}")
        return 1
    print("OK: sin marcadores en local_db")
    return 0


if __name__ == "__main__":
    target = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("local_db")
    sys.exit(main(target))
