"""The film's sound, measured: hits, pulse, level, silence, and where it changes.

An edit like the ones studied here is cut to its sound as much as to its
pictures, so the sound is read on its own clock first and the cuts are
laid against it afterwards (pairs.py, rhythm.py).

What is measured, all from one mono track at read.SR:

  onsets    moments energy appears (spectral flux), in three bands -- low
            (kick, a door thud), mid, high (hats, clicks) -- with a strength
  beats     a tempo and a beat for every pulse, followed through the film
            by dynamic programming so a drifting or re-entering tempo is
            still tracked; each beat carries how well the sound around it
            supports it, because a beat grid laid over an ambience is a
            guess and has to say so
  level     loudness over time, silences, sudden steps
  changes   moments the sound world changes (the timbre, not the level)
  pulse     how regular the hits are in each few seconds, music or not:
            a train over rail joints has a pulse too
  tonal     how much of the sound is pitched: low for noise, hits and
            ambience, high for music with held notes

Nothing here listens. "Music" as a word comes only from Apple's on-device
classifier (hear.py), and is kept apart as its own kind of evidence.
Every limit is a prior.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

HOP_S = 0.01
WIN = 1024
BANDS = {"low": (30, 200), "mid": (200, 4000), "high": (4000, 11000)}
ONSET_GAP_S = 0.05
BPM_RANGE = (70.0, 180.0)
TIGHT = 100.0            # the beat tracker's stiffness: how hard it holds its tempo
BEAT_NEAR_S = 0.05       # an onset this close to a beat supports it
SILENT_DB = -55.0
QUIET_BELOW = 30.0       # dB under the film's loud level that counts as near-silence
STEP_DB = 10.0           # a level change this large within STEP_S is a hard change
STEP_S = 0.12
CHANGE_S = 3.0           # the sound world is compared this far either side
PULSE_WIN_S = 4.0


@dataclass
class Sound:
    sr: int
    hop_s: float
    level: np.ndarray            # dB per hop
    flux: np.ndarray             # onset envelope, all bands
    band: dict                   # name -> onset envelope
    tonal: np.ndarray            # 0..1 per hop
    onsets: list[dict] = field(default_factory=list)      # {t, strength, band}
    bpm: float | None = None
    beats: np.ndarray = field(default_factory=lambda: np.zeros(0))
    beat_support: np.ndarray = field(default_factory=lambda: np.zeros(0))   # 0..1 per beat
    tempo_curve: list[dict] = field(default_factory=list)  # {t, bpm, clarity}
    silences: list[dict] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    changes: list[dict] = field(default_factory=list)
    pulse: list[dict] = field(default_factory=list)        # {t, clarity, bpm, tonal}
    loud_db: float = 0.0

    def t(self, hop: int) -> float:
        return hop * self.hop_s + WIN / self.sr / 2     # a hop is labelled by its window's centre


def _stft(x: np.ndarray, hop: int) -> np.ndarray:
    if len(x) < WIN:
        x = np.pad(x, (0, WIN - len(x)))
    n = 1 + (len(x) - WIN) // hop
    win = np.hanning(WIN).astype(np.float32)
    out = np.zeros((n, WIN // 2 + 1), dtype=np.float32)
    for a in range(0, n, 4096):
        idx = np.arange(WIN)[None, :] + hop * np.arange(a, min(a + 4096, n))[:, None]
        out[a:a + len(idx)] = np.abs(np.fft.rfft(x[idx] * win, axis=1))
    return out


def _peaks(env: np.ndarray, hop_s: float, k: float = 1.5) -> np.ndarray:
    """Indices of local peaks standing above the level around them."""
    if len(env) < 5:
        return np.zeros(0, dtype=int)
    w = int(0.5 / hop_s)
    pad = np.pad(env, w, mode="edge")
    c = np.cumsum(np.concatenate([[0.0], pad]))
    local = (c[2 * w + 1:] - c[:-2 * w - 1]) / (2 * w + 1)
    thr = local * k + 0.05 * float(np.percentile(env, 99) + 1e-9)
    gap = max(int(ONSET_GAP_S / hop_s), 1)
    out = []
    last = -gap
    for i in range(1, len(env) - 1):
        if env[i] > thr[i] and env[i] >= env[i - 1] and env[i] > env[i + 1]:
            if i - last >= gap:
                out.append(i); last = i
            elif env[i] > env[out[-1]]:
                out[-1] = i; last = i
    return np.array(out, dtype=int)


def _tempo(env: np.ndarray, hop_s: float) -> tuple[float | None, float]:
    """(bpm, clarity 0..1) of an onset envelope by comb-filtered autocorrelation."""
    e = env - env.mean()
    if e.std() < 1e-9 or len(e) < int(2 / hop_s):
        return None, 0.0
    e = e / e.std()
    f = np.fft.rfft(e, 2 * len(e))
    ac = np.fft.irfft(f * np.conj(f))[: len(e)]
    ac /= ac[0] + 1e-9
    lo = int(round(60 / BPM_RANGE[1] / hop_s)); hi = int(round(60 / BPM_RANGE[0] / hop_s))
    lags = np.arange(lo, min(hi, len(ac) // 4) + 1)
    if len(lags) < 3:
        return None, 0.0
    comb = np.array([np.mean([ac[k * L] for k in range(1, 5) if k * L < len(ac)]) for L in lags])
    b = int(np.argmax(comb))
    L = float(lags[b])
    if 0 < b < len(lags) - 1:
        y0, y1, y2 = comb[b - 1], comb[b], comb[b + 1]
        den = y0 - 2 * y1 + y2
        if abs(den) > 1e-12:
            L += 0.5 * (y0 - y2) / den
    return 60.0 / (L * hop_s), float(max(comb[b], 0.0))


def _track(env: np.ndarray, period: float) -> np.ndarray:
    """Beat positions (hops) by dynamic programming (Ellis 2007): each beat
    wants to sit on a hit and one period after the beat before it."""
    n = len(env)
    e = env / (env.std() + 1e-9)
    score = e.copy()
    back = np.full(n, -1, dtype=int)
    lo, hi = int(round(period / 2)), int(round(period * 2))
    offs = np.arange(lo, hi + 1)
    pen = -TIGHT * (np.log(offs / period) ** 2)
    for t in range(lo, n):
        prev = t - offs
        ok = prev >= 0
        if not ok.any():
            continue
        cand = score[prev[ok]] + pen[ok]
        j = int(np.argmax(cand))
        score[t] = e[t] + cand[j]
        back[t] = prev[ok][j]
    tail = int(np.argmax(score[max(0, n - hi):])) + max(0, n - hi)
    beats = [tail]
    while back[beats[-1]] >= 0:
        beats.append(back[beats[-1]])
    return np.array(beats[::-1], dtype=int)


def measure(audio: np.ndarray, sr: int) -> Sound | None:
    if audio.size < sr:
        return None
    hop = int(round(sr * HOP_S))
    # the step in seconds is what the hop really is in samples: 220 samples at
    # 22.05 kHz is 9.977 ms, and calling it 10 ms puts a hit half a second late
    # by the end of a four-minute film
    hs = hop / sr
    mag = _stft(audio, hop)
    n = len(mag)
    freqs = np.fft.rfftfreq(WIN, 1 / sr)
    # level
    m = (len(audio) - WIN) // hop + 1
    idx = np.arange(m) * hop
    c2 = np.cumsum(np.concatenate([[0.0], audio.astype(np.float64) ** 2]))
    rms = np.sqrt((c2[idx + WIN] - c2[idx]) / WIN) + 1e-9
    level = (20 * np.log10(rms)).astype(np.float32)[:n]
    # onset envelopes on a compressed spectrum, so a quiet hit still counts
    comp = np.log1p(100.0 * mag)
    d = np.maximum(np.diff(comp, axis=0), 0.0)
    flux = np.concatenate([[0.0], d.sum(axis=1)]).astype(np.float32)
    band = {}
    for name, (a, b) in BANDS.items():
        sel = (freqs >= a) & (freqs < b)
        band[name] = np.concatenate([[0.0], d[:, sel].sum(axis=1)]).astype(np.float32)
    # tonal: how peaky the spectrum is (1 - flatness) over the mid range
    sel = (freqs >= 150) & (freqs < 5000)
    p = mag[:, sel] ** 2 + 1e-10
    flat = np.exp(np.log(p).mean(axis=1)) / p.mean(axis=1)
    tonal = (1.0 - flat).astype(np.float32)

    s = Sound(sr, hs, level, flux, band, tonal)
    s.loud_db = float(np.percentile(level, 95))
    quiet_at = max(SILENT_DB, s.loud_db - QUIET_BELOW)

    # onsets, labelled by the band that carries most of the hit
    for i in _peaks(flux, hs):
        share = {k: float(v[i]) for k, v in band.items()}
        top = max(share, key=share.get)
        s.onsets.append({"t": round(s.t(i), 3), "strength": round(float(flux[i]), 2), "band": top})

    # tempo and beats
    bpm, clarity = _tempo(flux, hs)
    if bpm:
        s.bpm = round(bpm, 2)
        b = _track(flux, 60.0 / bpm / hs)
        s.beats = np.array([s.t(int(i)) for i in b])
        on_t = np.array([o["t"] for o in s.onsets]) if s.onsets else np.zeros(0)
        sup = np.zeros(len(b))
        if len(on_t):
            near = np.abs(s.beats[:, None] - on_t[None, :]).min(axis=1) <= BEAT_NEAR_S
            # support is judged over a bar or two, not one beat
            k = 8
            padn = np.pad(near.astype(float), k // 2, mode="edge")
            sup = np.convolve(padn, np.ones(k) / k, mode="valid")[: len(b)]
        s.beat_support = sup

    # pulse and tempo through the film
    w = int(PULSE_WIN_S / hs)
    for a in range(0, max(n - w, 1), w // 2):
        seg = flux[a:a + w]
        tb, tc = _tempo(seg, hs)
        row = {"t": round(s.t(a + w // 2), 2), "clarity": round(tc, 3),
               "bpm": round(tb, 1) if tb else None,
               "tonal": round(float(np.median(tonal[a:a + w])), 3),
               "level": round(float(np.median(level[a:a + w])), 1)}
        s.pulse.append(row)
        s.tempo_curve.append({"t": row["t"], "bpm": row["bpm"], "clarity": row["clarity"]})

    # silences
    q = level < quiet_at
    i = 0
    while i < n:
        if q[i]:
            j = i
            while j < n and q[j]:
                j += 1
            if (j - i) * hs >= 0.25:
                s.silences.append({"t": round(s.t(i), 2), "end": round(s.t(j), 2),
                                   "level": round(float(level[i:j].mean()), 1)})
            i = j
        else:
            i += 1

    # hard level steps
    k = int(STEP_S / hs)
    sm = np.convolve(level, np.ones(k) / k, mode="same")
    stepv = np.zeros(n)
    stepv[k:-k] = sm[2 * k:] - sm[:-2 * k]
    for i in _peaks(np.abs(stepv).astype(np.float32), hs, k=3.0):
        if abs(stepv[i]) >= STEP_DB:
            s.steps.append({"t": round(s.t(i), 2), "db": round(float(stepv[i]), 1)})

    # changes of the sound world: coarse band spectrum either side
    edges = np.geomspace(60, sr / 2 - 1, 25)
    coarse = np.stack([comp[:, (freqs >= a) & (freqs < b)].mean(axis=1) for a, b in zip(edges[:-1], edges[1:])
                       if ((freqs >= a) & (freqs < b)).any()], axis=1)
    cw = int(CHANGE_S / hs)
    cc = np.cumsum(np.concatenate([np.zeros((1, coarse.shape[1])), coarse]), axis=0)
    nov = np.zeros(n, dtype=np.float32)
    if n > 2 * cw + 1:
        before = (cc[cw:n - cw] - cc[:n - 2 * cw]) / cw
        after = (cc[2 * cw:n] - cc[cw:n - cw]) / cw
        num = (before * after).sum(axis=1)
        den = np.linalg.norm(before, axis=1) * np.linalg.norm(after, axis=1) + 1e-9
        shape = 1.0 - num / den
        loud = np.abs(after.mean(axis=1) - before.mean(axis=1))
        nov[cw:n - cw] = shape / (np.percentile(shape, 99) + 1e-9) + loud / (np.percentile(loud, 99) + 1e-9)
    for i in _peaks(nov, hs, k=1.6):
        if nov[i] >= 0.8:
            s.changes.append({"t": round(s.t(i), 2), "size": round(float(nov[i]), 2)})
    return s


def nearest(times: np.ndarray, t: float) -> tuple[float | None, int | None]:
    """Signed offset from t to the nearest of times (positive = that moment
    is after t), and its index."""
    if len(times) == 0:
        return None, None
    i = int(np.argmin(np.abs(times - t)))
    return float(times[i] - t), i
