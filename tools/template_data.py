"""Optional input for the layout builder. Only synthetic demo data."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from catalogue import DEMO, PACK, read_catalog

data = read_catalog(DEMO)
data["pack"] = dict(parts={"DEMO-D": 1, "DEMO-C": 2}, dims=PACK)
with open(sys.argv[1], "x", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False)
