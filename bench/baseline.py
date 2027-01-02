"""Today's pipeline against the corrected one, on the same clips and the same plan.

One run puts a folder of clips through the real app of ONE checkout (import ->
Make -> export through the browser) and writes down what happened to every
decision on the way:

- raw clips, the clips offered to the planner, the clips it selected
- every clip that went missing afterwards, and which step took it
- seconds planned, seconds after each step, seconds in the file
- the final shot sequence, the captions, the music
- every decision changed after planning, step by step, with the old and the
  new value

`--tree` names the checkout to run, so "before" is main and "after" is the
branch, each with its own cache; `compare` puts two runs side by side.

    python -m bench.baseline run --tree ../main --clips <folder> --format wide --plan plan.json --name before --out <dir>
    python -m bench.baseline run --clips <folder> --format wide --plan plan.json --name after --out <dir>
    python -m bench.baseline compare <dir>/before.json <dir>/after.json

**No paid call, ever.** With `--plan` the AI editor's request is built as usual
and answered from the file; without it the free rules plan the edit. Any other
request to a model raises. A plan is either the AI editor's answer with clips
named by file (`{"source": "...", "sequences": [...]}`, editorial.SCHEMA) or is
made from a video the creator already has:

    python -m bench.baseline plan <saved project>.json --names names.json --out plan.json

which reads the shots, order, titles and captions of its AI-planned Make turn.

`fields` answers another question: of everything the planner may say, what
reaches the video? It changes one field of the plan at a time, makes the video
again, and reports which of the things the export is rendered from moved
(nothing = the field is only a note):

    python -m bench.baseline fields --clips <folder> --plan plan.json --name fields --out <dir>

The plan names the creator's files and holds their lines: keep it, and the
results, out of the repository.

Runs are repeatable: a fixed hash seed, the editor pass capped by tries rather
than seconds, songs from the local music folder only.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MEDIA = (".mov", ".mp4", ".m4v")


# --------------------------------------------------------------------------
# a plan out of a video that was already made
# --------------------------------------------------------------------------

def from_project(project: dict, names: dict[str, str]) -> dict:
    """The AI-planned Make turn of a saved video, as the AI editor would have
    answered it. `names`: clip id -> file name. The chapter planner of
    before 2026-12-14 chose clips, order, lengths, titles and captions; the
    rules chose which seconds, so those come along as they were."""
    turn = next(t for t in project["turns"] if any(o.get("op") == "choose_option" for o in t["ops"]))
    made = next((e for e in project.get("events") or [] if e.get("kind") == "make" and e.get("ai")), None)
    if made is None:
        raise SystemExit("that video wasn't planned by AI")
    board = next(o for o in turn["ops"] if o["op"] == "choose_option")["snapshot"]
    heads = {o["anchor"]["id"]: o for o in turn["ops"] if o.get("op") == "add_overlay" and o.get("kind") == "heading"}
    caps = {o["anchor"]["id"]: o["text"] for o in turn["ops"] if o.get("op") == "add_overlay" and o.get("kind") == "caption"}
    seqs = []
    for b in board["beats"]:
        h = heads.get(b["id"]) or {}
        seqs.append({"name": b["title"], "idea": b.get("detail", ""), "title": h.get("text", ""), "subtitle": h.get("sub", ""),
                     "clock": False, "shots": [{"clip": names[s["id"].split(":")[0]], "in": s["start"], "out": s["end"], "why": "",
                                                "sound": "under", "join": "auto", "caption": caps.get(s["id"], ""), "said": False}
                                               for s in b["shots"]]})
    return {"source": f"{made['ai'].get('model')}'s plan of a saved video (clips, order, lengths, titles, captions; "
                      "the seconds inside each clip were the rules')",
            "video_title": "", "music": "steady", "opening": "", "ending": "", "removed": "", "sequences": seqs}


# --------------------------------------------------------------------------
# one run, inside the checkout being measured
# --------------------------------------------------------------------------

def replay_plan(plan: dict, seen: dict) -> None:
    """Answer the AI editor from the file and refuse every other call."""
    from web.backend import editorial, oai
    offered = editorial.offered

    def keep(clips, cut):
        items, hidden = offered(clips, cut)
        seen["items"], seen["hidden"] = items, hidden
        seen["sheet"] = [editorial.describe(o) for o in items]
        return items, hidden

    def ask(system, content, schema, name, *a, **k):
        usage = {"cost": 0.0, "model": "a cached plan", "prompt_tokens": 0, "completion_tokens": 0}
        if name == "edit_check":
            seen["check"] = "answered 'nothing to fix': no cached answer fits this cut"
            return {"summary": "", "issues": [], "fixes": []}, usage
        if name != "editor_cut":
            raise oai.OAIError(f"this benchmark makes no paid calls ({name})")
        n = {o.rec["name"]: o.n for o in seen["items"]}
        ans = json.loads(json.dumps({k_: v for k_, v in plan.items() if k_ != "source"}))
        for q in ans["sequences"]:
            for s in q["shots"]:
                s["clip"] = n.get(s["clip"], 0)
        seen["asked"] = {"frames": sum(1 for c in content if c.get("type") != "text"),
                         "text": sum(len(c.get("text") or "") for c in content)}
        return ans, usage
    editorial.offered, oai.ask_json = keep, ask
    oai.enabled = oai.has_key = lambda: True


def words_on(board: dict, ov) -> list[dict]:
    return [{"id": o["id"], "kind": o["kind"], "text": o["text"], "sub": o.get("sub") or "",
             "at": round(o["start"], 2), "until": round(o["end"], 2)} for o in ov.resolve(board)]


def rows_of(board: dict, timeline, names: dict[str, str]) -> list[dict]:
    return [{"key": it["key"], "clip": names.get(it["clip_id"], it["clip_id"]), "in": round(it["src_start"], 2),
             "out": round(it["src_end"], 2), "at": round(it["seq_start"], 2), "s": round(it["seq_end"] - it["seq_start"], 2),
             "part": it.get("beat_id")} for it in timeline.layout(board) if it["kind"] == "shot"]


def changes(was: dict, now: dict) -> list[dict]:
    """What one step did to the edit: {what, clip, from, to}, read off the two
    edits, never off what the step says it did."""
    out = []
    a, b = {r["key"]: r for r in was["shots"]}, {r["key"]: r for r in now["shots"]}
    span = lambda r: f"{r['in']:.2f}-{r['out']:.2f}"  # noqa: E731
    for k, r in a.items():
        if k not in b:
            out.append({"what": "shot taken out", "clip": r["clip"], "from": span(r), "to": None})
        elif abs(b[k]["in"] - r["in"]) > 0.02 or abs(b[k]["out"] - r["out"]) > 0.02:
            out.append({"what": "seconds changed", "clip": r["clip"], "from": span(r), "to": span(b[k])})
    out += [{"what": "shot put in", "clip": r["clip"], "from": None, "to": span(r)} for k, r in b.items() if k not in a]
    both = [k for k in a if k in b]
    order = [k for k in b if k in a]
    if both != order:
        out.append({"what": "order changed", "clip": None, "from": [a[k]["clip"] for k in both], "to": [a[k]["clip"] for k in order]})
    wa, wb = {o["id"]: o for o in was["words"]}, {o["id"]: o for o in now["words"]}
    for k, o in wa.items():
        if k not in wb:
            out.append({"what": "caption taken off", "clip": None, "from": o["text"], "to": None})
        elif (o["text"], o["sub"]) != (wb[k]["text"], wb[k]["sub"]):
            out.append({"what": "caption reworded", "clip": None, "from": o["text"], "to": wb[k]["text"]})
    out += [{"what": "caption added", "clip": None, "from": None, "to": o["text"]} for k, o in wb.items() if k not in wa]
    ma, mb = was["music"] or {}, now["music"] or {}
    if ma.get("track") != mb.get("track"):
        out.append({"what": "song changed", "clip": None, "from": ma.get("track"), "to": mb.get("track")})
    return out


def taken_by_check(planned: list[dict], first: list[dict], report: dict, items, names: dict[str, str]) -> list[dict]:
    """Planned shots that never reached the first cut, each with the check
    that took it: the same picture as one already in, or the report's own
    count when it isn't that."""
    from web.backend import select as sel
    shot = {o.rec["name"]: o.shots[0] for o in items}
    left = [(r["clip"], r) for r in first]
    out, kept = [], []
    for p in planned:
        hit = next((x for x in left if x[0] == p["clip"]), None)
        if hit:
            left.remove(hit)
            kept.append(p["clip"])
            continue
        if p["clip"] not in shot:
            out.append({**p, "why": "the clip wasn't on the planner's sheet"})
            continue
        twin = next((k for k in kept if k in shot and sel.same_view(shot[p["clip"]], shot[k])), None)
        out.append({**p, "why": f"called the same picture as {twin}" if twin else
                    "another check (" + ", ".join(f"{k} {report[k]}" for k in ("repeat", "invented", "tiny") if report.get(k)) + ")"})
    return out


