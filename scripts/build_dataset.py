"""Rebuild data/comps_w6_w14.csv from the raw downloads in data/raw/.

data/raw/ is not published (see data/README.md for how to download the files).
Run from the repository root:  python scripts/build_dataset.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hedonic.matching import build  # noqa: E402

raw = ROOT / "data" / "raw"
lr_files = sorted(raw.glob("ppd_*.csv"))
epc_files = sorted(raw.glob("epc_*.csv"))
if not lr_files or not epc_files:
    sys.exit("Put ppd_W6.csv, ppd_W14.csv and an epc_*.csv download in data/raw/ first.")

df, funnel = build(lr_files, epc_files[0])
df.to_csv(ROOT / "data" / "comps_w6_w14.csv", index=False)
(ROOT / "data" / "build_funnel.json").write_text(json.dumps(funnel, indent=2))
print(json.dumps(funnel, indent=2))
