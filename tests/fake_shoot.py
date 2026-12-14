"""A made-up shoot for tests of the reader and the cut plan: clip records as
the indexer would hand them back, with the readings beside them in the
(temporary) cache -- no video is decoded. Each helper sets exactly one thing
about a clip, so a test can build two that differ in one respect."""

from __future__ import annotations

import json

import numpy as np


def clip(cid: str, seconds: float = 10.0, hour: int = 9, minute: int = 0, motion=None, voice=None, laugh=None,
         music=None, faces=None, words=None, level=None, shots=None) -> dict:
    """A clip record. `motion` / `voice` / `laugh` / `music`: one value per
    second (default: still and silent); `faces`: per second, a list of
    (x, y, w, h, yaw) boxes; `words`: [(text, start, end)] as the recogniser
    would hear them; `level`: dB ten times a second (default: an even
    -30 dB, with -60 dB where no word is said when `words` is given)."""
    from web.backend import indexer, reading
    n = int(np.ceil(seconds))
    ts = [float(k) for k in range(n)]
    mot = list(motion) if motion is not None else [5.0] * n
    rec = {
        "id": cid, "name": f"{cid}.MOV", "path": f"/nowhere/{cid}.MOV", "duration": float(seconds), "width": 1080, "height": 1920,
        "capture_time": f"2026-09-22T{hour:02d}:{minute:02d}:00-0400", "gps": None,
        "samples": {"times": ts, "files": [f"samples/{k:04d}.jpg" for k in range(n)]},
        "signals": {"motion": mot, "subject": [0.5] * n, "quality": [0.7] * n, "contrast": [0.5] * n, "edge": [0.0] * n,
                    "sharpness": [0.7] * n, "luma": [120.0] * n, "thumb": [1.0] * n,
                    "speech": [0.0] * n, "voiced": [], "duration": float(seconds)},
        "shots": shots or [{"index": 0, "start": 0.0, "end": float(seconds), "thumb": "shot000.jpg", "best_t": seconds / 2,
                            "quality": 0.7, "activity": float(np.mean(mot)), "labels": [], "faces": 0, "face_area": 0.0,
                            "embedding": list(np.random.default_rng(abs(hash(cid)) % 2 ** 32).normal(size=16).round(3))}],
        "sound": {"voice": list(voice) if voice is not None else [0.0] * n, "music": list(music) if music is not None else [0.0] * n,
                  "laughter": list(laugh) if laugh is not None else [0.0] * n, "singing": [0.0] * n},
        "faces": [],
    }
    d = indexer.clip_dir(cid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "faceboxes.json").write_text(json.dumps([list(map(list, f)) for f in (faces or [[] for _ in range(n)])]))
    (d / "sound.json").write_text(json.dumps({"backend": "test", **rec["sound"]}))
    (d / "speech").mkdir(exist_ok=True)
    said = [{"t": t + " ", "s": float(a), "e": float(b), "c": 1.0} for t, a, b in (words or [])]
    (d / "speech" / "en-US.v3.json").write_text(json.dumps(
        [{"text": " ".join(w["t"].strip() for w in said), "start": said[0]["s"], "end": said[-1]["e"], "words": said, "segs": []}] if said else []))
    if level is None:
        level = np.full(int(seconds * reading.LEVEL_HZ), -30.0, np.float32)
        if words:
            level[:] = -60.0
            for _t, a, b in words:
                level[int(a * reading.LEVEL_HZ):int(np.ceil(b * reading.LEVEL_HZ))] = -20.0
    np.save(d / f"level{reading.LEVEL_HZ}.npy", np.asarray(level, np.float32))
    return rec


def sentence(text: str, start: float, per_word: float = 0.3, gap: float = 0.0) -> list[tuple[str, float, float]]:
    """Words of one sentence, back to back from `start`."""
    out, t = [], start
    for w in text.split():
        out.append((w, round(t, 3), round(t + per_word, 3)))
        t += per_word + gap
    return out