def one(a) -> dict:
    tree = Path(a.tree).resolve()
    sys.path[0] = str(tree)
    os.chdir(tree)
    from fastapi.testclient import TestClient
    from web.backend import app as backend, board as bd, oai, overlays as ov, timeline

    def no_network(*_a, **_k):
        raise oai.OAIError("this benchmark makes no paid calls")
    oai._post = no_network
    plan, seen = (json.loads(Path(a.plan).read_text()) if a.plan else None), {}
    if plan:
        replay_plan(plan, seen)
    clips = sorted(str(p) for p in Path(a.clips).iterdir() if p.suffix.lower() in MEDIA)
    row: dict = {"name": a.name, "tree": subprocess.run(["git", "describe", "--always", "--dirty"], capture_output=True, text=True,
                                                        cwd=tree).stdout.strip(),
                 "format": a.format, "planner": plan["source"] if plan else "the free rules", "raw_clips": len(clips)}
    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": a.name})

        def wait(url: str, job: dict) -> dict:
            while job.get("stage") not in ("done", "error"):
                time.sleep(0.3)
                job = c.get(f"{url}/{job['id']}").json()
            return job
        got = wait("/api/jobs", c.post("/api/import", json={"paths": clips}).json())
        if got["stage"] == "error":
            raise SystemExit(f"import failed: {got}")
        names = {cid: r["name"] for cid, r in backend.CLIPS.items()}
        body = {"format": a.format, "look": a.look, "music": True}
        if a.seconds:
            body["seconds"] = a.seconds
        if plan:
            body["ai_ok"] = 1.0
        mk = wait("/api/make", c.post("/api/make", json=body).json())
        if mk["stage"] != "done":
            raise SystemExit(f"Make failed: {mk}")
        rough = backend.PLAN["plan"]
        row["rough_cut_left_out"] = [{"clip": names.get(cid), "why": v.get("en")} for cid, v in rough.clips.items()
                                     if cid in backend.cut.for_story(rough)[0]]
        trace = {s["step"]: s for s in c.get("/api/make/trace").json()["trace"]}
        moments, turn = trace["moments"], trace.get("the turn") or {}
        report = (trace.get("ai planner") or {}).get("editor") or {}
        if plan:
            planned = [{"clip": s["clip"], "in": round(s["in"], 2), "out": round(s["out"], 2), "caption": s.get("caption", "")}
                       for q in plan["sequences"] for s in q["shots"]]
            row["offered"] = [o.rec["name"] for o in seen["items"]]
            row["marked_look_alike"] = sum("looks like" in s for s in seen["sheet"])
            row["taken_by_check"] = taken_by_check(planned, moments["rows"], report, seen["items"], names)
            row["check_report"] = {k: v for k, v in report.items() if isinstance(v, int) and v}
            row["self_check"] = seen.get("check")
            row["planned_words"] = [x for q in plan["sequences"] for x in [q["title"], q["subtitle"], *(s.get("caption") for s in q["shots"])] if x]
        else:
            planned = [{"clip": r["clip"], "in": r["in"], "out": r["out"], "caption": ""} for r in moments["rows"] if r["where"] != "teaser"]
            out = backend.cut.for_story(rough)[0]
            row["offered"] = [n for cid, n in names.items() if cid not in out]
            row["taken_by_check"] = []
            row["planned_words"] = []
        row["planner_notes"] = moments.get("notes")
        row["selected"] = list(dict.fromkeys(p["clip"] for p in planned))
        row["planned"] = planned
        row["seconds"] = {"planned": round(sum(p["out"] - p["in"] for p in planned), 1), "after the checks": moments["seconds"],
                          "after the music": turn.get("seconds")}

        # the edit after every turn, rebuilt from the log
        steps, was = [], None
        turns = [t for t in backend.SESSION.turns if not t.undone]
        for k in range(1, len(turns) + 1):
            s = bd.Session()
            s.turns = turns[:k]
            s.replay(backend.CATALOG["cat"], backend._make_proposals)
            if not s.board:
                continue
            now = {"shots": rows_of(s.board, timeline, names), "words": words_on(s.board, ov), "music": s.board.get("music")}
            if was is None:
                first = {"step": "the music's beat and the vlog rules", "says": "", "changes": [
                    {"what": "seconds changed", "clip": p["clip"], "from": f"{p['in']:.2f}-{p['out']:.2f}", "to": f"{r['in']:.2f}-{r['out']:.2f}"}
                    for p, r in pair(planned, now["shots"]) if abs(p["in"] - r["in"]) > 0.02 or abs(p["out"] - r["out"]) > 0.02]}
                lines = {x for o in now["words"] for x in (o["text"], o["sub"]) if x}
                first["changes"] += [{"what": "caption never put on", "clip": None, "from": x, "to": None} for x in row["planned_words"] if x not in lines]
                steps.append(first)
            else:
                steps.append({"step": turns[k - 1].text, "says": turns[k - 1].reply, "changes": changes(was, now)})
            row["seconds"][f"after “{turns[k - 1].text}”"] = round(sum(r["s"] for r in now["shots"]), 1)
            was = now
        row["steps"] = steps
        final = [it for it in timeline.layout(backend.SESSION.board) if it["kind"] == "shot"]
        row["seconds"]["delivered"] = round(max(it["seq_end"] for it in final), 1)
        row["sequence"], row["words"] = was["shots"], was["words"]
        row["clips_shown"] = list(dict.fromkeys(r["clip"] for r in was["shots"]))
        row["part_names"] = {b["id"]: b["title"] for b in backend.SESSION.board["beats"]}
        row["music"] = {k: v for k, v in trace["music"].items() if k in ("source", "track", "bpm", "in_point_s", "others", "fitter")}
        row["music"]["feel_asked"] = (plan or {}).get("music")
        row["text_style"] = {k: v for k, v in ((backend.SESSION.board.get("overlay_style") or {}).items()) if v is not None}
        pid = backend.PROJECT["p"].id
        row["project_file"] = str(Path(os.environ["VIBECUT_CACHE"]) / "projects" / f"{pid}.json")
        if not a.no_export:
            from bench import e2e
            _, job, st = e2e.ui_export(pid)
            if not job or job.get("stage") != "done":
                raise SystemExit(f"export failed: {job}")
            row["file"] = job["path"]
            rep = st.get("report") or {}
            row["file_check"] = {"verdict": rep.get("verdict"), "headline": rep.get("headline"),
                                 "notes": [n.get("title") for n in rep.get("notes", [])]}
            m = e2e.ff_measure(job["path"])
            row["seconds"]["in the file"], row["lufs"], row["true_peak_db"] = round(m["video_s"], 1), m["lufs"], m["true_peak_db"]
    return row


