"""Script one-shot pour extraire MAPID_TO_POS."""
import re
import json
from pathlib import Path

src = Path(r"C:\Users\alexa\.cursor\projects\c-Users-alexa-OneDrive-Documents-dofus-manager\agent-tools\e217e8d0-59f2-4046-8883-77b74b831be5.txt")
dst = Path(__file__).parent.parent / "src" / "experimental" / "map_positions.json"

if src.exists():
    content = src.read_text(encoding="utf-8", errors="replace")
    pat = re.compile(r'"(\d+)":\s*\[(-?\d+),\s*(-?\d+)\]')
    d = {m.group(1): [int(m.group(2)), int(m.group(3))] for m in pat.finditer(content)}
else:
    # Minimal fallback
    d = {"534": [0, 0], "92": [1, -2], "692": [1, -1], "101": [1, -1], "465": [2, -1], "508": [2, 0]}

dst.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
print("Saved", len(d), "map positions to", dst)
