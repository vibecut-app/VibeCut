"""A file that can't be read is explained in plain words: no server folders,
no ffprobe output. Each bad file against a good one (beta QA, 2026-12-14)."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cutgrammar import media  # noqa: E402
from web.backend import indexer  # noqa: E402

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS  " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""))
    if not ok:
        FAILS.append(name)


def why(p: Path) -> str | None:
    try:
        media.probe(str(p))
    except Exception as e:  # noqa: BLE001
        return indexer.plain_error(e, str(p))
    return None


with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    good = root / "good.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=1",
                    "-pix_fmt", "yuv420p", str(good)], check=True)
    empty = root / "empty.mp4"
    empty.write_bytes(b"")
    junk = root / "junk.mp4"
    junk.write_bytes(bytes(range(256)) * 40)
    cut = root / "cut.mp4"
    cut.write_bytes(good.read_bytes()[:400])

    check("a good file has nothing to explain", why(good) is None)
    for p in (empty, junk, cut):
        w = why(p) or ""
        check(f"{p.name}: a reason is given", bool(w), w)
        check(f"{p.name}: the reason names no folder", d not in w and "/" not in w, w)
        check(f"{p.name}: the reason carries no ffprobe output", "ffprobe" not in w and "moov" not in w and "0x" not in w, w)
    check("an empty file says it is empty", "empty" in (why(empty) or ""))
    gone = indexer.plain_error(OSError("x"), str(root / "nope.mp4"))
    check("a file that went away says so", "no longer there" in gone, gone)

print("\n%d failed" % len(FAILS) if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