# --------------------------------------------------------------------------
# which of the planner's fields reach the video
# --------------------------------------------------------------------------

def _tries(plan: dict):
    """(field, a plan with only that field changed). The shot touched is the
    first of the longest part, away from the opening and the ending."""
    big = max(range(len(plan["sequences"])), key=lambda k: len(plan["sequences"][k]["shots"]))

    def but(change) -> dict:
        p = json.loads(json.dumps(plan))
        change(p, p["sequences"][big], p["sequences"][big]["shots"])
        return p
    note = "a sentence the planner wrote"
    for f in ("video_title", "opening", "ending", "removed"):
        yield f, but(lambda p, q, s, f=f: p.update({f: note}))
    yield "music", but(lambda p, q, s: p.update(music={**p["music"], "feel": "quick" if p["music"]["feel"] != "quick" else "calm"} if isinstance(p["music"], dict)
                                               else "quick" if p["music"] != "quick" else "calm"))
    yield "part: idea", but(lambda p, q, s: q.update(idea=note))
    yield "part: name", but(lambda p, q, s: q.update(name="another name"))
    yield "part: title", but(lambda p, q, s: q.update(title="another title"))
    yield "part: subtitle", but(lambda p, q, s: q.update(subtitle="another line"))
    yield "part: clock", but(lambda p, q, s: q.update(clock=not q["clock"]))
    yield "parts: their order", but(lambda p, q, s: p["sequences"].append(p["sequences"].pop(big)))
    yield "shot: why", but(lambda p, q, s: s[1].update(why=note))
    yield "shot: in and out", but(lambda p, q, s: s[1].update(out=round(s[1]["out"] - 0.4, 2)))
    yield "shots: their order", but(lambda p, q, s: s.insert(0, s.pop(1)))
    yield "shot: sound up", but(lambda p, q, s: s[1].update(sound="up"))
    yield "shot: sound mute", but(lambda p, q, s: s[1].update(sound="mute"))
    yield "shot: join hard", but(lambda p, q, s: s[1].update(join="hard"))
    # a caption on a short shot under its part's title has no room, whatever it
    # says, so these two change a shot the planner already gave a caption
    had = next(((i, j) for i, q in enumerate(plan["sequences"]) for j, s in enumerate(q["shots"]) if s.get("caption")), None)
    if had:
        at = lambda p: p["sequences"][had[0]]["shots"][had[1]]  # noqa: E731
        yield "shot: caption", but(lambda p, q, s: at(p).update(caption="almost there"))
        yield "shot: said", but(lambda p, q, s: at(p).update(said=True))
    # the plan's reasons (web/backend/intent.py): what the video is for, and what each scene and shot is for
    song = lambda p: {"feel": p["music"], "like": "", "enters": 1, "out": [], "leaves": 0, "level": "normal"} if isinstance(p["music"], str) else p["music"]  # noqa: E731,E501
    first = 1 + sum(len(q["shots"]) for q in plan["sequences"][:big])
    for f, v in (("premise", note), ("manner", "uneventful"), ("progression", "settles"), ("mood", "golden"), ("cuts", "plain"), ("words", "none"),
                 ("words", "some")):
        yield f"video: {f} {v if v != note else ''}".strip(), but(lambda p, q, s, f=f, v=v: p.update({f: v}))
    for f, v in (("feel", "none"), ("like", "jazz piano"), ("enters", first), ("out", [first + 1]), ("leaves", first), ("level", "low")):
        yield f"music: {f}", but(lambda p, q, s, f=f, v=v: p.update(music={**song(p), f: v}))
    for f, v in (("link", "contrast"), ("feeling", note), ("pace", "linger"), ("heard", "place"), ("heard", "quiet"), ("heard", "music")):
        yield f"part: {f} {v if v != note else ''}".strip(), but(lambda p, q, s, f=f, v=v: q.update({f: v}))
    for f, v in (("purpose", "reaction"), ("shortest", 9.0), ("longest", 0.5)):
        yield f"shot: {f}", but(lambda p, q, s, f=f, v=v: s[1].update({f: v}))
    yield "shot: moments", but(lambda p, q, s: s[1].update(moments=[{"from": s[1]["in"], "to": s[1]["out"], "what": note}]))
    if had:
        yield "shot: bare", but(lambda p, q, s: at(p).update(bare=True))


