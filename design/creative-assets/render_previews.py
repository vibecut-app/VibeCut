"""Render one still per creative asset from the gallery, for the registry's
`preview` and for looking at them without a browser.

The gallery page draws each asset with the real draw function
(web/frontend/src/creative/assetDraw.ts) over a stand-in scene; this asks a
headless Chrome for a screenshot of `?still=<id>` at the moment the asset is
fully in. Needs the frontend dev server running and Google Chrome installed.

    npm --prefix web/frontend run dev -- --port 5191
    python design/creative-assets/render_previews.py [--url http://localhost:5191] [--frame tall|wide|square] [--only id ...]

Writes design/creative-assets/previews/<id>.jpg (tall) or <id>.<frame>.jpg.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SIZE = {"tall": (540, 960), "wide": (960, 540), "square": (540, 540)}


def shot(url: str, asset: dict, frame: str, out: Path) -> str:
    w, h = SIZE[frame]
    at = asset["preview"]["at_s"] if asset.get("preview") else round(asset["life_s"] * 0.7, 2)
    with tempfile.TemporaryDirectory(prefix="vc-preview-") as tmp:
        png = Path(tmp) / "a.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/profile",
                        f"--window-size={w},{h}", "--virtual-time-budget=5000", f"--screenshot={png}",
                        f"{url}/creative-gallery.html?still={asset['id']}&frame={frame}&t={at}"],
                       capture_output=True, timeout=180, check=False)
        if not png.exists():
            return f"{asset['id']}: no picture (is the dev server running at {url}?)"
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82", str(png), "--out", str(out)],
                       capture_output=True, check=True)
    return f"{asset['id']}: {out.relative_to(ROOT)}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:5191")
    ap.add_argument("--frame", default="tall", choices=list(SIZE))
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    reg = json.loads((ROOT / "web/frontend/src/creative/registry.json").read_text())
    todo = [x for x in reg["assets"] if not a.only or x["id"] in a.only]
    out = HERE / "previews"
    out.mkdir(exist_ok=True)
    name = (lambda i: f"{i}.jpg") if a.frame == "tall" else (lambda i: f"{i}.{a.frame}.jpg")
    with ThreadPoolExecutor(5) as pool:
        for line in pool.map(lambda x: shot(a.url, x, a.frame, out / name(x["id"])), todo):
            print(line)


if __name__ == "__main__":
    main()
