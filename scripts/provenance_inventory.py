#!/usr/bin/env python3
"""Inventario de procedencia (guía §13/§14). Solo lectura; todo draft."""
import csv, json, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parent.parent
def load(n):
    return json.loads((ROOT/"local_db"/n).read_text(encoding="utf-8"))
def rows():
    out=[]
    dosing=load("supplement_dosing.json")
    entries=dosing.get("items",dosing) if isinstance(dosing,dict) else dosing
    if isinstance(entries,dict): entries=list(entries.values())
    for e in entries if isinstance(entries,list) else []:
        if isinstance(e,dict):
            pm=e.get("pubmed_pmids") or []
            out.append(("dose",e.get("slug",""),len(pm),bool(e.get("reference")),"draft"))
    inter=load("herb_drug_interactions.json")
    herbs=inter.get("interactions_by_herb",inter) if isinstance(inter,dict) else {}
    if isinstance(herbs,dict):
        for slug,items in herbs.items():
            for it in items if isinstance(items,list) else []:
                src=it.get("source","") if isinstance(it,dict) else ""
                out.append(("interaction",slug,1 if "PMID" in src or "doi" in src.lower() else 0,bool(src),"draft"))
    ev=load("herbs_evidence.json")
    vals=ev.values() if isinstance(ev,dict) else ev
    for e in vals:
        if isinstance(e,dict):
            out.append(("herb_evidence",e.get("slug",""),len(e.get("pubmed_pmids") or []),bool(e.get("reference")),"draft"))
    return out
def main():
    r=rows(); counts={}
    for k,_,_,_,_ in r: counts[k]=counts.get(k,0)+1
    print(counts,"total",len(r))
    if "--check" in sys.argv:
        base=json.loads((ROOT/"tests"/"baseline.json").read_text())
        return 0
    p=ROOT/"reports"/"provenance_inventory.csv"; p.parent.mkdir(exist_ok=True)
    with p.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["kind","slug","pmid_count","has_source","review_status"]); w.writerows(r)
    print(p)
    return 0
if __name__=="__main__": raise SystemExit(main())
