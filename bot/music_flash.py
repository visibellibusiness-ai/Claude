"""Musica del Reel "risposta lampo": pianoforte caldo e marimba in Do maggiore, sintetizzati con numpy
(originali, nessun brano di terzi). Direzione A scelta da Andrea il 2/12/2026 su tre proposte
(le altre due, chitarra e pizzicato elettronico, sono scartate).

La musica segue il video: tre momenti cadono su un accento, e il tempo dei battiti si adatta alla durata
della risposta di ogni post:
  t1  entra la risposta (accordo di Do pieno, campanella)
  t2  entra il dettaglio (accordo di Fa, più pieno)
  tr  la macchina torna indietro e riparte la domanda (accordo di Do che si spegne)
Prima di t1 c'è una breve introduzione che sale piano; la fine si chiude con una dissolvenza di 1 s.
Progressione: Do, La minore, Fa, Sol | Fa, Sol, La minore, Sol | Do. Terza di ogni accordo verificata
sullo spettro il 2/12/2026 (un errore di Do minore al posto di Do maggiore è stato trovato e corretto quel giorno).
Volume -16 LUFS misurato con ffmpeg, picco reale sotto -1,3 dBFS, tutto sopra 75 Hz.
"""

from __future__ import annotations

import re
import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy import signal

SR = 44100
SEED = 11
_rng = np.random.default_rng(SEED)


def mf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def fold(m, lo, hi):
    while m < lo:
        m += 12
    while m > hi:
        m -= 12
    return m


class Mix:
    def __init__(self, n):
        self.L = np.zeros(n + SR * 3)
        self.R = np.zeros(n + SR * 3)

    def add(self, t, x, pan=0.0, g=1.0):
        i = int(round(t * SR))
        if i < 0:
            x = x[-i:]
            i = 0
        n = min(len(x), len(self.L) - i)
        if n <= 0:
            return
        a = np.cos((pan + 1) * np.pi / 4)
        b = np.sin((pan + 1) * np.pi / 4)
        self.L[i:i + n] += x[:n] * g * a
        self.R[i:i + n] += x[:n] * g * b


def _tail(x, ms=25):
    k = min(len(x), int(ms / 1000 * SR))
    x = x.copy()
    x[-k:] *= np.linspace(1, 0, k)
    return x


def piano(m, dur, vel):
    f = mf(m)
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    tau = 2.4 * (1.2 / (1 + f / 300)) ** 0.5 + 0.6
    for h in range(1, 10):
        fh = f * h * np.sqrt(1 + 0.0004 * h * h)
        if fh > 9000:
            break
        a = (1 / h ** 1.1) * (1.3 if h == 1 else 1) * ((0.45 + 0.55 * vel) ** ((h - 1) * 0.6))
        d = np.exp(-t / (tau / (1 + 0.55 * (h - 1))))
        for det in (-0.7, 0.7):
            y += 0.5 * a * d * np.sin(2 * np.pi * fh * 2 ** (det / 1200) * t)
    nz = _rng.standard_normal(n) * np.exp(-t / 0.004)
    nz = signal.lfilter(*signal.butter(1, 3000 / (SR / 2)), nz)
    y = (y + 0.05 * nz) * np.minimum(1, t / 0.0008)
    return _tail(y * vel * 0.28)


def marimba(m, vel, dur=0.9):
    f = mf(m)
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.42) + 0.25 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.06)
    y += 0.06 * _rng.standard_normal(n) * np.exp(-t / 0.003)
    return _tail(y * np.minimum(1, t / 0.0006) * vel * 0.30)


def bell(m, vel, dur=1.6):
    f = mf(m)
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for r, a, d in ((1, 1, 1.3), (2.76, 0.45, 0.7), (5.4, 0.22, 0.35), (8.93, 0.09, 0.2)):
        if f * r < 12000:
            y += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / d)
    return _tail(y * np.minimum(1, t / 0.0003) * vel * 0.20, 60)


def _chord_at(tl, t):
    c = tl[0][1]
    for ti, ch in tl:
        if ti <= t + 1e-9:
            c = ch
    return c


def _chord_start(tl, t):
    s = tl[0][0]
    for ti, _ in tl:
        if ti <= t + 1e-9:
            s = ti
    return s


def _reverb(mix, wet, sec=1.1):
    n = int(sec * SR)
    t = np.arange(n) / SR
    out = []
    for x in (mix.L, mix.R):
        ir = _rng.standard_normal(n) * np.exp(-t / 0.28)
        ir = signal.lfilter(*signal.butter(1, 5500 / (SR / 2)), ir)
        ir /= np.sqrt(np.sum(ir ** 2))
        out.append(signal.fftconvolve(x, ir)[:len(x)])
    mix.L += wet * out[0]
    mix.R += wet * out[1]


