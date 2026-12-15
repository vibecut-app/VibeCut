"""The reference knowledge provider is optional: used when there, harmless when not."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["VIBECUT_KNOWLEDGE"] = "/nonexistent/knowledge.json"
from web.backend import knowledge as kn, direct

FAILS = []
def check(name, ok, detail=""):
    print(("  PASS  " if ok else "  FAIL  ") + name + (f": {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)

kn._measured = lambda d: {}          # the built-in record is not what's tested here
print("no provider")
base = direct.strategy("personality")
check("the director's own numbers stand", base["broll"] == direct.STYLES["personality"]["broll"] and "knowledge" not in base)

print("a provider's recommendations are used, within limits")
kn.set_provider(lambda q: {"source": "test", "pacing": {"broll_s": [0.9, 1.8], "talk_share": 5.0, "opening_s": 99},
                           "audio": {"music_gain": 3.0, "music_from": "start", "ambience": "yes"},
                           "typography": {"words": "none", "words_per_scene": 0},
                           "patterns": [{"id": "x", "text": "Let her voice run on", "when": "talk then b-roll"}],
                           "anti_patterns": ["Never even lengths"], "unknown": {"a": 1}} if q["direction"] == "personality" else None)
st = direct.strategy("personality")
check("pacing is taken", st["broll"] == (0.9, 1.8), st["broll"])
check("a number out of range is clamped, not trusted", st["talk_share"] == 0.9 and st["music_gain"] == 0.8 and st["opening_s"] == 8.0,
      (st["talk_share"], st["music_gain"], st["opening_s"]))
check("a wrong type is ignored", st["ambience"] == direct.STYLES["personality"]["ambience"])
check("typography is taken", st["words"] == "none" and st["words_per_scene"] == 0)
check("the trace can say where it came from", st["knowledge"]["source"] == "test" and st["knowledge"]["used"] == ["audio", "pacing", "typography"])
check("patterns reach a model as words", "Let her voice run on" in direct.brief_for("personality") and "Never even lengths" in direct.brief_for("personality"))
check("another direction is untouched (control)", direct.strategy("minimal")["broll"] == direct.STYLES["minimal"]["broll"])

print("a provider that fails or answers nonsense is no provider")
kn.set_provider(lambda q: 1 / 0)
check("raises -> the priors", direct.strategy("personality")["broll"] == direct.STYLES["personality"]["broll"])
kn.set_provider(lambda q: ["not", "an", "answer"])
check("wrong shape -> the priors", direct.strategy("personality")["broll"] == direct.STYLES["personality"]["broll"])
kn.set_provider(lambda q: {"pacing": {"broll_s": [3, 1]}})
check("an upside-down range -> the priors", direct.strategy("personality")["broll"] == direct.STYLES["personality"]["broll"])
kn.set_provider(None)

print("a knowledge file")
import json, tempfile
f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
json.dump({"version": 1, "source": "file", "directions": {"*": {"audio": {"music_gain": 0.3}}, "dayreel": {"pacing": {"broll_s": [0.6, 1.1]}}}}, f); f.close()
os.environ["VIBECUT_KNOWLEDGE"] = f.name
st = direct.strategy("dayreel")
check("the direction's entry lies over the one for all", st["broll"] == (0.6, 1.1) and st["music_gain"] == 0.3, (st["broll"], st["music_gain"]))
check("'*' alone reaches the others", direct.strategy("minimal")["music_gain"] == 0.3)
os.unlink(f.name)

print("the research engine's library, when its package is in the tree")
os.environ["VIBECUT_KNOWLEDGE"] = "/nonexistent.json"
import types
check("not in the tree: nothing, and nothing raised", kn._from_research({"direction": "personality"}) == {})
fake = types.ModuleType("creative_research")
card = lambda i, kind, can: {"id": i, "kind": kind, "name": i.title(), "goal": "why", "trigger": "when it fits", "vibecut": {"capability": can}}
fake.retrieve_editing_patterns = lambda intent, footage, plat, dur, top_k=5: {
    "library_version": "v3", "patterns": [card("cold open", "scene_strategy", "can"), card("split screen", "technique", "cannot"), card("l cut", "audio_treatment", "can")],
    "anti_patterns": [card("even lengths", "anti_pattern", "can")]}
sys.modules["creative_research"] = fake
g = kn.guidance({"direction": "personality", "format": "tall", "seconds": 90, "footage": {"talk_clips": 5}})
check("its picks arrive as recommendations", [r["id"] for r in g.get("narrative_strategies", [])] == ["cold open"] and [r["id"] for r in g.get("patterns", [])] == ["l cut"], g)
check("what the renderer can't do is not recommended", "split screen" not in str(g))
check("the anti-patterns ride along, and the source is named", g.get("anti_patterns") and "v3" in g.get("source", ""), g.get("source"))
fake.retrieve_editing_patterns = lambda *a, **k: {"library_version": None, "patterns": []}
check("an empty library is no provider", kn._from_research({"direction": "personality"}) == {})
fake.retrieve_editing_patterns = lambda *a, **k: 1 / 0
check("a library that fails is no provider", kn.guidance({"direction": "minimal"}) == kn.clean(kn._measured("minimal")))
del sys.modules["creative_research"]

print("\nALL PASS" if not FAILS else f"\nFAILED: {FAILS}")
sys.exit(1 if FAILS else 0)
