"""Sync only Paris cumulative counts after rights/image proof, not before."""
import json,re
from pathlib import Path
import artdrift_parismusees_verified_import as c
root=Path(".")
old=json.loads((root/c.PACK).read_text())
audit=json.loads((root/"docs/evidence/ARTDRIFT_FASTTRACK43_PARIS_MAM_20261202.json").read_text())
assert len(old)==audit["old_paris_rows"]+audit["new_paris_rows"]
assert 0<audit["new_paris_rows"]<=100
path=root/"test/support/fasttrack_counts.dart";text=path.read_text()
for name in ("fastTrackParisMuseesNetNewCount","fastTrackParisMuseesPinnedCount"):
    text,count=re.subn(r"const int "+name+r" = \d+;",
                  "const int "+name+" = "+str(len(old))+";",text)
    assert count==1,name
path.write_text(text)
print("PARIS_MAM_WIRED",len(old),audit["new_paris_rows"])
