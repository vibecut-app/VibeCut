"""End-to-end beta checks, driven through the real UI in a fresh browser.

    python qa/fixtures.py                       # once
    python qa/e2e.py [--base http://127.0.0.1:8790] [--exports /tmp/vcqa/out]
                     [--fx /tmp/vcqa/fx] [--out /tmp/vcqa/e2e] [--only A,C] [--headed]

Each case starts from a brand-new browser context (no storage), makes a new
film from a set of fixture clips, and walks: pick clips -> Create film ->
clips read -> Continue to Story -> Create first cut -> Watch -> Export ->
validate the saved file with ffprobe / ffmpeg (qa/validate_export.py).

The server under test must already be running, ideally on a scratch cache:
    VIBECUT_CACHE=/tmp/vcqa/cache VIBECUT_EXPORTS=/tmp/vcqa/out VIBECUT_PORT=8790 \
    OPENAI_API_KEY= ANTHROPIC_API_KEY= python -m web.backend
No paid model is ever called: the suite refuses to run when the server
reports an AI provider (pass --allow-ai to override, at your own cost).

Writes <out>/results.json and screenshots; exits 1 if any case FAILs.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import traceback
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from validate_export import validate  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://127.0.0.1:8790")
ap.add_argument("--exports", default="/tmp/vcqa/out")
ap.add_argument("--fx", default="/tmp/vcqa/fx")
ap.add_argument("--out", default="/tmp/vcqa/e2e")
ap.add_argument("--only", default="")
ap.add_argument("--headed", action="store_true")
ap.add_argument("--allow-ai", action="store_true")
ap.add_argument("--keep", action="store_true", help="leave the projects the suite made")
A = ap.parse_args()
OUT = Path(A.out)
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((Path(A.fx) / "manifest.json").read_text())
E = M["edge"]


def api(path: str, method: str = "GET", body: dict | None = None) -> dict:
    req = urllib.request.Request(A.base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def session(page: Page) -> dict:
    return page.evaluate("fetch('/api/session').then(r => r.json())")


def body(page: Page) -> str:
    return page.inner_text("body")


class Case:
    def __init__(self, cid: str, name: str, files: list[str], expect: dict):
        self.id, self.name, self.files, self.expect = cid, name, files, expect
        self.steps: list[dict] = []
        self.timing: dict[str, float] = {}
        self.console: list[str] = []

    def step(self, name: str, ok: bool | None, detail: str = "") -> bool:
        self.steps.append({"step": name, "status": "INFO" if ok is None else "PASS" if ok else "FAIL", "detail": detail[:500]})
        print(f"  [{self.id}] {'INFO' if ok is None else 'PASS' if ok else 'FAIL'}  {name}  {detail[:160]}", flush=True)
        return bool(ok)

    @property
    def status(self) -> str:
        return "FAIL" if any(s["status"] == "FAIL" for s in self.steps) else "PASS"


def run(case: Case, pw) -> None:
    b = pw.chromium.launch(headless=not A.headed, executable_path=os.environ.get("VC_CHROME") or None, args=["--autoplay-policy=no-user-gesture-required"])
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)   # fresh: no storage, no cookies
    page = ctx.new_page()
    page.on("console", lambda m: case.console.append(f"[{m.type}] {m.text[:300]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: case.console.append(f"[pageerror] {str(e)[:300]}"))
    page.on("requestfailed", lambda r: case.console.append(f"[failed] {r.url[:120]} {r.failure}")
            if "ERR_ABORTED" not in str(r.failure) else None)
    page.on("response", lambda r: case.console.append(f"[http {r.status}] {r.request.method} {r.url[-80:]}")
            if r.status >= 500 else None)

    def shot(n: str) -> None:
        page.screenshot(path=str(OUT / f"{case.id}-{n}.png"))

    try:
        ex = case.expect
        t0 = time.time()
        page.goto(A.base + "/#/")
        page.wait_for_load_state("networkidle")
        page.set_input_files("input[type=file][accept]", case.files)
        page.wait_for_timeout(800)
        picked = re.search(r"(\d+) clips? · [\d.,]+ ?[KMGk]?B", body(page))
        want_pick = ex.get("picked", len(case.files))
        if want_pick == 0:
            case.step("nothing usable picked: no Create film offered", not page.get_by_role("button", name="Create film").count(), body(page)[-200:])
            shot("home")
            return
        if not case.step("picked clips are listed on Home", bool(picked) and int(picked.group(1)) == want_pick,
                         picked.group(0) if picked else "no 'N clips' row after picking"):
            shot("home")
            return
        page.get_by_role("button", name="Create film").click()
        page.wait_for_url(re.compile(r"#/p/"), timeout=30000)
        # reading
        deadline = time.time() + ex.get("read_s", 600)
        s = {}
        while time.time() < deadline:
            s = session(page)
            st = (s.get("workflow") or {}).get("state")
            if st not in (None, "intake", "indexing") or (s.get("import_errors") and "Reading" not in body(page)):
                break
            page.wait_for_timeout(1000)
        page.wait_for_timeout(1500)
        case.timing["upload_and_read_s"] = round(time.time() - t0, 1)
        txt = body(page)
        m = re.search(r"Clips\s*\n?\s*(\d+) · ([\d:]+)", txt)
        n_clips = int(m.group(1)) if m else 0
        errs = s.get("import_errors") or []
        shot("footage")
        case.step("clips read", n_clips == ex["clips"], f"{n_clips} clips on the Clips page (expected {ex['clips']}); "
                  f"{len(errs)} unreadable: {[Path(e.get('path', '?')).name + ': ' + str(e.get('error'))[:60] for e in errs]}")
        if "errors" in ex:
            case.step("unreadable files are named with a reason", len(errs) == ex["errors"] and
                      all(Path(e.get("path", "")).name in txt for e in errs), f"{len(errs)} listed (expected {ex['errors']})")
        if ex["clips"] == 0 or not ex.get("make", True):
            return
        footage_s = sum(c.get("duration", 0) for c in api("/api/project").get("clips", [])) if False else None
        # Two first runs exist: main's (Continue to Story -> Create first cut) and the
        # private beta's (Make my video -> "What are we making?" -> Skip, just make it).
        if page.get_by_role("button", name="Make my video").count():
            page.get_by_role("button", name="Make my video").click()
            page.get_by_role("button", name="Skip, just make it").wait_for(timeout=30000)
            shot("story")
            t1 = time.time()
            page.get_by_role("button", name="Skip, just make it").click()
        else:
            page.get_by_role("button", name="Continue to Story").click()
            page.get_by_role("button", name="Create first cut").wait_for(timeout=30000)
            shot("story")
            t1 = time.time()
            page.get_by_role("button", name="Create first cut").click()
        made = False
        deadline = time.time() + ex.get("make_s", 600)
        while time.time() < deadline:
            if page.get_by_role("button", name="Skip", exact=True).count() and "Edit video" not in body(page):
                try:
                    page.get_by_role("button", name="Skip", exact=True).first.click(timeout=1000)
                except Exception:  # noqa: BLE001 -- the Director's own Skip, or it just went
                    pass
            if page.get_by_role("button", name="Edit video").count():
                made = True
                break
            # the "3 couldn't be read" note about bad files is not a failed Make
            seen = re.sub(r"couldn.t be read", "", body(page))
            if re.search(r"couldn.t|went wrong|failed", seen, re.I) and not re.search(r"Choosing|Finding|Writing|Done \d", seen):
                break
            page.wait_for_timeout(1000)
        case.timing["first_cut_s"] = round(time.time() - t1, 1)
        s = session(page)
        tl = s["timeline"]
        shot("watch")
        if not case.step("first cut made and Watch opens", made and len(tl["items"]) > 0,
                         f"{len(tl['items'])} shots, {tl['total']:.1f}s, music: {(s.get('music') or {}).get('title')}; "
                         f"last turn: {(s['turns'][-1].get('reply') or s['turns'][-1].get('text') or '')[:160]}" if s.get("turns") else body(page)[-300:]):
            return
        if "frame" in ex:
            case.step("frame matches the footage", f"{tl['frame']['w']}x{tl['frame']['h']}" == ex["frame"],
                      f"{tl['frame']['w']}x{tl['frame']['h']} (expected {ex['frame']})")
        used = {i.get("clip_id") for i in tl["items"]}
        case.step("no clip plays the same seconds twice", len({(i.get("clip_id"), round(i.get("src_start", 0), 1)) for i in tl["items"]
                                                             if not i.get("teaser")}) == len([i for i in tl["items"] if not i.get("teaser")]),
                  f"{len(used)} clips in {len(tl['items'])} shots")
        # the preview plays
        for name in ("Not now", "Can't tell"):
            if page.get_by_role("button", name=name).count():
                try:
                    page.get_by_role("button", name=name).first.click(timeout=1500)
                except Exception:  # noqa: BLE001
                    pass
        vids = []
        for _ in range(20):   # a paused player loads lazily; give it a moment
            vids = page.evaluate("[...document.querySelectorAll('video')].map(v => ({rs: v.readyState, w: v.videoWidth, err: v.error && v.error.code}))")
            if any(v["rs"] >= 2 and v["w"] > 0 for v in vids):
                break
            page.wait_for_timeout(1000)
        case.step("the preview has a picture", any(v["rs"] >= 2 and v["w"] > 0 for v in vids) and not any(v["err"] for v in vids), json.dumps(vids))
        # export
        t2 = time.time()
        page.get_by_role("button", name="Export", exact=True).first.click()
        page.get_by_role("button", name="Export video").last.click()   # the dialog's own (the beta's Watch page has one too)
        ready = False
        deadline = time.time() + ex.get("export_s", 900)
        dtext = ""
        while time.time() < deadline:
            d = page.locator("[role=dialog]").first
            dtext = d.inner_text() if d.count() else ""
            if "Your video is ready" in dtext:
                ready = True
                break
            if re.search(r"couldn.t|went wrong|failed|error", dtext, re.I) and "Rendering" not in dtext and "Adding" not in dtext and "Cancel" not in dtext:
                break
            page.wait_for_timeout(1000)
        case.timing["export_s"] = round(time.time() - t2, 1)
        shot("export")
        m = re.search(r"Saved (.+?\.mp4) in", dtext)
        if not case.step("export finishes", ready and bool(m), dtext.replace("\n", " | ")[:300]):
            return
        f = Path(A.exports) / m.group(1)
        case.timing["video_s"] = round(tl["total"], 2)
        res = validate(str(f), expect_s=tl["total"], expect_size=f"{tl['frame']['w']}x{tl['frame']['h']}" if ex.get("check_size", True) else None,
                       expect_audio="yes", frames=str(OUT / f"{case.id}-frames"))
        for st, name, detail in res:
            case.step(f"file: {name}", None if st == "INFO" else st == "PASS", detail)
        # the ship check's own verdict, as the dialog shows it
        page.wait_for_timeout(4000)
        dtext = page.locator("[role=dialog]").first.inner_text()
        chk = re.search(r"(\d+ things? to look at[^\n]*|Nothing to fix[^\n]*|Looks right[^\n]*|Checking the file[^\n]*)", dtext)
        case.step("the app's own check of the file", None, chk.group(0) if chk else dtext.replace("\n", " | ")[:200])
        # download hands back the same bytes
        with page.expect_download(timeout=120000) as dl:
            page.locator("a:has-text('Download')").first.click()
        got = Path(dl.value.path()).stat().st_size
        case.step("Download gives the saved file", got == f.stat().st_size, f"{got} bytes vs {f.stat().st_size} on disk")
    except Exception as e:  # noqa: BLE001
        case.step("no crash in the walk-through", False, f"{type(e).__name__}: {str(e)[:300]}")
        traceback.print_exc()
        try:
            shot("crash")
        except Exception:  # noqa: BLE001
            pass
    finally:
        seen = [c for c in case.console if "favicon" not in c and "Failed to load resource" not in c]
        # a blob: URL the page itself let go of (a picked file's own preview) is not a fault of the app
        gone = [c for c in seen if "blob:" in c]
        bad = [c for c in seen if "blob:" not in c]
        if gone:
            case.step("picked-file previews let go while loading", None, f"{len(gone)} blob: requests")
        case.step("no page errors or 5xx", not bad, "; ".join(bad[:6]))
        if not A.keep:
            try:
                pid = (api("/api/projects").get("open"))
                if pid:
                    api(f"/api/projects/{pid}?family=true", "DELETE")
            except Exception:  # noqa: BLE001
                pass
        b.close()


def cases() -> list[Case]:
    base = M["base"]
    c = [
        Case("A", "one short clip", [E["one_short"]], {"clips": 1}),
        Case("B", "eight horizontal clips", base, {"clips": 8, "frame": "1920x1080"}),
        Case("C", "six vertical clips", M["vertical"], {"clips": 6, "frame": "1080x1920"}),
        Case("D", "mixed shapes and codecs (vertical, wide, square, rotated, iPhone HEVC .MOV, HEVC .mp4, variable frame rate, silent, talking, music)",
             [E[k] for k in ("vertical", "horizontal", "square", "rotated", "iphone_mov", "hevc_mp4", "vfr", "silent", "dialogue", "music")],
             {"clips": 10}),
        Case("E", "awkward names and duplicates (unicode, spaces, same bytes twice, same name twice)",
             [E[k] for k in ("unicode", "spaces", "dup_a", "dup_b", "samename_1", "samename_2")], {"clips": 6, "check_dupes": True}),
        Case("F", "only broken files (empty, cut short, random bytes, very short)",
             [E[k] for k in ("empty", "truncated", "garbage")], {"clips": 0, "errors": 3, "make": False}),
        Case("G", "broken files among good ones", [E["empty"], E["garbage"], E["truncated"], *base[:4]], {"clips": 4, "errors": 3}),
        Case("H", "photos with videos (jpg, png, heic)", [E[k] for k in ("photo_jpg", "photo_png", "photo_heic") if k in E] + base[:3],
             {"clips": 3 + sum(k in E for k in ("photo_jpg", "photo_png", "photo_heic"))}),
        Case("I", "a file that is not a video (.txt)", [E["text"]], {"picked": 0, "clips": 0}),
        Case("J", "a 0.4 s clip on its own", [E["tiny"]], {"clips": 1, "make": False}),
    ]
    if "long" in E and Path(E["long"]).exists():
        c.append(Case("K", "a 5-minute clip with short ones", [E["long"], *base[:3]], {"clips": 4}))
    return c


if __name__ == "__main__":
    caps = api("/api/projects").get("capabilities", {})
    if (caps.get("llm") or caps.get("chat")) and not A.allow_ai:
        sys.exit("The server reports an AI provider. This suite must not spend credit: start it with the keys blank, or pass --allow-ai.")
    only = {x for x in A.only.split(",") if x}
    done = []
    with sync_playwright() as pw:
        for case in cases():
            if only and case.id not in only:
                continue
            print(f"== {case.id}: {case.name}", flush=True)
            run(case, pw)
            done.append(case)
            (OUT / "results.json").write_text(json.dumps([{"id": c.id, "name": c.name, "status": c.status, "timing": c.timing, "steps": c.steps,
                                                           "files": [Path(f).name for f in c.files]} for c in done], indent=1, ensure_ascii=False))
    print()
    for c in done:
        print(f"{c.status}  {c.id}  {c.name}  {c.timing}")
    sys.exit(1 if any(c.status == "FAIL" for c in done) else 0)
