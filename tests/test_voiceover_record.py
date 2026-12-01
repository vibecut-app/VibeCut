"""Hold to record: a take spoken over the picture lands where it was recorded.

A take (made by macOS `say`) is posted to /api/voiceover/record as if the
button had been held from 3.0 s. What must come out: the original kept in
the project's folder, the take on a sound strip at 3.0 s, its lines heard
on this Mac and the picture cut to them (the first part holds from 0 until
the first line), subtitles as heard captions, the export's sound carrying
the voice from 3.0 s. A second take over the first replaces that stretch:
the first's strip is trimmed to what's left after it and its line under the
new take is gone; Undo brings the first state back. Where nothing can be
heard the take still goes under the picture and the reply says macOS; a
take too short to use is refused.

Needs macOS 26+ for the hearing part (skips it elsewhere). ~60 s.

    python tests/test_voiceover_record.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-vorec-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []
TMP = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
TMP.mkdir(parents=True, exist_ok=True)


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def spoken(path: Path, text: str, codec: list[str]) -> Path:
    aiff = path.with_suffix(".aiff")
    subprocess.run(["say", "-o", str(aiff), text], check=True)
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), *codec, str(path)], capture_output=True, text=True)
    if p.returncode != 0:   # no libopus here: the m4a does the same job
        path = path.with_suffix(".m4a")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), "-c:a", "aac", "-b:a", "96k", str(path)], check=True)
    return path


def main() -> int:
    from fastapi.testclient import TestClient
    from tests.test_projects import clip, wait
    from tests.test_voiceover_app import best_match, mono16k
    from web.backend import app as backend, bed, projects as pj, speech, voiceover

    print("takes that replace each other")
    rows = lambda ws, t0: [{"text": " ".join(ws), "words": [  # noqa: E731
        {"t": w, "s": round(t0 + 0.5 * k, 2), "e": round(t0 + 0.5 * k + 0.4, 2), "c": 0.9} for k, w in enumerate(ws)]}]
    t1 = voiceover.take(1, rows(["we", "went", "up"], 0.2) + rows(["and", "down"], 3.0), 3.0, 5.0, "/x/t1.wav")
    check("a take's lines sit in edit time, from where it was recorded",
          [(l["text"], l["start"]) for l in t1["lines"]] == [("we went up", 3.2), ("and down", 6.0)], str([(l["text"], l["start"]) for l in t1["lines"]]))
    t2 = voiceover.take(2, rows(["hello"], 0.1), 2.0, 2.0, "/x/t2.wav")
    merged = voiceover.merge_takes([t1], t2)
    check("a take over an earlier one trims it to what's after and drops the line under it",
          [(t["id"], t["at"], t["src"]) for t in merged] == [("t2", 2.0, [0.0, 2.0]), ("t1b", 4.0, [1.0, 5.0])]
          and [l["text"] for l in merged[1]["lines"]] == ["and down"], json.dumps([(t["id"], t["at"], t["src"], [l["text"] for l in t["lines"]]) for t in merged]))
    t3 = voiceover.take(3, [], 6.5, 1.0, "/x/t3.wav")
    merged = voiceover.merge_takes(merged, t3)
    check("a take inside an earlier one leaves a piece either side",
          [(t["id"], t["at"], t["src"]) for t in merged] == [("t2", 2.0, [0.0, 2.0]), ("t1ba", 4.0, [1.0, 3.5]), ("t3", 6.5, [0.0, 1.0]), ("t1bb", 7.5, [4.5, 5.0])],
          str([(t["id"], t["at"], t["src"]) for t in merged]))
    sc = voiceover.script_of_takes(merged)
    check("the takes together are the script, recorded and measured; the line under the third take gone; not every take was heard",
          sc["recorded"] and sc["timing"] == "measured" and [l["text"] for l in sc["lines"]] == ["hello"] and not sc["heard"],
          str([l["text"] for l in sc["lines"]]))
    check("one strip per take piece, each its window of its file at its place",
          [(o["at"], o["start"], o["end"]) for o in voiceover.strip_ops(sc)] == [(2.0, 0.0, 2.0), (4.0, 1.0, 3.5), (6.5, 0.0, 1.0), (7.5, 4.5, 5.0)])

    print("fixtures")
    cols = ["0xff8a1e", "0x1ec8ff", "0x8aff1e", "0xff1e8a", "0xffd21e", "0x1effd2"]
    clips_ = [clip(TMP / f"rec-{i}.mp4", 7 + i % 2, cols[i], "0x202830", "'120+30*t'", f"2026-09-20T{8 + 2 * i:02d}:00:00")
              for i in range(6)]
    labels = {0: ["temple", "structure"], 1: ["temple", "pagoda"], 2: ["food", "market"], 3: ["food", "restaurant"],
              4: ["food", "dish"], 5: ["street", "crowd"]}
    take1 = spoken(TMP / "take1.webm", "We started the morning at the temple. [[slnc 1200]] Then the market, so much food everywhere.",
                   ["-c:a", "libopus", "-b:a", "48k"])
    take2 = spoken(TMP / "take2.webm", "Dinner was the best food of the trip.", ["-c:a", "libopus", "-b:a", "48k"])
    d1, d2 = voiceover.duration_of(str(take1)), voiceover.duration_of(str(take2))
    check("two takes of some seconds", 4 < d1 < 12 and 1 < d2 < 6, f"{d1:.1f}s / {d2:.1f}s")
    mime = {".webm": "audio/webm", ".m4a": "audio/mp4"}
    try:
        speech.ensure_built()
        can_hear = True
    except speech.SpeechError as e:
        print(f"  SKIP  hearing the takes ({e})")
        can_hear = False

    real_bed = bed.candidates
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")
    try:
        with TestClient(backend.app) as c:
            r = c.post("/api/projects", json={"name": "Recorded day"}).json()
            pid = r["project"]["id"]
            wait(c, c.post("/api/import", json={"paths": clips_}).json())
            by_path = {rec["path"]: rec for rec in backend.CLIPS.values()}
            for i, p in enumerate(clips_):
                for sh in by_path[p]["shots"]:
                    sh["labels"] = [[l, 0.9] for l in labels[i]]
            backend._refresh_catalog()
            c.post("/api/project/brief", json={"message": "a day in the city", "style": {"length": "short"}, "said": "short"})
            c.post("/api/cut/approve", json={})
            c.post("/api/chat", json={"message": "a day in the city", "style": {"length": "short", "pace": "quick", "opening": "hook"}})
            s = c.post("/api/ops", json={"ops": [{"op": "choose_option", "option": "time"}], "label": "pick"}).json()
            check("a story is on the board to begin with", s["board"] and s["board"]["option"] == "time")
            turns0 = len(s["turns"])

            r = c.post("/api/voiceover/record", content=b"\x00" * 10, headers={"x-at": "1.0", "x-type": "audio/webm"})
            check("a take with nothing in it is refused", r.status_code == 400 and "too short" in r.json()["detail"], str(r.json()))

            if can_hear:
                print("the first take, held from 3.0 s")
                r = c.post("/api/voiceover/record", content=take1.read_bytes(), headers={"x-at": "3.0", "x-type": mime[take1.suffix], "x-locale": "en-US"})
                check("one turn lands", r.status_code == 200 and len(r.json()["turns"]) == turns0 + 1, f"{r.status_code} {r.text[:160]}")
                s = r.json()
                vo, b, tl = s["voiceover"], s["board"], s["timeline"]
                kept = sorted(p.name for p in (pj.folder(pid) / "voiceover").iterdir())
                check("the original and its 16 kHz wav are kept in the project's folder",
                      any(n.endswith(take1.suffix) for n in kept) and any(n.endswith(".wav") for n in kept), str(kept))
                strips = tl["audio"]["strips"]
                check("the take is on a sound strip at 3.0 s, as long as the take",
                      len(strips) == 1 and strips[0]["at"] == 3.0 and abs(strips[0]["dur"] - d1) < 0.15 and strips[0]["role"] == "voice",
                      json.dumps(strips)[:160])
                lines = (backend._direction() or {}).get("voiceover", {}).get("lines", [])
                heard = " | ".join(l["text"].lower() for l in lines)
                check("its lines came through the recogniser, placed from 3.0 s, timing measured and recorded",
                      vo["recorded"] and vo["timing"] == "measured" and vo["takes"] == 1 and "temple" in heard and lines and lines[0]["start"] >= 3.0, heard)
                check("the picture follows them: the first part holds from 0 until the next line starts",
                      b["option"] == "voice" and len(b["beats"]) == len(lines) and abs(sum(x["end"] - x["start"] for x in b["beats"][0]["shots"]) - lines[1]["start"]) < 0.01 if len(lines) > 1 else False,
                      f"part 1 {sum(x['end'] - x['start'] for x in b['beats'][0]['shots']):.2f}s, line 2 at {lines[1]['start'] if len(lines) > 1 else '?'}")
                caps = [o for o in s["overlays"]["items"] if o["kind"] == "caption"]
                check("subtitles of the take are heard captions from 3.0 s on", caps and all(o.get("heard") for o in caps) and caps[0]["start"] >= 3.0,
                      str([(o["text"], o["start"]) for o in caps])[:160])
                check("the proposal says the picture is locked to the voice this once",
                      any("locked to your voice" in n for o in s["proposals"]["options"] if o["key"] == "voice" for n in o["notes"]))
                ev = [e for e in backend.PROJECT["p"].events if e.get("kind") == "voiceover"]
                check("the take is an event on the project", ev and ev[-1]["how"] == "recorded" and ev[-1]["at_s"] == 3.0 and ev[-1]["heard"], json.dumps(ev[-1])[:200])
                first_turn = s["turns"][-1]["id"]

                print("export")
                r = c.post("/api/export", json={"music": False})
                jid = r.json()["id"]
                c.post(f"/api/export/{jid}/start", json={"schedule": []})
                for _ in range(600):
                    job = c.get(f"/api/export/{jid}").json()
                    if job["stage"] in ("done", "error", "cancelled"):
                        break
                    time.sleep(0.2)
                check("the export finishes", job["stage"] == "done", job.get("error") or job["stage"])
                if job["stage"] == "done":
                    got, want = mono16k(job["path"]), mono16k(str(take1))
                    n = int(2.5 * 16000)
                    at3 = int(3.0 * 16000)
                    m_at, m_0 = best_match(want[:n], got[at3:at3 + n], 1600), best_match(want[:n], got[:n], 1600)
                    check("the export's sound carries the voice from 3.0 s, not from 0", m_at > 0.6 and m_0 < 0.3, f"match {m_at:.2f} at 3.0 s, {m_0:.2f} at 0")

                print("a second take over the first")
                r = c.post("/api/voiceover/record", content=take2.read_bytes(), headers={"x-at": "2.0", "x-type": mime[take2.suffix], "x-locale": "en-US"})
                s2 = r.json()
                strips = sorted(s2["timeline"]["audio"]["strips"], key=lambda x: x["at"])
                lines2 = (backend._direction() or {}).get("voiceover", {}).get("lines", [])
                texts = [l["text"].lower() for l in lines2]
                check("two takes: the new one at 2.0 s, the first trimmed to what's after it",
                      r.status_code == 200 and s2["voiceover"]["takes"] == 2 and len(strips) == 2 and strips[0]["at"] == 2.0
                      and abs(strips[1]["at"] - (2.0 + d2)) < 0.05 and abs(strips[1]["src_start"] - (2.0 + d2 - 3.0)) < 0.05,
                      json.dumps([(x["at"], x["src_start"], round(x["dur"], 2)) for x in strips]))
                check("the first take's line under the new one is gone, the one after it stays",
                      any("dinner" in t for t in texts) and any("market" in t for t in texts) and not any("temple" in t for t in texts), " | ".join(texts))
                check("the turn says which take landed where", s2["turns"][-1]["reply"].startswith("Take 2 recorded at 0:02"), s2["turns"][-1]["reply"][:80])
                s3 = c.post(f"/api/turns/{s2['turns'][-1]['id']}/toggle").json()
                check("Undo takes the second take back: one strip at 3.0 s again",
                      len(s3["timeline"]["audio"]["strips"]) == 1 and s3["timeline"]["audio"]["strips"][0]["at"] == 3.0 and s3["voiceover"]["takes"] == 1)
                c.post(f"/api/turns/{s2['turns'][-1]['id']}/toggle")
                check("the first take's turn is still there to undo on its own", any(t["id"] == first_turn and not t["undone"] for t in s3["turns"]))

            print("without a recogniser")
            real_hear = speech.transcribe

            def no_mac(rec, loc):
                raise speech.SpeechError("Transcribing needs macOS 26 or later with the Xcode command-line tools.")
            speech.transcribe = no_mac
            try:
                before = c.get("/api/session").json()
                r = c.post("/api/voiceover/record", content=take2.read_bytes(), headers={"x-at": "9.0", "x-type": mime[take2.suffix], "x-locale": "en-US"})
                s4 = r.json()
                strips = s4["timeline"]["audio"]["strips"]
                check("the take still goes under the picture at 9.0 s, the reply says macOS and offers typing the lines",
                      r.status_code == 200 and any(x["at"] == 9.0 for x in strips) and len(strips) == len(before["timeline"]["audio"]["strips"]) + 1
                      and "macOS" in s4["turns"][-1]["reply"] and "Type its lines" in s4["turns"][-1]["reply"], f"{r.status_code} {s4['turns'][-1]['reply'][:140]}")
                check("the picture is as it was", s4["board"]["option"] == before["board"]["option"] and len(s4["board"]["beats"]) == len(before["board"]["beats"]))
                check("the take counts as not heard", s4["voiceover"]["unheard"] == 1 and s4["voiceover"]["takes"] == len(before["timeline"]["audio"]["strips"]) + 1,
                      json.dumps({k: s4["voiceover"][k] for k in ("takes", "unheard", "lines")}))
            finally:
                speech.transcribe = real_hear
            backend._close_project()
    finally:
        bed.candidates = real_bed

    print()
    if failures:
        print(f"{len(failures)} failed: {failures}")
        return 1
    print("all passed")
    return 0


def test_voiceover_record() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
