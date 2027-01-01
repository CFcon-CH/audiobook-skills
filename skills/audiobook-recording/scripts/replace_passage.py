#!/usr/bin/env python3
"""Put a newly recorded sentence into a finished voice track without moving anything else.

Needs numpy. Reads WAV with 16, 24 or 32 bit and 32-bit float. Both files need the same sample rate and
channels. The result keeps the format of the track, so nothing outside the passage is ever converted.
Give start and end inside the silences around the old sentence.
"""
import argparse
import os
import sys

import numpy as np

import wav


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def decode(data, form):
    """Samples on the scale of 16 bit, whatever the format, with everything below it kept."""
    if form.kind == wav.FLOAT:
        x = np.frombuffer(data, "<f4").astype(float) * 2 ** 15
    elif form.bits == 24:
        # three bytes become the upper three of four
        x = np.zeros((len(data) // 3, 4), "u1")
        x[:, 1:] = np.frombuffer(data, "u1").reshape(-1, 3)
        x = x.reshape(-1).view("<i4") / 2 ** 16
    else:
        x = np.frombuffer(data, f"<i{form.bits // 8}") / 2 ** (form.bits - 16)
    return x.reshape(-1, form.channels)


def encode(x, form):
    """The reverse of decode."""
    if form.kind == wav.FLOAT:
        return (x / 2 ** 15).astype("<f4").tobytes()
    top = 2 ** (form.bits - 1)
    y = np.clip(np.round(x * 2 ** (form.bits - 16)), -top, top - 1).astype("<i4")
    if form.bits == 24:
        return y.reshape(-1, 1).view("u1")[:, :3].tobytes()
    return y.astype(f"<i{form.bits // 8}").tobytes()


def read(path):
    try:
        form = wav.layout(path)
    except ValueError as e:
        sys.exit(str(e))
    with open(path, "rb") as f:
        f.seek(form.start)
        return decode(f.read(form.size), form), form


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
    out = old.astype(float)
    out[a:b] = slot
    return out


def new_file(path, overwrite):
    """Path for a result. A file that is already there stops the script, unless the user said otherwise."""
    full = safe_path(path)
    if os.path.exists(full) and not overwrite:
        sys.exit(f"{path} exists already and was not changed. Choose a new name, or add --overwrite.")
    return full


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("track", help="the finished voice track or paragraph")
    ap.add_argument("sentence", help="the new recording, one whole sentence")
    ap.add_argument("--start", type=float, required=True, help="seconds")
    ap.add_argument("--end", type=float, required=True, help="seconds")
    ap.add_argument("--out", required=True, help="a new file, the old one is kept")
    ap.add_argument("--keep-level", action="store_true", help="don't match the loudness of the old sentence")
    ap.add_argument("--overwrite", action="store_true", help="replace results that exist already")
    a = ap.parse_args()
    name = a.out
    a.track, a.sentence, a.out = safe_path(a.track), safe_path(a.sentence), safe_path(a.out)
    if a.out in (a.track, a.sentence):
        sys.exit("Choose a new name for the result, so that the old version stays.")
    new_file(name, a.overwrite)
    old, form = read(a.track)
    new, form2 = read(a.sentence)
    rate = form.rate
    if rate != form2.rate or old.shape[1] != new.shape[1]:
        sys.exit("Sample rate or channels differ. Convert the new sentence first.")
    i, j = int(a.start * rate), int(a.end * rate)
    if not 0 <= i < j <= len(old):
        sys.exit("Start and end must lie inside the track.")
    peak = np.abs(old[i:j]).max()
    for name, k in (("start", i), ("end", j)):
        edge = np.abs(old[max(0, k - rate // 100):k + rate // 100])
        if len(edge) and edge.max() > peak * 0.03:
            sys.exit(f"The {name} point is not in a silence. Move it into the pause, or a word gets cut.")
    result = replace(old, new, i, j, rate, not a.keep_level)
    # only the bytes of the passage are exchanged, so markers and other data in the file stay as well
    frame = form.channels * form.bits // 8
    start, end = form.start + i * frame, form.start + j * frame
    with open(a.track, "rb") as f:
        before = f.read()
    with open(a.out, "wb") as f:
        f.write(before[:start] + encode(result[i:j], form) + before[end:])
    with open(a.out, "rb") as f:
        after = f.read()
    if len(after) != len(before) or after[:start] != before[:start] or after[end:] != before[end:]:
        sys.exit("Check failed: something outside the passage changed.")
    print(f"{a.out}: {a.start:.2f} to {a.end:.2f} s replaced, length unchanged, everything outside identical")


if __name__ == "__main__":
    main()
