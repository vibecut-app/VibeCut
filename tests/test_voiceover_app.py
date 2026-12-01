"""The voiceover, reachable and complete: a recording heard on this Mac sets
the time, lands as one undoable turn, plays on its own strip, and reaches
the export.

A four-line narration is spoken by macOS `say` (one line names the temple,
two name food, one is abstract) over six synthetic clips whose labels say
temple / food. Through the real API: the recording is uploaded and heard
(Apple's SpeechTranscriber, nothing leaves the Mac), the turn chooses the
voice proposal -- each part exactly as long as its line, the abstract line
an empty space, listed -- with the narration on a sound strip and its words
as heard captions; the empty space is filled from Media with a shot of the
gap's length; Undo takes the whole turn back; the export's sound is the
narration; music ducks under the strip in the mixer; without a recogniser
the entry says macOS and a subtitle file still works.

Needs macOS 26+ for the hearing part (skips it elsewhere). ~60 s.

    python tests/test_voiceover_app.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-vo-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

failures: list[str] = []
TMP = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
TMP.mkdir(parents=True, exist_ok=True)

LINES = ["We started the morning at the temple.",
         "Then the market, so much food everywhere.",
         "I finally felt like I could breathe.",
         "Dinner was the best food of the trip."]
SRT = """1
00:00:00,500 --> 00:00:03,000
We started the morning at the temple.

2
00:00:03,500 --> 00:00:06,500
Then the market, so much food everywhere.

