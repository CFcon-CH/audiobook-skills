#!/usr/bin/env python3
"""Find muffled sentences, clicks, clipping, dropouts and long pauses in speech WAVs.

Needs numpy and scipy. Reads 16-bit PCM WAV. The first channel is checked.
"""
import argparse
import os
import sys
import wave

import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def read(path):
    with wave.open(path) as w:
        if w.getsampwidth() != 2:
            raise ValueError("not a 16-bit WAV")
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
        return x[::w.getnchannels()], w.getframerate()


def runs(mask):
    """Start and end index of every stretch of True."""
    d = np.diff(np.concatenate([[0], mask.astype(int), [0]]))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


def muffled(x, sr, limit, window=0.6):
    n = 1024
    k = len(x) // n
    if sr < 24000 or k < 4:
        return []
    spec = np.abs(np.fft.rfft(x[:k * n].reshape(k, n) * np.hanning(n))) ** 2
    f = np.fft.rfftfreq(n, 1 / sr)
    band = lambda lo, hi: spec[:, (f >= lo) & (f < hi)].sum(1)
    total = band(90, 11000)
    active = total > np.percentile(total, 95) * 0.003
    w = max(3, int(window * sr / n))
    smooth = lambda v: np.convolve(v * active, np.ones(w), "same")
    drop = 10 * np.log10((smooth(band(6200, 7700)) + 1e-9) / (smooth(band(8600, 10500)) + 1e-9))
    enough = np.convolve(active, np.ones(w), "same") > w * 0.35
    return [(a * n / sr, "muffled", f"{(b - a) * n / sr:.1f} s, highs {drop[a:b].max():.0f} dB down")
            for a, b in runs((drop > limit) & enough)]


def clicks(x, sr, ratio, top):
    """Hard spikes that stop at once. Ordinary p, t and k are softer or fade out more slowly."""
    high = np.abs(sosfiltfilt(butter(3, 1500, "high", fs=sr, output="sos"), x))
    out = []
    for i in find_peaks(high, height=5000, distance=int(0.003 * sr))[0]:
        rms = lambda a, b: np.sqrt((high[max(0, i + int(a * sr)):max(1, i + int(b * sr))] ** 2).mean() + 1)
        before, after = rms(-0.022, -0.003), rms(0.004, 0.022)
        if high[i] > ratio * after and 5.6 < high[i] / before <= 25:
            out.append((high[i] / after, i / sr))
    # the strongest ones only, a list of hundreds helps nobody
    return [(t, "click", f"possible, {r:.0f} times louder than what follows") for r, t in sorted(out)[::-1][:top]]


def clipping(x, sr):
    return [(a / sr, "clipping", f"{b - a} samples") for a, b in runs(np.abs(x) >= 32760) if b - a >= 3]


def silences(x, sr, longest):
    out = []
    for a, b in runs(x == 0):
        t = (b - a) / sr
        inside = a > 0 and b < len(x)
        loud = inside and np.abs(x[max(0, a - 200):a]).max() > 600 and np.abs(x[b:b + 200]).max() > 600
        if loud and t > 0.003:
            out.append((a / sr, "dropout", f"{t * 1000:.0f} ms of digital silence between loud parts"))
    n = int(0.02 * sr)
    k = len(x) // n
    if k:
        level = np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1))
        for a, b in runs(level < max(level.max() * 0.01, 1)):
            if a > 0 and b < k and (b - a) * n / sr > longest:
                out.append((a * n / sr, "long pause", f"{(b - a) * n / sr:.1f} s"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--muffled-db", type=float, default=30, help="limit in dB, lower finds more")
    ap.add_argument("--click-ratio", type=float, default=25, help="lower finds more")
    ap.add_argument("--clicks", type=int, default=3, help="at most this many per file, the strongest")
    ap.add_argument("--long-pause", type=float, default=3.0, help="seconds")
    a = ap.parse_args()
    total = failed = 0
    for name in a.files:
        try:
            x, sr = read(safe_path(name))
        except (ValueError, wave.Error, EOFError, OSError) as e:
            print(f"{name}: cannot be read ({e})")
            failed += 1
            continue
        if not len(x):
            print(f"{name}: empty")
            failed += 1
            continue
        found = sorted(muffled(x, sr, a.muffled_db) + clicks(x, sr, a.click_ratio, a.clicks)
                       + clipping(x, sr) + silences(x, sr, a.long_pause))
        total += len(found)
        if sr < 24000:
            print(f"{name}: {sr} Hz is too low to test for muffled sentences")
        for t, kind, detail in found:
            print(f"{name}  {int(t // 60)}:{t % 60:05.2f}  {kind}: {detail}")
    print(f"{len(a.files) - failed} files checked, {total} findings, {failed} not readable")
    return 1 if total or failed else 0


if __name__ == "__main__":
    sys.exit(main())