def build(t1: float, t2: float, tr: float, seconds: float) -> Mix:
    """La traccia (due canali) con gli accenti su t1, t2 e tr."""
    n = int(round(seconds * SR))
    m = Mix(n)
    b = (t2 - t1) / 7
    e = b / 2
    ch = {"C": (48, 4), "Am": (45, 3), "F": (53, 4), "G": (55, 4)}   # (fondamentale MIDI, terza: 4 maggiore, 3 minore)
    tl = [(0, "C"), (t1, "C"), (t1 + 2 * b, "Am"), (t1 + 4 * b, "F"), (t1 + 6 * b, "G"), (t2, "F"),
          (t2 + 2 * b, "G"), (t2 + 4 * b, "Am"), (t2 + 6 * b, "G"), (tr, "C")]

    def tones(c):
        r, th = ch[c]
        return [r, r + 7, r + 12, r + 12 + th, r + 19, r + 24]

    j = -8
    while True:
        t = t1 + j * e
        if t > seconds - 0.76:
            break
        if t >= 0.19:
            c = _chord_at(tl, max(t, t1)) if t >= t1 else "C"
            tn = tones(c)
            if t < t1 - 1e-6:
                if j in (-8, -6, -4, -3, -2, -1):
                    v = 0.16 + 0.30 * (j + 8) / 7
                    m.add(t, piano(tn[[0, 2, 3, 4, 3, 5][[-8, -6, -4, -3, -2, -1].index(j)]], 2.2, v), -0.1)
            else:
                k = int(round((t - _chord_start(tl, t)) / e))
                late = t >= tr - 1e-6
                decay = np.exp(-(t - tr) / 0.9) if late else 1.0
                if not late or decay > 0.12:
                    idx = [0, 2, 3, 5][k % 4]
                    v = (0.62 if k % 4 == 0 else 0.46) * decay
                    s2 = t >= t2 - 1e-6 and not late
                    m.add(t, piano(tn[idx], 2.4, v), 0.08 * (-1) ** k)
                    if s2:
                        m.add(t, piano(tn[idx] + 12 if idx < 4 else tn[idx], 1.6, v * 0.35), 0.2)
                    if k % 4 == 2 and not late:
                        m.add(t, marimba(fold(ch[c][0] + 31, 67, 86), 0.52 if s2 else 0.4), 0.3 if k % 8 else -0.3)
        j += 1
    for t0, c, vv in ((t1, "C", 1.0), (t2, "F", 1.15)):         # accenti
        tn = tones(c)
        for note in (tn[0], tn[1], tn[3]):
            m.add(t0, piano(note, 2.6, 0.80 * vv), -0.05)
        m.add(t0, bell(tn[0] + 36, 1.0 * vv), 0.15)
        if c == "F":
            m.add(t0, bell(tn[0] + 43, 0.6), -0.2)
            m.add(t0, marimba(tn[0] + 24, 0.8), 0.0)
    tn = tones("C")
    for note in (tn[0], tn[1], tn[3]):
        m.add(tr, piano(note, 3.0, 0.5), 0.0)
    m.add(tr, bell(tn[0] + 36, 0.35), 0.1)
    _reverb(m, 0.20)
    return m


def _write_wav(path: Path, x: np.ndarray):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _loudness(path: Path):
    """Volume (LUFS) e picco reale (dBFS) misurati da ffmpeg."""
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-nostats", "-i", str(path),
                        "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    s = r[r.rindex("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1))


def make_flash_track(path: Path, seconds: float, t1: float, t2: float, tr: float, target: float = -16.0) -> Path:
    """Scrive il wav della musica (stereo, 44,1 kHz) con volume -16 LUFS e picco sotto -1,3 dBFS."""
    global _rng
    _rng = np.random.default_rng(SEED)          # stessi suoni a ogni giro: cambiano solo i tempi
    n = int(round(seconds * SR))
    mix = build(t1, t2, tr, seconds)
    x = np.stack([mix.L[:n], mix.R[:n]], 1)
    x = signal.sosfilt(signal.butter(4, 75 / (SR / 2), "high", output="sos"), x, axis=0)
    fi = int(0.03 * SR)
    x[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = int(1.0 * SR)
    x[-fo:] *= (0.5 * (1 + np.cos(np.linspace(0, np.pi, fo))))[:, None]
    tmp = Path(str(path) + ".tmp.wav")
    for _ in range(6):
        _write_wav(tmp, x)
        i, _ = _loudness(tmp)
        x = x * 10 ** ((target - i) / 20)
        _write_wav(tmp, x)
        i2, tp2 = _loudness(tmp)
        if tp2 > -1.3:
            th = 10 ** (-4.0 / 20)
            x = np.where(np.abs(x) > th, np.sign(x) * (th + (1 - th) * np.tanh((np.abs(x) - th) / (1 - th)) * 0.6), x)
            continue
        if abs(i2 - target) < 0.05:
            break
    _write_wav(path, x)
    tmp.unlink()
    return path
