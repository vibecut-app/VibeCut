"""One shot as an editor would describe it before deciding what it can cut to.

Two depths, because looking closely is the expensive part:

- **From the index** (`describe`): what the clip's index already knows, plus
  the shapes in its once-a-second sample frames. Cheap, done for every shot
  of the shoot, and enough to say which pairs deserve a closer look.
- **From a reel** (`Rep.look`): the shot at film rate (frames.py), with the
  direction of its movement at every frame and its shapes at four frames a
  second. Only for shots that made the shortlist.

What a `Rep` holds, in the brief's words: objects, subjects, actions, poses,
scene geometry, dominant shapes, depth, camera motion, the movement between
frames, entry and exit motion, colours, location, visual anchors, emotional
meaning and narrative role.

Three of those are **not really read here**, and say so in the description
itself rather than carry a made-up value:

- *depth*: there is no depth reading on this machine. `depth` is a cue only:
  whether the frame's lines run to a point, and where.
- *poses*: Vision gives a face box and a body box, not joints. `poses` says
  how much of the frame the person takes and whether they face the lens,
  never what their limbs do.
- *emotional meaning*: nothing understands the footage. `emotion` is what the
  measurements lean towards (laughter heard, how much it moves, how bright
  and warm it is, how close the face), named in plain words.

Every threshold is a prior.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np

from . import VERSION, flow, frames, shape

STEP_S = 0.25            # how often a reel is looked at for a place to cut [prior]
MIN_KEEP = 1.0           # a shot is on screen at least this long, seconds [prior]
HOLD = 5.0               # ...and with no connection asking otherwise, about this long [prior]
GENERIC = {"structure", "people", "adult", "material", "outdoor", "indoor", "interior_room", "wood_processed", "textile",
           "clothing", "liquid", "land", "machine", "consumer_electronics", "electronics", "document", "housewares"}
TRANSIT = {"path", "road", "street", "crosswalk", "stairs", "sidewalk", "conveyance", "vehicle", "train", "subway", "bridge",
           "tunnel", "corridor", "escalator", "bicycle", "car", "bus", "airplane", "aircraft", "railroad", "portal", "door"}
PLACE = {"building", "sky", "skyline", "cityscape", "architecture", "tree", "park", "campus", "house", "skyscraper",
         "landscape", "mountain", "ocean", "beach", "water", "lake", "river", "field", "garden", "plaza", "tower"}
SMALL = {"food", "drink", "cup", "coffee", "plate", "book", "notebook", "paper", "flower", "hand", "tableware", "dessert",
         "fruit", "bread", "screen", "computer", "laptop", "phone", "pen", "sign", "poster", "bottle", "utensil"}


@dataclass
class Reel:
    """A shot at film rate, in the view the video will show it in."""
    t: np.ndarray                      # seconds in the clip's own file, one per frame
    rgb: np.ndarray                    # (n, h, w, 3) uint8
    fps: float
    gray: np.ndarray                   # (n, h, w) 0..1
    track: dict                        # the movement between each frame and the next (flow.track)
    cand: np.ndarray                   # frames looked at as places to cut
    hog: np.ndarray                    # per candidate
    layout: np.ndarray
    feats: list[dict]                  # shape.read(full=False) per candidate
    _full: dict = field(default_factory=dict)

    def full(self, i: int) -> dict:
        """Every reading of reel frame `i` (the slower ones too), once."""
        if i not in self._full:
            self._full[i] = shape.read(self.rgb[i], full=True)
        return self._full[i]

    def frame_at(self, t: float) -> int:
        return int(np.argmin(np.abs(self.t - t)))


@dataclass
class Rep:
    id: str                            # "clip:index", as the board names a shot
    clip_id: str
    name: str
    start: float                       # the shot as filmed, seconds in its file
    end: float
    when: datetime | None = None
    gps: tuple | None = None
    place: str | None = None
    stop: int = 0                      # which stop of the shoot (brief.spots)
    order: int = 0                     # filming order
    photo: bool = False                # a photograph standing in as a still clip
    worth: float = 0.5
    vec: np.ndarray = field(default_factory=lambda: np.zeros(0, np.float32))
    labels: dict = field(default_factory=dict)
    # the description
    objects: list = field(default_factory=list)
    subjects: dict = field(default_factory=dict)
    actions: list = field(default_factory=list)
    poses: dict = field(default_factory=dict)
    geometry: dict = field(default_factory=dict)
    shapes: list = field(default_factory=list)
    depth: dict = field(default_factory=dict)
    camera: dict = field(default_factory=dict)
    entry: dict | None = None
    exit: dict | None = None
    colours: dict = field(default_factory=dict)
    anchors: list = field(default_factory=list)
    emotion: dict = field(default_factory=dict)
    role: str = "moment"
    # once a second, from the index's samples
    st: np.ndarray = field(default_factory=lambda: np.zeros(0, np.float32))
    hog: np.ndarray = field(default_factory=lambda: np.zeros((0, 96), np.float32))
    layout: np.ndarray = field(default_factory=lambda: np.zeros((0, 96), np.float32))
    feats: list = field(default_factory=list)
    people: list = field(default_factory=list)       # per sample: {"faces": [[x, y, w, h]...], "bodies": [...]} top-left, in the view
    # at film rate, once looked at closely
    reel: Reel | None = None
    rec: dict | None = None            # the clip's index record
    aspect: float = 9 / 16

    @property
    def dur(self) -> float:
        return self.end - self.start

    def look(self, cache: Path | None = None) -> Reel:
        """The shot at film rate (decoded once, kept beside the clip's index)."""
        if self.reel is None:
            got = frames.reel(self.rec, self.start, self.end, cache)
            self.reel = reel_of(got["t"], got["rgb"], got["fps"], self.aspect)
            _moves(self)
        return self.reel

    def people_at(self, t: float) -> dict:
        """The face and body boxes of the index sample nearest to `t` (within a second)."""
        if not len(self.st) or not self.people:
            return {"faces": [], "bodies": [], "known": False}
        k = int(np.argmin(np.abs(self.st - t)))
        if abs(float(self.st[k]) - t) > 1.0:
            return {"faces": [], "bodies": [], "known": False}
        return {**self.people[k], "known": True}

    def public(self) -> dict:
        """The description as plain data (no arrays, nothing of the picture)."""
        return {
            "id": self.id, "clip": self.name, "seconds": [round(self.start, 2), round(self.end, 2)],
            "filmed": self.when.isoformat() if self.when else None, "place": self.place, "stop": self.stop,
            "photo": self.photo, "objects": self.objects, "subjects": self.subjects, "actions": self.actions,
            "poses": self.poses, "geometry": self.geometry, "shapes": self.shapes, "depth": self.depth,
            "camera": self.camera, "entry": self.entry, "exit": self.exit, "colours": self.colours,
            "anchors": self.anchors, "emotion": self.emotion, "role": self.role, "worth": round(self.worth, 3),
        }


def reel_of(t: np.ndarray, rgb: np.ndarray, fps: float, aspect: float) -> Reel:
    if len(rgb):
        rgb = np.stack([frames.view(f, aspect) for f in rgb])
    gray = np.stack([shape.gray(f) for f in rgb]) if len(rgb) else np.zeros((0, 2, 2), np.float32)
    tr = flow.track(gray, fps) if len(gray) > 1 else {k: np.zeros(0, np.float32) for k in ("vx", "vy", "zoom", "turn", "resid", "sure", "change")}
    step = max(1, int(round(STEP_S * fps)))
    cand = np.arange(0, len(rgb), step)
    if len(rgb) and cand[-1] != len(rgb) - 1:
        cand = np.append(cand, len(rgb) - 1)
    feats = [shape.read(rgb[i], full=False) for i in cand]
    return Reel(t=np.asarray(t, np.float32), rgb=rgb, fps=float(fps), gray=gray, track=tr, cand=cand,
                hog=np.stack([f["hog"] for f in feats]) if feats else np.zeros((0, 96), np.float32),
                layout=np.stack([f["layout"] for f in feats]) if feats else np.zeros((0, 96), np.float32), feats=feats)


def _moves(r: Rep) -> None:
    """Camera movement, and the movement the shot opens and closes on, from its reel."""
    reel = r.reel
    n = len(reel.track["vx"])
    if n < 2:
        return
    r.entry = _round(flow.around(reel.track, 0, reel.fps, "in", 0.6))
    r.exit = _round(flow.around(reel.track, n, reel.fps, "out", 0.6))
    whole = flow.around(reel.track, 0, reel.fps, "in", 1e6)
    said = flow.word(whole)
    r.camera = {**r.camera, "read": "direction", "moves": said or "holds", **{k: round(whole[k], 3) for k in ("vx", "vy", "zoom", "turn")},
                "subject_motion": round(whole["resid"], 3), "opens": flow.word(r.entry) or "holding", "closes": flow.word(r.exit) or "holding"}


def _round(m: dict) -> dict:
    return {k: round(float(v), 3) for k, v in m.items()}


# --------------------------------------------------------------------------
# from the index
# --------------------------------------------------------------------------

def _view_box(b: list, rec: dict, aspect: float) -> list | None:
    """A Vision box (bottom-left origin, shares of the whole picture) as
    [x, y, w, h] with a top-left origin in the view the video shows."""
    x, y, w, h = float(b[0]), 1.0 - float(b[1]) - float(b[3]), float(b[2]), float(b[3])
    pw, ph = float(rec.get("width") or 9), float(rec.get("height") or 16)
    a = pw / ph
    if a > aspect * 1.02:                  # the sides are cut away
        k = aspect / a
        x, w = (x - (1 - k) / 2) / k, w / k
    elif a < aspect / 1.02:                # the top and bottom are
        k = a / aspect
        y, h = (y - (1 - k) / 2) / k, h / k
    if x + w <= 0 or y + h <= 0 or x >= 1 or y >= 1:
        return None
    return [round(v, 4) for v in (x, y, w, h)]


def _read_samples(rec: dict, folder: Path, aspect: float) -> dict | None:
    """Every index sample of a clip, read for its shapes; kept beside the index."""
    files = (rec.get("samples") or {}).get("files") or []
    if not files:
        return None
    key = f"samples{VERSION}_{shape.VERSION}_{int(round(aspect * 1000))}"
    fa, fj = folder / "connect" / f"{key}.npz", folder / "connect" / f"{key}.json"
    try:
        z = np.load(fa)
        feats = json.loads(fj.read_text())
        if len(feats) == len(files) == len(z["hog"]):
            for f, e in zip(feats, z["edges"]):
                f["edges"] = e
            return {"hog": z["hog"], "layout": z["layout"], "feats": feats}
    except (OSError, ValueError, KeyError):
        pass
    imgs = frames.samples(rec, folder)
    if len(imgs) != len(files):
        return None
    feats = [shape.read(frames.view(im, aspect), full=True) for im in imgs]
    out = {"hog": np.stack([f["hog"] for f in feats]), "layout": np.stack([f["layout"] for f in feats])}
    plain = [{k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in f.items() if k not in ("hog", "layout", "edges")} for f in feats]
    try:
        fa.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(fa, hog=out["hog"], layout=out["layout"], edges=np.stack([f["edges"] for f in feats]))
        fj.write_text(json.dumps(plain))
    except OSError:
        pass
    return {**out, "feats": feats}


def _json(folder: Path, name: str):
    try:
        return json.loads((folder / name).read_text())
    except (OSError, ValueError):
        return None


def _strongest(feats: list[dict], st: np.ndarray, key: str, field_: str = "strength") -> tuple[dict, float] | None:
    if not feats:
        return None
    k = int(np.argmax([f[key][field_] for f in feats]))
    return feats[k][key], float(st[k])


def describe(shots: list, clips: dict[str, dict], aspect: float | None = None, folder_of=None, places: dict | None = None) -> list[Rep]:
    """A `Rep` for every shot (storyboard.Shot), from the index alone.
    `folder_of(clip id)` is where a clip's index lives (indexer.clip_dir)."""
    from web.backend import brief, reading
    from web.backend import places as places_mod
    if folder_of is None:
        from web.backend.indexer import clip_dir as folder_of
    if aspect is None:
        tall = sum(1 for c in clips.values() if (c.get("height") or 0) > (c.get("width") or 0))
        aspect = 9 / 16 if tall * 2 >= len(clips) else 16 / 9
    if places is None:
        try:
            places = places_mod.cached([s.gps for s in shots if s.gps])
        except Exception:  # noqa: BLE001 -- no place names is not an error
            places = {}
    stops = brief.spots(shots)
    per_clip: dict[str, dict | None] = {}
    tracks: dict[str, list] = {}
    out: list[Rep] = []
    seen_stop: set[int] = set()
    last_stop = max(stops.values()) if stops else 0
    for s in shots:
        rec = clips[s.clip_id]
        folder = folder_of(s.clip_id)
        if s.clip_id not in per_clip:
            per_clip[s.clip_id] = _read_samples(rec, folder, aspect)
            tracks[s.clip_id] = reading.track(rec)
        got = per_clip[s.clip_id]
        times = np.asarray((rec.get("samples") or {}).get("times") or [], np.float32)
        r = Rep(id=s.id, clip_id=s.clip_id, name=s.clip_name, start=float(s.start), end=float(s.end), when=s.when, gps=s.gps,
                stop=int(stops.get(s.id, 0)), order=int(getattr(s, "order", 0)), photo=bool(rec.get("photo")),
                worth=float(getattr(s, "worth", 0.5) or 0.5), vec=s.vec, labels=dict(s.labels or {}), rec=rec, aspect=aspect)
        # with no Vision reading the storyboard falls back to the colour histogram as a shot's vector;
        # that says two grey rooms are "the same view", so here a shot without Vision has no vector at all
        idx = int(s.id.split(":")[1]) if ":" in s.id else 0
        if not next((x.get("embedding") for x in rec.get("shots", []) if x.get("index") == idx), None):
            r.vec = np.zeros(0, np.float32)
        try:
            r.place = places_mod.name_at(s.gps, places) if s.gps else None
        except Exception:  # noqa: BLE001
            r.place = None
        rows = [x for x in tracks[s.clip_id] if s.start - 0.01 <= x["t"] <= s.end + 0.01]
        if got is not None and len(times):
            inside = np.flatnonzero((times >= s.start - 0.01) & (times <= s.end + 0.01))
            if not len(inside):
                inside = np.array([int(np.argmin(np.abs(times - (s.start + s.end) / 2)))])
            r.st, r.hog, r.layout = times[inside], got["hog"][inside], got["layout"][inside]
            r.feats = [got["feats"][i] for i in inside]
            fb, bb = _json(folder, "faceboxes.json") or [], _json(folder, "bodyboxes.json") or []
            for i in inside:
                faces = [v for v in (_view_box(b, rec, aspect) for b in (fb[i] if i < len(fb) and isinstance(fb[i], list) else [])) if v]
                bodies = [v for v in (_view_box(b, rec, aspect) for b in (bb[i] if i < len(bb) and isinstance(bb[i], list) else [])) if v]
                r.people.append({"faces": faces, "bodies": bodies})
        _semantics(r, s, rows, first_at_stop=r.stop not in seen_stop, last_stop=r.stop == last_stop)
        seen_stop.add(r.stop)
        out.append(r)
    return out


def _semantics(r: Rep, s, rows: list[dict], first_at_stop: bool, last_stop: bool) -> None:
    lab = sorted(((k, float(v)) for k, v in r.labels.items() if float(v) >= 0.3), key=lambda kv: -kv[1])
    r.objects = [k for k, _ in lab if k not in GENERIC][:8]
    names = {k for k, _ in lab}
    # ---- who is in it
    faces = [len(p["faces"]) for p in r.people] or [0]
    bodies = [b for p in r.people for b in p["bodies"]]
    face_boxes = [f for p in r.people for f in p["faces"]]
    big_face = max((f[3] for f in face_boxes), default=float(getattr(s, "face_area", 0.0) or 0.0) ** 0.5)
    seen = sum(1 for p in r.people if p["faces"] or p["bodies"]) / max(1, len(r.people))
    lens = sum(1 for x in rows if x["lens"]) / max(1, len(rows))
    r.subjects = {"people": int(max(max(faces), min(1, len(bodies)))), "on_screen": round(seen, 2), "largest_face": round(big_face, 3),
                  "source": "Vision face and body boxes, once a second" if r.people else "not read"}
    tall = max((b[3] for b in bodies), default=0.0)
    r.poses = {"joints": "not read (Vision gives boxes here, not limbs)",
               "framing": ("close" if big_face >= 0.28 else "half figure" if big_face >= 0.12 or tall >= 0.75 else
                           "full figure" if tall >= 0.35 else "small in the frame" if (bodies or face_boxes) else "nobody"),
               "faces_lens": round(lens, 2)}
    # ---- what happens
    voice = float(np.mean([x["voice"] for x in rows])) if rows else 0.0
    laugh = float(np.max([x["laugh"] for x in rows])) if rows else 0.0
    sing = float(np.max([x["sing"] for x in rows])) if rows else 0.0
    music = float(np.mean([x["music"] for x in rows])) if rows else 0.0
    motion = float(np.median([x["motion"] for x in rows])) if rows else float(getattr(s, "activity", 0.0) or 0.0)
    acts = []
    if voice >= 0.45:
        acts.append("talking to the lens" if lens >= 0.4 else "talking")
    if laugh >= 0.35:
        acts.append("laughing")
    if sing >= 0.45:
        acts.append("singing")
    if motion >= 30:
        acts.append("moving through the place" if names & TRANSIT else "a lot of movement")
    elif motion < 12:
        acts.append("holding still")
    r.actions = acts
    r.camera = {"read": "amount only (the index has no direction)", "amount": round(motion, 1),
                "moves": "moving" if motion >= 30 else "holds" if motion < 12 else "drifts"}
    # ---- geometry, shapes, depth, anchors
    geo, shapes, anchors = {}, [], []
    for key, word in (("stripes", "evenly spaced parallel lines"), ("converge", "lines running to one point"),
                      ("horizon", "one line across the frame"), ("frame", "a rectangle inside the frame")):
        got = _strongest(r.feats, r.st, key)
        if got is None:
            continue
        g, t = got
        geo[key] = {**{k: round(float(v), 3) for k, v in g.items()}, "t": round(t, 2)}
        if g["strength"] >= 0.35:
            shapes.append(word)
            if key == "stripes":
                anchors.append({"kind": "stripes", "t": round(t, 2), "angle": round(g["angle"], 1), "period": round(g["period"], 3), "strength": round(g["strength"], 2)})
            elif key == "converge":
                anchors.append({"kind": "vanishing point", "t": round(t, 2), "x": round(g["x"], 2), "y": round(g["y"], 2), "strength": round(g["strength"], 2)})
            elif key == "horizon":
                anchors.append({"kind": "horizon", "t": round(t, 2), "y": round(g["y"], 2), "strength": round(g["strength"], 2)})
            else:
                anchors.append({"kind": "frame", "t": round(t, 2), "box": [round(g[k], 2) for k in ("x0", "y0", "x1", "y1")], "strength": round(g["strength"], 2)})
    fig = _strongest(r.feats, r.st, "figure", "isolated")
    if fig is not None:
        g, t = fig
        geo["figure"] = {**{k: round(float(v), 3) for k, v in g.items()}, "t": round(t, 2)}
        if g["isolated"] >= 0.5:
            shapes.append("one thing standing out from an even ground")
            anchors.append({"kind": "figure", "t": round(t, 2), "x": round(g["x"], 2), "y": round(g["y"], 2), "w": round(g["w"], 2), "h": round(g["h"], 2), "strength": round(g["isolated"], 2)})
    for p, t in zip(r.people, r.st):
        for f in p["faces"][:1]:
            anchors.append({"kind": "face", "t": round(float(t), 2), "x": round(f[0] + f[2] / 2, 2), "y": round(f[1] + f[3] / 2, 2), "h": round(f[3], 2), "strength": 1.0})
            break
    r.geometry, r.shapes, r.anchors = geo, shapes, anchors[:8]
    cv = geo.get("converge", {})
    r.depth = {"read": "cue only (no depth reading on this machine)", "perspective": cv.get("strength", 0.0),
               "vanishing": [cv.get("x"), cv.get("y")] if cv.get("strength", 0) >= 0.35 else None}
    # ---- colour
    if r.feats:
        mid = r.feats[len(r.feats) // 2]["palette"]
        r.colours = {"colours": [[int(v) for v in c] for c in mid["colours"]], "weights": mid["weights"],
                     "bright": round(float(np.mean([f["palette"]["bright"] for f in r.feats])), 3),
                     "warm": round(float(np.mean([f["palette"]["warm"] for f in r.feats])), 3),
                     "sat": round(float(np.mean([f["palette"]["sat"] for f in r.feats])), 3)}
    # ---- what it leans towards, and its job
    bright, warm = r.colours.get("bright", 0.5), r.colours.get("warm", 0.0)
    energy = max(0.0, min(1.0, 0.55 * min(1.0, motion / 45.0) + 0.25 * min(1.0, laugh / 0.6) + 0.2 * min(1.0, max(music, sing))))
    words = []
    if laugh >= 0.35:
        words.append("joy (laughter is heard)")
    if energy >= 0.6:
        words.append("lively")
    elif energy <= 0.2 and voice < 0.3:
        words.append("quiet")
    if big_face >= 0.28:
        words.append("close to someone")
    if bright <= 0.25 or (r.when is not None and (r.when.hour >= 19 or r.when.hour < 5) and bright <= 0.4):
        words.append("night")
    elif warm >= 0.08 and bright >= 0.45:
        words.append("warm light")
    if names & {"sky", "landscape", "skyline", "ocean", "mountain"} and big_face < 0.12:
        words.append("open")
    r.emotion = {"read": "leanings of the measurements, not understanding", "energy": round(energy, 3), "leans": words,
                 "bright": round(bright, 3), "warm": round(warm, 3)}
    people = bool(face_boxes or bodies) or float(getattr(s, "face_area", 0.0) or 0.0) > 0.01
    if "talking to the lens" in acts:
        role = "talk"
    elif big_face >= 0.22:
        role = "portrait"
    elif names & TRANSIT and motion >= 20:
        role = "transit"
    elif not people and (names & SMALL or (fig is not None and fig[0]["isolated"] >= 0.5 and fig[0]["area"] < 0.08)):
        role = "detail"
    elif not people and (names & PLACE or first_at_stop):
        role = "establishing"
    elif people and motion >= 30:
        role = "action"
    elif last_stop and energy <= 0.3:
        role = "closing"
    else:
        role = "moment"
    r.role = role


def from_frames(sid: str, rgb: np.ndarray, fps: float = 12.0, start: float = 0.0, aspect: float | None = None, **kw) -> Rep:
    """A `Rep` from frames in memory, with no clip behind it (tests, and
    anything that already holds the frames). Looked at closely at once."""
    h, w = rgb.shape[1:3]
    aspect = aspect or w / h
    t = start + np.arange(len(rgb), dtype=np.float32) / fps
    r = Rep(id=sid, clip_id=sid.split(":")[0], name=sid, start=float(start), end=float(start + len(rgb) / fps), aspect=aspect, **kw)
    r.reel = reel_of(t, rgb, fps, aspect)
    k = np.arange(0, len(rgb), max(1, int(round(fps))))
    feats = [shape.read(frames.view(rgb[i], aspect), full=True) for i in k]
    r.st, r.feats = t[k], feats
    r.hog, r.layout = np.stack([f["hog"] for f in feats]), np.stack([f["layout"] for f in feats])
    r.people = [{"faces": [], "bodies": []} for _ in k]
    r.colours = {"bright": float(np.mean([f["palette"]["bright"] for f in feats])), "warm": float(np.mean([f["palette"]["warm"] for f in feats])),
                 "sat": float(np.mean([f["palette"]["sat"] for f in feats]))}
    r.emotion = {"energy": float(kw.get("worth", 0.5)), "leans": []}
    _moves(r)
    return r


def load(paths_or_ids: list[str] | None = None, folder: str | None = None, aspect: float | None = None) -> tuple[list[Rep], dict[str, dict], list]:
    """Every indexed clip under `folder` (or with these ids) as reps:
    (reps, clips by id, storyboard shots). Reads the index; decodes nothing
    of the originals."""
    import os
    from web.backend import indexer, storyboard as sb, worth
    root = indexer.CACHE / "clips"
    recs = []
    for d in sorted(root.iterdir()) if root.exists() else []:
        if paths_or_ids and d.name not in paths_or_ids:
            continue
        try:
            rec = indexer.load_indexed(d.name)
        except Exception:  # noqa: BLE001 -- a broken index entry is skipped, not fatal
            rec = None
        if not rec or not rec.get("shots") or not os.path.exists(rec.get("path") or ""):
            continue
        if folder and not os.path.abspath(rec["path"]).startswith(os.path.abspath(os.path.expanduser(folder))):
            continue
        recs.append(rec)
    recs = _one_each(recs, root)
    clips = {r["id"]: r for r in recs}
    shots = sb.shots_from_clips(recs)
    worth.annotate(shots, clips)
    return describe(shots, clips, aspect), clips, shots


def _one_each(recs: list[dict], root: Path) -> list[dict]:
    """One record per piece of footage. The same file is often in the index
    more than once (read again after it was touched, or a copy under another
    name), and two readings of one clip match each other perfectly: the
    strongest "connection" of a shoot would be a clip cut to itself. Same
    size, length and filming time = the same footage; the reading with the
    most beside it (people's boxes), then the newest, is kept."""
    import os
    best: dict[tuple, tuple] = {}
    for rec in recs:
        try:
            size = os.path.getsize(rec["path"])
        except OSError:
            size = 0
        key = (size, round(float(rec.get("duration") or 0), 2), rec.get("capture_time"))
        d = root / rec["id"]
        try:
            rank = (int((d / "faceboxes.json").exists()) + int((d / "bodyboxes.json").exists()), (d / "index.json").stat().st_mtime)
        except OSError:
            rank = (0, 0.0)
        if key not in best or rank > best[key][0]:
            best[key] = (rank, rec)
    return [rec for _, rec in best.values()]


def gap_m(a: Rep, b: Rep) -> float | None:
    """Metres between where two shots were filmed, if both say."""
    if not a.gps or not b.gps:
        return None
    la, lo = math.radians(a.gps[0]), math.radians(a.gps[1])
    lb, lp = math.radians(b.gps[0]), math.radians(b.gps[1])
    x = (lp - lo) * math.cos((la + lb) / 2)
    return 6371000.0 * math.hypot(x, lb - la)
