#!/usr/bin/env python3
"""Put a newly recorded sentence into a finished voice track without moving anything else.

Needs numpy. Both files must be 16-bit WAV with the same sample rate and channels.
Give start and end inside the silences around the old sentence.
"""
import argparse
import os
import sys
import wave

import numpy as np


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
            sys.exit(f"{path} is not a 16-bit WAV")
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()), w.getframerate()


def loudness(x):
    """Level of the voiced part in dB, so that pauses don't count."""
    n = 1024
    k = len(x) // n
    if not k:
        return float("-inf")
    rms = np.sqrt((x[:k * n].astype(float).reshape(k, -1) ** 2).mean(1))
    return 20 * np.log10(rms[rms >= rms.max() * 0.1].mean() + 1e-9)


def trim(x, rate, keep=0.05):
    """Remove silence at both ends, but keep a little air."""
    level = np.abs(x).max(1)
    on = np.nonzero(level > max(level.max() * 0.01, 1))[0]
    if not len(on):
        sys.exit("The new recording is silent.")
    k = int(keep * rate)
    return x[max(0, on[0] - k):on[-1] + k]


def replace(old, new, a, b, rate, match=True):
    """Return a copy of old with new placed in [a, b). Length and everything outside stay the same."""
    new = trim(new, rate).astype(float)
    if len(new) > b - a:
        sys.exit(f"The new sentence is {(len(new) - (b - a)) / rate:.2f} s too long for its slot. "
                 "Include more of the pause around it, or record it a little quicker.")
    if match:
        gain = 10 ** ((loudness(old[a:b]) - loudness(new)) / 20)
        new *= min(gain, 32000 / np.abs(new).max())
    f = min(int(0.01 * rate), len(new) // 2)
    ramp = np.linspace(0, 1, f)[:, None]
    new[:f] *= ramp
    new[-f:] *= ramp[::-1]
    slot = np.zeros((b - a, old.shape[1]))
    # keep the first word where the old one began, so the rest of the pause stays behind the sentence
    level = np.abs(old[a:b]).max(1)
    begin = int(np.argmax(level > max(level.max() * 0.01, 1))) - int(0.05 * rate)
    at = min(max(0, begin), len(slot) - len(new))
    slot[at:at + len(new)] = new
    out = old.copy()
    out[a:b] = np.round(slot).astype("<i2")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("track", help="the finished voice track or paragraph")
    ap.add_argument("sentence", help="the new recording, one whole sentence")
    ap.add_argument("--start", type=float, required=True, help="seconds")
    ap.add_argument("--end", type=float, required=True, help="seconds")
    ap.add_argument("--out", required=True, help="a new file, the old one is kept")
    ap.add_argument("--keep-level", action="store_true", help="don't match the loudness of the old sentence")
    a = ap.parse_args()
    a.track, a.sentence, a.out = safe_path(a.track), safe_path(a.sentence), safe_path(a.out)
    if a.out in (a.track, a.sentence):
        sys.exit("Choose a new name for the result, so that the old version stays.")
    old, rate = read(a.track)
    new, rate2 = read(a.sentence)
    if rate != rate2 or old.shape[1] != new.shape[1]:
        sys.exit("Sample rate or channels differ. Convert the new sentence first.")
    i, j = int(a.start * rate), int(a.end * rate)
    if not 0 <= i < j <= len(old):
        sys.exit("Start and end must lie inside the track.")
    peak = np.abs(old[i:j].astype(int)).max()
    for name, k in (("start", i), ("end", j)):
        edge = np.abs(old[max(0, k - rate // 100):k + rate // 100].astype(int))
        if len(edge) and edge.max() > peak * 0.03:
            sys.exit(f"The {name} point is not in a silence. Move it into the pause, or a word gets cut.")
    result = replace(old, new, i, j, rate, not a.keep_level)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(old.shape[1])
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(result.tobytes())
    check, _ = read(a.out)
    if len(check) != len(old) or (check[:i] != old[:i]).any() or (check[j:] != old[j:]).any():
        sys.exit("Check failed: something outside the passage changed.")
    print(f"{a.out}: {a.start:.2f} to {a.end:.2f} s replaced, length unchanged, everything outside identical")


if __name__ == "__main__":
    main()