def rendered_from(board: dict, timeline, ov) -> dict:
    """What the export is given (app.api_export -> export.create), by kind."""
    mx = board.get("music") or {}
    try:
        from web.backend import intent
        mx = intent.mix(board) or {}        # the plan's silences, as the mixer is given them
    except ImportError:
        pass                                # a checkout from before the storyboard kept its reasons
    items = [{k: v for k, v in it.items() if k not in ("beat_id", "beat_title")} for it in timeline.layout(board)]
    return {"picture": items, "captions": [{k: o.get(k) for k in ("kind", "text", "sub", "start", "end", "look", "pos")} for o in ov.resolve(board)],
            "song": mx.get("track"), "music level": {k: v for k, v in mx.items() if k != "track"},
            "sound at the cuts": board.get("joins"), "look": [board.get("look"), board.get("mood")],
            "part names (timeline only)": [b["title"] for b in board["beats"]]}


def fields(a) -> dict:
    tree = Path(a.tree).resolve()
    sys.path[0] = str(tree)
    os.chdir(tree)
    from fastapi.testclient import TestClient
    from web.backend import app as backend, editorial, oai, overlays as ov, timeline

    def no_network(*_a, **_k):
        raise oai.OAIError("this benchmark makes no paid calls")
    oai._post = no_network
    plan, real = json.loads(Path(a.plan).read_text()), (editorial.offered, oai.ask_json)
    out: dict = {"name": a.name, "rows": []}
    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": a.name})
        job = c.post("/api/import", json={"paths": sorted(str(p) for p in Path(a.clips).iterdir() if p.suffix.lower() in MEDIA)}).json()
        while job.get("stage") not in ("done", "error"):
            time.sleep(0.3)
            job = c.get(f"/api/jobs/{job['id']}").json()

        def made(p: dict) -> dict:
            editorial.offered, oai.ask_json = real
            replay_plan(p, {})
            j = c.post("/api/make", json={"format": a.format, "look": a.look, "music": True, "ai_ok": 1.0,
                                          **({"seconds": a.seconds} if a.seconds else {})}).json()
            while j.get("stage") not in ("done", "error"):
                time.sleep(0.1)
                j = c.get(f"/api/make/{j['id']}").json()
            if j["stage"] != "done":
                raise SystemExit(f"Make failed: {j}")
            return rendered_from(backend.SESSION.board, timeline, ov)
        base = made(plan)
        if made(plan) != base:
            raise SystemExit("the same plan made two different videos: nothing below would mean anything")
        for name, p in _tries(plan):
            if a.only and a.only not in name:
                continue
            now = made(p)
            row = {"field": name, "moves": [k for k in base if now[k] != base[k]]}
            out["rows"].append(row)
            print(f"{row['field']:22} {', '.join(row['moves']) or 'nothing'}", flush=True)
    return out


