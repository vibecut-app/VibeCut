"""The pretrained eye: a public image model reads every shot into numbers.

sarah, 2026-12-03: our own network "wouldn't be good enough on a small
sample size". So the picture is read by a model already trained on
millions of images, and only the small judge on top (taste/net.py) learns
from our pairs. The eye is Google's SigLIP 2 (base, patch 16, 224 px;
Apache-2.0; https://huggingface.co/google/siglip2-base-patch16-224, about
375 MB, downloaded once into the Hugging Face cache). It never scores
anything itself: each shot becomes a list of 768 numbers that say what the
picture is like, and the judge learns which of those matter for a cut.

It runs where the video is: on sarah's Mac while the collector has a vlog
downloaded (PyTorch + transformers, Apple's GPU through "mps" when there is
one). For each shot of a description, FRAMES stills spread over the shot
are read from one decode of the video at READ_FPS, squeezed to 224 x 224,
passed through the image tower, normalised and averaged:

    taste/eyes/<id>.npz   vec: (shots, 768) float16, the model's name

Numbers only: no frame, word or sound is kept, and the video is deleted by
the collector as before.

    python -m taste.eye check            # is the eye installed here?
    python -m taste.eye read <video> <desc.json>
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
EYES = HERE / "eyes"
MODEL = "google/siglip2-base-patch16-224"
SIZE = 224
FRAMES = 3             # stills per shot, at 1/4, 1/2 and 3/4 of it [prior]
READ_FPS = 4.0         # the video is decoded once at this rate; a still is the frame nearest its moment
BATCH = 32
VERSION = 1


def missing() -> str | None:
    """Why the eye can't run here, or None when it can."""
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
    except ImportError as e:
        return f"{e.name} isn't installed (.venv/bin/pip install torch transformers)"
    return None


class Eye:
    """SigLIP 2's image tower, loaded on first use."""

    def __init__(self, name: str = MODEL):
        self.name = name
        self._model = self._proc = self._torch = None
        self.device = "cpu"

    def _load(self):
        if self._model is not None:
            return
        import torch
        from transformers import AutoImageProcessor, AutoModel
        self._torch = torch
        self.device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
        self._proc = AutoImageProcessor.from_pretrained(self.name)
        self._model = AutoModel.from_pretrained(self.name).eval().to(self.device)

    def embed(self, frames: np.ndarray) -> np.ndarray:
        """(N, H, W, 3) uint8 -> (N, D) float32, each row of length one."""
        self._load()
        torch = self._torch
        out = []
        for k in range(0, len(frames), BATCH):
            batch = [f for f in frames[k:k + BATCH]]
            inp = self._proc(images=batch, return_tensors="pt").to(self.device)
            with torch.no_grad():
                v = self._model.get_image_features(**inp)
            v = torch.nn.functional.normalize(v.float(), dim=-1)
            out.append(v.cpu().numpy())
        return np.vstack(out) if out else np.zeros((0, 0), np.float32)


def moments(desc: dict, n: int = FRAMES) -> list[list[float]]:
    """For each shot, the moments its stills are taken at (seconds)."""
    out = []
    for s in desc.get("shots") or []:
        t, d = float(s.get("t") or 0.0), max(float(s.get("d") or 0.0), 1e-3)
        out.append([t + d * (k + 1) / (n + 1) for k in range(n)])
    return out


def decode(path: str, limit_s: float | None, fps: float = READ_FPS, size: int = SIZE) -> np.ndarray:
    """The video at `fps`, squeezed to size x size RGB, in one ffmpeg pass."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    cmd += ["-i", str(path)]
    if limit_s:
        cmd += ["-t", f"{float(limit_s):.3f}"]
    cmd += ["-vf", f"fps={fps},scale={size}:{size}:flags=bilinear", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (size * size * 3)
    return np.frombuffer(raw[:n * size * size * 3], np.uint8).reshape(n, size, size, 3)


def read(frames: np.ndarray, desc: dict, eye: Eye, fps: float = READ_FPS) -> np.ndarray:
    """Each shot's mean picture vector, (shots, D) float32."""
    want = moments(desc)
    if not want or not len(frames):
        return np.zeros((len(want), 0), np.float32)
    idx = sorted({min(len(frames) - 1, max(0, int(round(t * fps)))) for ts in want for t in ts})
    pos = {i: k for k, i in enumerate(idx)}
    vec = eye.embed(frames[idx])
    out = np.zeros((len(want), vec.shape[1]), np.float32)
    for s, ts in enumerate(want):
        rows = [pos[min(len(frames) - 1, max(0, int(round(t * fps))))] for t in ts]
        m = vec[rows].mean(0)
        out[s] = m / max(float(np.linalg.norm(m)), 1e-9)
    return out


def read_video(path: str, desc: dict, eye: Eye, limit_s: float | None = None) -> np.ndarray:
    return read(decode(path, limit_s), desc, eye)


def save(vid: str, vec: np.ndarray, name: str = MODEL, folder: Path = EYES) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{vid}.npz"
    tmp = folder / f"{vid}.tmp.npz"
    np.savez_compressed(tmp, vec=vec.astype(np.float16), model=np.array(name), version=np.array(VERSION))
    tmp.replace(p)
    return p


def load(vid: str, folder: Path = EYES, name: str = MODEL) -> np.ndarray | None:
    """A video's shot vectors, or None (none read, or read by another eye)."""
    p = Path(folder) / f"{vid}.npz"
    try:
        z = np.load(p, allow_pickle=False)
        if str(z["model"]) != name:
            return None
        return z["vec"].astype(np.float32)
    except (OSError, KeyError, ValueError):
        return None


def have(vid: str, folder: Path = EYES) -> bool:
    return (Path(folder) / f"{vid}.npz").exists()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m taste.eye")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    r = sub.add_parser("read")
    r.add_argument("video")
    r.add_argument("desc")
    r.add_argument("--limit", type=float)
    a = ap.parse_args(argv)
    why = missing()
    if a.cmd == "check":
        if why:
            print(f"The eye can't run here: {why}.")
            return 1
        e = Eye()
        v = e.embed(np.zeros((1, SIZE, SIZE, 3), np.uint8))
        print(f"The eye works: {MODEL} on {e.device}, {v.shape[1]} numbers a shot.")
        return 0
    if why:
        print(why)
        return 1
    desc = json.loads(Path(a.desc).read_text())
    vec = read_video(a.video, desc, Eye(), a.limit)
    print(f"{len(vec)} shots read, {vec.shape[1] if vec.ndim == 2 else 0} numbers each")
    if desc.get("id"):
        print(save(desc["id"], vec))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