3
00:00:07,000 --> 00:00:09,500
I finally felt like I could breathe.
"""


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def mono16k(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0


def best_match(a: np.ndarray, b: np.ndarray, max_lag: int) -> float:
    """Peak normalised cross-correlation of a in b over ±max_lag samples
    (an encoder's priming delay must not fail an honest mix)."""
    n = min(len(a), len(b))
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    best = 0.0
    for lag in range(-max_lag, max_lag + 1, 8):
        x = a[max(0, lag):n + min(0, lag)]
        y = b[max(0, -lag):n - max(0, lag)]
        d = float(np.sqrt((x * x).sum() * (y * y).sum()))
        if d > 0:
            best = max(best, float((x * y).sum()) / d)
    return best


def stereo_wav(path: Path, buf: np.ndarray) -> Path:
    pcm = (np.clip(buf, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())
    return path


def main() -> int:
    from fastapi.testclient import TestClient
    from tests.test_projects import clip, wait
    from web.backend import app as backend, audiomix, bed, board as bd, speech, timeline, voiceover

    print("the mixer: music ducks under the creator's voice")
    sr = 48000
    t = np.arange(8 * sr) / sr
    tone = stereo_wav(TMP / "tone.wav", np.stack([np.sin(2 * np.pi * 440 * t)] * 2, 1) * 0.5)
    quiet = stereo_wav(TMP / "quiet.wav", np.zeros((2 * sr, 2), np.float32))
    items = timeline.layout({"beats": [{"id": "g", "title": "", "shots": [bd._gap("g1", 6.0)]}]})
    strip = {"path": str(quiet), "clip_id": None, "src": [0.0, 2.0], "at": 2.0, "speed": 1.0, "gain": 1.0,
             "fades": (0.0, 0.0), "duck": bed.TALK_DUCK}
    mix, _ = audiomix.render(items, {}, music={"path": str(tone), "in": 0.0, "gain": 0.5, "fade_out": 0.0, "duck": []},
                             sound={"off": [], "strips": [strip]})
    rms = lambda a, b: float(np.sqrt((mix[int(a * sr):int(b * sr)] ** 2).mean()))  # noqa: E731
    check("music drops to TALK_DUCK while the voice strip plays, back after it",
          abs(rms(2.6, 3.4) / rms(0.6, 1.4) - bed.TALK_DUCK) < 0.05 and abs(rms(4.6, 5.4) / rms(0.6, 1.4) - 1) < 0.05,
          f"{rms(2.6, 3.4) / rms(0.6, 1.4):.2f} under, {rms(4.6, 5.4) / rms(0.6, 1.4):.2f} after")
    b = {"sound": {"off": [], "strips": [{"id": "v", "path": str(quiet), "name": "Your voiceover", "role": "voice",
                                           "start": 0.0, "end": 2.0, "at": 0.0, "gain": 1.0, "mute": False}]}}
    st = audiomix.strips_of(b)["strips"][0]
    check("strips_of carries a voice strip's file and its duck", st["path"] == str(quiet) and st["duck"] == bed.TALK_DUCK and st["clip_id"] is None)

    print("lines from a recording")
    rows = [{"text": "we went up and then down", "words": [
        {"t": "we", "s": 0.5, "e": 0.7, "c": 0.9}, {"t": "went", "s": 0.7, "e": 0.9, "c": 0.9}, {"t": "up", "s": 0.9, "e": 1.1, "c": 0.3},
        {"t": "and", "s": 2.4, "e": 2.5, "c": 0.9}, {"t": "then", "s": 2.5, "e": 2.7, "c": 0.9}, {"t": "down", "s": 2.7, "e": 3.0, "c": 0.9}]}]
    sc = voiceover.from_transcript(rows, 4.0, "/x/vo.m4a", "vo.m4a")
    check("a sentence splits where the speaker stops, timed from the words, measured",
          sc["timing"] == "measured" and [l["text"] for l in sc["lines"]] == ["we went up", "and then down"]
          and [(l["from"], l["to"]) for l in sc["lines"]] == [(0.0, 2.4), (2.4, 3.0)], json.dumps(sc["lines"])[:200])
    caps, doubted = voiceover.caption_ops(sc)
    check("its subtitles are heard, anchored to the edit at the voice's seconds, the doubted word marked",
          len(caps) == 2 and all(c["heard"] and c["anchor"] == {"to": "edit"} for c in caps) and caps[0]["at"] == 0.5
          and caps[0].get("unsure") == ["up"] and doubted == 1, json.dumps(caps))
    caps2, _ = voiceover.caption_ops(voiceover.parse(SRT))
    check("a subtitle file's lines are shown as written, not marked heard", len(caps2) == 3 and not any("heard" in c for c in caps2))

    print("fixtures")
    cols = ["0xff8a1e", "0x1ec8ff", "0x8aff1e", "0xff1e8a", "0xffd21e", "0x1effd2"]
    clips_ = [clip(TMP / f"vo-{i}.mp4", 7 + i % 2, cols[i], "0x202830", "'120+30*t'", f"2026-09-20T{8 + 2 * i:02d}:00:00")
              for i in range(6)]
    labels = {0: ["temple", "structure"], 1: ["temple", "pagoda"], 2: ["food", "market"], 3: ["food", "restaurant"],
              4: ["food", "dish"], 5: ["street", "crowd"]}
    aiff, m4a = TMP / "vo.aiff", TMP / "vo.m4a"
    subprocess.run(["say", "-o", str(aiff), " [[slnc 1500]] ".join(LINES)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), "-c:a", "aac", "-b:a", "96k", str(m4a)], check=True)
    vo_dur = voiceover.duration_of(str(m4a))
    check("the narration is a sound file of some seconds", 8 < vo_dur < 25, f"{vo_dur:.1f}s")
    try:
        speech.ensure_built()
        can_hear = True
    except speech.SpeechError as e:
        print(f"  SKIP  hearing the recording ({e})")
        can_hear = False

    real_bed = bed.candidates
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")
    try:
        with TestClient(backend.app) as c:
            c.post("/api/projects", json={"name": "Voiceover day"})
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
            before_turns = len(s["turns"])
            r = c.post("/api/voiceover", json={})
            check("nothing brought: it says what to bring", r.status_code == 400, str(r.json()))

            print("a recording, heard on this Mac")
            with open(m4a, "rb") as fh:
                r = c.post("/api/voiceover/upload", content=fh.read(), headers={"x-relpath": "vo.m4a"})
            check("the recording is kept on this Mac", r.status_code == 200 and os.path.isfile(r.json()["path"]), str(r.json())[:120])
            up = r.json()
            r = c.post("/api/voiceover/upload", content=b"x", headers={"x-relpath": "notes.pdf"})
            check("only a sound file is taken", r.status_code == 400)
            if can_hear:
                r = c.post("/api/voiceover", json={"path": up["path"], "locale": "en-US"})
                check("one turn lands", r.status_code == 200 and len(r.json()["turns"]) == before_turns + 1,
                      f"{r.status_code} {r.text[:160]}")
                s = r.json()
                vo, b = s["voiceover"], s["board"]
                lines = (backend._direction() or {}).get("voiceover", {}).get("lines", [])
                heard = " ".join(l["text"].lower() for l in lines)
                check("the words come from the voice itself, timing measured",
                      vo and vo["timing"] == "measured" and vo["following"] and "temple" in heard and "food" in heard, heard[:120])
                check("one part per line, as long as its line", len(b["beats"]) == len(lines) and all(
                    abs(sum(x["end"] - x["start"] for x in bt["shots"]) - (l["to"] - l["from"])) < 0.01
                    for bt, l in zip(b["beats"], lines)),
                    str([round(sum(x["end"] - x["start"] for x in bt["shots"]), 2) for bt in b["beats"]]) + " vs " + str([round(l["to"] - l["from"], 2) for l in lines]))
                check("the edit is exactly as long as the voice", abs(s["timeline"]["total"] - vo["total"]) < 0.02,
                      f"{s['timeline']['total']} vs {vo['total']}")
                by_id = {rec["id"]: rec for rec in backend.CLIPS.values()}
                lab = lambda sid: {l for l, _ in by_id[sid.split(":")[0]]["shots"][int(sid.split(":")[1])]["labels"]}  # noqa: E731
                tl_shots = [x for bt in b["beats"] if "temple" in bt["title"].lower() for x in bt["shots"] if not x.get("gap")]
                check("the temple line is shown with the temple", tl_shots and all("temple" in lab(x["id"]) for x in tl_shots),
                      str([x["id"][:8] for x in tl_shots]))
                abstract = [bt for bt in b["beats"] if "breathe" in bt["title"].lower()]
                check("the abstract line is an empty space of its length, listed as a gap",
                      abstract and all(x.get("gap") for x in abstract[0]["shots"]) and any("breathe" in g["text"].lower() for g in vo["gaps"])
                      and vo["empty_now"] >= 1, str(vo["gaps"]))
                gap_items = [it for it in s["timeline"]["items"] if it["kind"] == "gap"]
                check("the timeline shows it as an empty space carrying the line", gap_items and "breathe" in gap_items[0]["beat_title"].lower())
                strips = s["timeline"]["audio"]["strips"]
                check("the narration is on its own strip under the picture, from 0, as long as the recording",
                      len(strips) == 1 and strips[0]["role"] == "voice" and strips[0]["at"] == 0 and abs(strips[0]["dur"] - vo_dur) < 0.1
                      and strips[0]["clip_id"] is None and vo["strip"] == strips[0]["id"], json.dumps(strips)[:200])
                caps = [o for o in s["overlays"]["items"] if o["kind"] == "caption"]
                check("its words are on screen as heard subtitles, at the voice's seconds",
                      caps and all(o.get("heard") for o in caps) and "temple" in " ".join(o["text"].lower() for o in caps)
                      and caps[0]["start"] < 2.0, str([(o["text"], o["start"]) for o in caps])[:200])
                check("the music ducks under the strip in the mix the preview plays",
                      audiomix.strips_of(backend.SESSION.board)["strips"][0]["duck"] == bed.TALK_DUCK)
                check("the turn says what it did", "sets the time" in s["turns"][-1]["reply"] and "empty space" in s["turns"][-1]["reply"],
                      s["turns"][-1]["reply"])
                vo_turn = s["turns"][-1]["id"]

                print("filling the empty space from Media")
                gap_key = gap_items[0]["key"]
                used = {x["id"] for bt in b["beats"] for x in bt["shots"] if not x.get("gap")}
                spare = next(sid for sid in backend.CATALOG["cat"].shots if sid not in used)
                r = c.post("/api/ops", json={"ops": [{"op": "fill_gap", "gap": gap_key, "shot": spare}], "label": "fill"})
                s2 = r.json()
                part = next(bt for bt in s2["board"]["beats"] if "breathe" in bt["title"].lower())
                check("the shot takes the gap's seconds; the part is as long as its line still",
                      r.status_code == 200 and not any(x.get("gap") for x in part["shots"]) and part["shots"][0]["id"] == spare
                      and abs(s2["timeline"]["total"] - s["timeline"]["total"]) < 0.01 and s2["voiceover"]["empty_now"] == 0,
                      str(part["shots"]))
                r = c.post("/api/ops", json={"ops": [{"op": "fill_gap", "gap": part["shots"][0]["key"], "shot": spare}], "label": "fill"})
                check("only an empty space can be filled", r.json()["turns"][-1]["skipped"], str(r.json()["turns"][-1]["skipped"]))

                print("export")
                r = c.post("/api/export", json={"music": False})
                check("an export starts", r.status_code == 200, r.text[:120])
                jid = r.json()["id"]
                c.post(f"/api/export/{jid}/start", json={"schedule": []})
                for _ in range(600):
                    job = c.get(f"/api/export/{jid}").json()
                    if job["stage"] in ("done", "error", "cancelled"):
                        break
                    time.sleep(0.2)
                check("the export finishes", job["stage"] == "done", job.get("error") or job["stage"])
                if job["stage"] == "done":
                    got, want = mono16k(job["path"]), mono16k(str(m4a))
                    n = int(3.0 * 16000)
                    m = best_match(want[:n], got[:n], 16000 // 10)
                    check("the export's sound is the narration", m > 0.6, f"match {m:.2f} over the first 3 s")

                print("undo")
                s3 = c.post(f"/api/turns/{vo_turn}/toggle").json()
                check("Undo takes the whole turn back: the old story, no strip, no voiceover",
                      s3["board"]["option"] == "time" and not s3["timeline"]["audio"]["strips"] and not s3["voiceover"],
                      f"{s3['board']['option']} {len(s3['timeline']['audio']['strips'])} strips")
                c.post(f"/api/turns/{vo_turn}/toggle")

            print("without a recogniser")
            real_hear = speech.transcribe

            def no_mac(rec, loc):
                raise speech.SpeechError("Transcribing needs macOS 26 or later with the Xcode command-line tools.")
            speech.transcribe = no_mac
            try:
                turns = len(c.get("/api/session").json()["turns"])
                r = c.post("/api/voiceover", json={"path": up["path"], "locale": "en-US"})
                check("a recording: it says macOS where the action is, nothing changes",
                      r.status_code == 409 and "macOS" in r.json()["detail"] and len(c.get("/api/session").json()["turns"]) == turns, str(r.json()))
                r = c.post("/api/voiceover", json={"text": SRT})
                s4 = r.json()
                check("a subtitle file still works: one turn, timed from the file, no strip, lines on screen as written",
                      r.status_code == 200 and len(s4["turns"]) == turns + 1 and s4["voiceover"]["timing"] == "estimated"
                      and not s4["timeline"]["audio"]["strips"] and len(s4["board"]["beats"]) == 3
                      and [o for o in s4["overlays"]["items"] if o["kind"] == "caption"] and not any(o.get("heard") for o in s4["overlays"]["items"]),
                      f"{r.status_code} {r.text[:120]}")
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


def test_voiceover_app() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
