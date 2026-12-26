import importlib.util, pathlib
spec=importlib.util.spec_from_file_location("prov",pathlib.Path(__file__).parent.parent/"scripts"/"provenance_inventory.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def test_counts_and_draft():
    r=mod.rows(); assert len(r)==1009
    assert all(x[4]=="draft" for x in r)