def pair(planned: list[dict], shots: list[dict]):
    """Planned shots and the shots of the first cut, matched clip by clip in order."""
    left = list(shots)
    for p in planned:
        r = next((x for x in left if x["clip"] == p["clip"]), None)
        if r:
            left.remove(r)
            yield p, r


# --------------------------------------------------------------------------
# side by side
# --------------------------------------------------------------------------

def table(a: dict, b: dict) -> str:
    over = lambda r: sum(len(s["changes"]) for s in r["steps"]) + len(r["taken_by_check"])  # noqa: E731
    sec = lambda r, k: r["seconds"].get(k)  # noqa: E731
    lines = [("raw clips", a["raw_clips"], b["raw_clips"]), ("offered to the planner", len(a["offered"]), len(b["offered"])),
             ("clips it chose", len(a["selected"]), len(b["selected"])),
             ("chosen shots thrown out by the checks", len(a["taken_by_check"]), len(b["taken_by_check"])),
             ("clips in the video", len(a["clips_shown"]), len(b["clips_shown"])),
             ("shots in the video", len(a["sequence"]), len(b["sequence"])),
             ("seconds planned", sec(a, "planned"), sec(b, "planned")), ("seconds delivered", sec(a, "delivered"), sec(b, "delivered")),
             ("captions on screen", len(a["words"]), len(b["words"])),
             ("decisions changed after planning", over(a), over(b)), ("song", a["music"]["track"], b["music"]["track"])]
    w = max(len(x[0]) for x in lines)
    return "\n".join([f"{'':{w}}  {a['name']:>24}  {b['name']:>24}"] + [f"{n:{w}}  {str(x):>24}  {str(y):>24}" for n, x, y in lines])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    r = sub.add_parser("run")
    r.add_argument("--tree", default=str(HERE))
    r.add_argument("--clips", required=True)
    r.add_argument("--plan")
    r.add_argument("--format", default="wide")
    r.add_argument("--look", default="cozy")
    r.add_argument("--seconds", type=float)
    r.add_argument("--name", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--no-export", action="store_true")
    p = sub.add_parser("plan")
    p.add_argument("project")
    p.add_argument("--names", required=True)
    p.add_argument("--out", required=True)
    f = sub.add_parser("fields")
    f.add_argument("--tree", default=str(HERE))
    f.add_argument("--clips", required=True)
    f.add_argument("--plan", required=True)
    f.add_argument("--format", default="wide")
    f.add_argument("--look", default="cozy")
    f.add_argument("--seconds", type=float)
    f.add_argument("--name", required=True)
    f.add_argument("--out", required=True)
    f.add_argument("--only", help="just the fields with this in their name")
    c = sub.add_parser("compare")
    c.add_argument("before")
    c.add_argument("after")
    a = ap.parse_args()
    if a.do == "plan":
        Path(a.out).write_text(json.dumps(from_project(json.loads(Path(a.project).read_text()), json.loads(Path(a.names).read_text())), indent=1))
        return 0
    if a.do == "compare":
        print(table(json.loads(Path(a.before).read_text()), json.loads(Path(a.after).read_text())))
        return 0
    if os.environ.get("PYTHONHASHSEED") != "0":      # set before Python starts, or not at all
        # by path, so that `web` and `bench` are imported from --tree and not from this checkout
        return subprocess.call([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]], env={**os.environ, "PYTHONHASHSEED": "0"})
    out = Path(a.out).resolve()
    a.clips, a.plan = str(Path(a.clips).resolve()), str(Path(a.plan).resolve()) if a.plan else None
    out.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("VIBECUT_CACHE", str(out / f"{a.name}-cache"))
    os.environ.setdefault("VIBECUT_EXPORTS", str(out / "files"))
    os.environ.setdefault("VIBECUT_AGENT_TRIES", "57")
    row = fields(a) if a.do == "fields" else one(a)
    (out / f"{a.name}.json").write_text(json.dumps(row, indent=1, default=str))
    if a.do == "fields":
        return 0
    print(json.dumps({k: row.get(k) for k in ("name", "tree", "seconds", "music", "file", "file_check")}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
