"""What made her Make read as "not a real vlog" (sarah, 2026-12-10: "就是不
smooth 不像一个真正的vlog 各种的 music 然后font都没有美感"). Each fixture
differs from its control in one respect:

- a stop line the reel held 0.75 s is held long enough to read, but never
  into the next line; one already long enough is left (control);
- a geocoder name only its own rounded point gives, among points that all
  say another, is replaced by theirs; a name its neighbours share stays, and
  a point with nothing around it looked up keeps its own (controls);
- a venue is named when the stop is about it, not for one shot of a drink
  among the laptop shots (control: the same venue, most shots showing food);
- a vlog's song: deep house and a birthday song out, lo-fi hip hop and an
  untagged song in; a sung song leans behind an instrumental;
- a shot whose own sound is a song plays it low under the vlog's song; one
  where someone talks, or with no music in it, is left (controls).

    python tests/test_real_vlog.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from types import SimpleNamespace

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-realvlog-"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{': ' + detail if detail else ''}")
    if not ok:
        failures.append(name)


def main() -> int:
    from web.backend import make, places, select as sel, songs, vlog

    print("words long enough to read")
    caps = [{"kind": "title", "text": "A day", "start": 0.0, "end": 2.0},
            {"kind": "scene", "text": "Mount Sinai Morningside\nclass time", "start": 2.0, "end": 2.75},
            {"kind": "scene", "text": "lunch", "start": 3.6, "end": 4.35},
            {"kind": "scene", "text": "heading out", "start": 20.0, "end": 23.0}]
    make.readable(caps)
    a, b, c = caps[1], caps[2], caps[3]
    check("a 0.75 s line stops just before the next one comes", abs(a["end"] - (3.6 - make.LINE_GAP_S)) < 1e-6, str(a["end"]))
    check("a 0.75 s line with room is held at least READ_MIN_S", b["end"] - b["start"] >= make.READ_MIN_S - 1e-6, str(b))
    check("one already long enough is left (control)", c["end"] == 23.0, str(c))
    long_ = [{"kind": "scene", "text": "the coffee place by the river was closed so we walked", "start": 0.0, "end": 0.8}]
    make.readable(long_)
    check("a long line gets its reading time", long_[0]["end"] >= 3.5, str(long_[0]["end"]))

    print("place names the neighbours agree with")
    col = {"place": "Columbia University", "area": "Manhattan"}
    found = {"40.805,-73.962": {"place": "Mount Sinai Morningside", "area": "Manhattan"},
             "40.806,-73.962": col, "40.806,-73.963": col, "40.806,-73.961": col, "40.805,-73.963": col}
    check("a stray name among its neighbours' is replaced by theirs",
          places.steady_name((40.8048, -73.9623), found) == "Columbia University")
    check("a name its neighbours share stays (control)", places.steady_name((40.8061, -73.9624), found) == "Columbia University")
    alone = {"40.7,-73.9": {"place": "Somewhere Cafe"}}
    check("nothing around it looked up: its own name (control)", places.steady_name((40.7001, -73.9001), alone) == "Somewhere Cafe")

    print("a venue when the stop is about it")
    g = (40.8079, -73.9623)
    pois = {places.poi_key(g): {"pois": [{"name": "Miracle Thai", "cat": "MKPOICategoryRestaurant", "m": 40}]}}
    food, desk = {"plate": 0.8, "tableware": 0.7}, {"computer": 0.7, "desk": 0.6}
    shot = lambda i, labels: SimpleNamespace(id=f"s{i}", gps=g, labels=labels)  # noqa: E731
    pick = lambda s: SimpleNamespace(shot=s)  # noqa: E731
    check("the fixture's food shot does name the venue on its own", places.venue_at(g, food, pois) == "Miracle Thai")
    mostly_desk = sel.Plan(hook=[], sessions=[[pick(shot(1, desk)), pick(shot(2, food)), pick(shot(3, desk))]], titles=["a"])
    mostly_food = sel.Plan(hook=[], sessions=[[pick(shot(1, food)), pick(shot(2, food)), pick(shot(3, desk))]], titles=["a"])
    check("one drink among the laptop shots names no restaurant", make.stop_places(mostly_desk, pois) != ["Miracle Thai"],
          str(make.stop_places(mostly_desk, pois)))
    check("a stop that is mostly food names it (control)", make.stop_places(mostly_food, pois) == ["Miracle Thai"],
          str(make.stop_places(mostly_food, pois)))

    print("a vlog's song")
    tr = lambda title, tags=(), genres=(): SimpleNamespace(title=title, meta={"licence": {"tags": list(tags), "genres": list(genres)}})  # noqa: E731
    check("deep house out", not songs.fits_vlog(tr("All my Life", ["upbeat", "vocal"], ["dance", "deephouse"])))
    check("a birthday song out", not songs.fits_vlog(tr("Happy Birthday", ["happy", "happybirthday"], ["edm"])))
    check("lo-fi hip hop in, though it says hip hop", songs.fits_vlog(tr("Study", ["lofi", "chill"], ["hiphop", "rap"])))
    check("an untagged song in (control: her own folder, the pack)", songs.fits_vlog(tr("pack-07")))
    check("a sung song leans behind an instrumental",
          songs.vlog_lean(tr("A", ["acoustic", "vocal"])) < songs.vlog_lean(tr("B", ["acoustic", "instrumental"])))

    print("one song at a time")
    clips = {"cafe": {"sound": {"music": [0.9] * 8, "voice": [0.05] * 8}},
             "talk": {"sound": {"music": [0.9] * 8, "voice": [0.8] * 8}},
             "street": {"sound": {"music": [0.05] * 8, "voice": [0.05] * 8}}}
    p = lambda cid: SimpleNamespace(shot=SimpleNamespace(id=f"{cid}:0", clip_id=cid), start=1.0, end=5.0)  # noqa: E731
    ops = vlog.no_second_song(sel.Plan(hook=[], sessions=[[p("cafe"), p("talk"), p("street")]], titles=["a"]), clips)
    check("the cafe's song goes low under the vlog's song", ops == [{"op": "set_shot", "shot": "cafe:0", "gain": vlog.SONG_GAIN}], str(ops))
    check("…talk over a song and a street with none are left (controls)", all(o["shot"] == "cafe:0" for o in ops))
    check("…and a plan with no clips passed changes nothing",
          vlog.no_second_song(sel.Plan(hook=[], sessions=[[p("cafe")]], titles=["a"]), None) == [])

    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
