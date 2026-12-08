"""Hard cases for the end-to-end benchmark, built from a shoot you may use.

The protocol asks for poor footage, corrupt assets and repeated clips next
to the clean shoot. None of that needs new footage: each case is the shoot
itself with one thing wrong, made here so it is legal to use wherever the
shoot is.

  corrupt   the shoot + a cut-off clip, an empty file and text named .mov
  repeated  the shoot + byte-identical copies of five clips under new names
  dark      the shoot with half its clips three stops under
  few       four clips only
  slivers   the shoot with every clip cut to its first 0.8 s

python -m bench.cases --clips <shoot> --out /tmp/bench/cases [--only dark,few]
then run bench.e2e on each folder it prints.
"""
import argparse
import shutil
import subprocess
from pathlib import Path

VIDEO = {".mov", ".mp4", ".m4v"}
CASES = ("corrupt", "repeated", "dark", "few", "slivers")


def _clips(src: Path) -> list[Path]:
    return sorted(p for p in src.iterdir() if p.suffix.lower() in VIDEO)


def _link(clips, dst: Path) -> None:
    for p in clips:
        q = dst / p.name
        if not q.exists():
            try:
                q.hardlink_to(p)
            except OSError:
                shutil.copy2(p, q)


def _ff(*args) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def build(name: str, src: Path, dst: Path) -> Path:
    clips = _clips(src)
    d = dst / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    if name == "corrupt":
        _link(clips, d)
        whole = clips[len(clips) // 2].read_bytes()
        (d / "cut_off.mov").write_bytes(whole[: len(whole) // 3])
        (d / "empty.mov").write_bytes(b"")
        (d / "not_a_video.mov").write_text("this is not a video\n")
    elif name == "repeated":
        _link(clips, d)
        for i, p in enumerate(clips[:: max(1, len(clips) // 5)][:5]):
            shutil.copy2(p, d / f"copy_{i}{p.suffix}")
    elif name == "dark":
        for i, p in enumerate(clips):
            if i % 2:
                _link([p], d)
            else:   # three stops under, as a night street without a light
                _ff("-i", str(p), "-vf", "scale=-2:720,eq=brightness=-0.25:gamma=0.6",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy",
                    "-map_metadata", "0", str(d / (p.stem + ".mov")))
    elif name == "few":
        _link(clips[:: max(1, len(clips) // 4)][:4], d)
    elif name == "slivers":
        for p in clips:
            _ff("-i", str(p), "-t", "0.8", "-c", "copy", "-map_metadata", "0", str(d / p.name))
    else:
        raise SystemExit(f"no case {name}")
    return d


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default=",".join(CASES))
    a = ap.parse_args()
    for name in a.only.split(","):
        print(build(name.strip(), Path(a.clips), Path(a.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
