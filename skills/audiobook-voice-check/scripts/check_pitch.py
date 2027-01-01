#!/usr/bin/env python3
"""Find sentence endings that rise and passages that sit far from the narrator's usual pitch.

Needs numpy and praat-parselmouth. Splits each recording at its pauses. The results are hints for the ear.
"""
import argparse
import json
import os
import sys

import numpy as np


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def stretches(level, step, pause):
    """Split at silences of at least `pause` seconds. Returns (start, end) in frames."""
    on = np.nonzero(level > level.max() - 35)[0]
    if not len(on):
        return []
    cuts = np.nonzero(np.diff(on) * step >= pause)[0]
    starts = np.concatenate([[on[0]], on[cuts + 1]])
    ends = np.concatenate([on[cuts], [on[-1]]])
    return list(zip(starts, ends + 1))


def semitones(a, b):
    return 12 * np.log2(a / b)


def analyse(level, pitch, step, pause):
    """One entry per stretch: start, end, median pitch, pitch at the end, lowest pitch just before the end."""
    out = []
    for a, b in stretches(level, step, pause):
        voiced = pitch[a:b][pitch[a:b] > 0]
        if len(voiced) * step >= 0.35:
            last = voiced[-int(0.06 / step):]
            before = voiced[-int(0.35 / step):]
            out.append((a * step, b * step, float(np.median(voiced)), float(np.median(last)),
                        float(np.percentile(before, 15))))
    return out


def track(path, step=0.01):
    """Level in dB and pitch in Hz, every 10 ms. Pitch is 0 where there is no voice."""
    import parselmouth
    sound = parselmouth.Sound(path)
    times = np.arange(0, sound.duration, step)
    intensity = sound.to_intensity(100, step)
    level = np.array([intensity.get_value(t) for t in times])
    level[np.isnan(level)] = -100
    f0 = sound.to_pitch(step, 60, 450)
    pitch = np.array([f0.get_value_at_time(t) for t in times])
    pitch[np.isnan(pitch)] = 0
    return level, pitch


def measure(path, pause):
    return analyse(*track(path), 0.01, pause)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="paragraph WAVs named <id>.wav, one narrator")
    ap.add_argument("--script", help="reading script: endings of paragraphs that hold a question are marked")
    ap.add_argument("--rise", type=float, default=1.0, help="semitones the voice climbs in the last 0.35 s")
    ap.add_argument("--fall", type=float, default=2.0, help="an end this far below the median counts as closed")
    ap.add_argument("--jump", type=float, default=4.0, help="semitones away from the narrator's median")
    ap.add_argument("--pause", type=float, default=0.55, help="silence that ends a sentence, in seconds")
    a = ap.parse_args()
    questions = set()
    if a.script:
        with open(safe_path(a.script), encoding="utf-8-sig") as f:
            questions = {str(p["id"]) for p in json.load(f)["paragraphs"] if "?" in p["text"]}
    data = {f: measure(safe_path(f), a.pause) for f in a.files}
    every = [x for v in data.values() for x in v]
    if not every:
        sys.exit("No voiced speech found.")
    usual = float(np.average([x[2] for x in every], weights=[x[1] - x[0] for x in every]))
    print(f"Usual pitch {usual:.0f} Hz")
    found = 0
    clock = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"
    for name, parts in data.items():
        asks = os.path.splitext(os.path.basename(name))[0] in questions
        for start, end, middle, tail, low in parts:
            rise, off = semitones(tail, low), semitones(middle, usual)
            if rise > a.rise and semitones(tail, middle) > -a.fall:
                found += 1
                print(f"{name}  {clock(end)}  rising end: climbs {rise:.1f} semitones"
                      + (" (paragraph holds a question)" if asks else ""))
            if abs(off) > a.jump:
                found += 1
                print(f"{name}  {clock(start)}  pitch jump: {middle:.0f} Hz, {off:+.1f} semitones")
    print(f"{len(data)} files, {len(every)} stretches, {found} hints")
    return 0


if __name__ == "__main__":
    sys.exit(main())
