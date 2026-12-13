"""Build sky.html from src/sky.src.html by inlining the vendored libraries.

Run from the repository root:  python3 tools/build_sky.py
"""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = (root / "src" / "sky.src.html").read_text(encoding="utf-8")
vendor = root / "src" / "vendor"
parts = {
    "/*LEAFLET_CSS*/": "leaflet.css",
    "/*LEAFLET_JS*/": "leaflet.js",
    "/*ASTRO_JS*/": "astronomy.js",
    "/*SAT_JS*/": "satellite.js",
}
for marker, name in parts.items():
    assert src.count(marker) == 1, marker
    src = src.replace(marker, (vendor / name).read_text(encoding="utf-8"))
(root / "sky.html").write_text(src, encoding="utf-8")
print("wrote sky.html", len(src), "bytes")
