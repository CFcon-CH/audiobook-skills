#!/usr/bin/env python3
"""Find paragraphs that are much louder, quieter, faster or slower than the rest.

Needs numpy. Reads 16-bit PCM WAVs named <id>.wav, all from one narrator. Pauses are left out of
both measurements. The level is an average of the speech, not LUFS.
"""
import argparse
import json
import os
import re
import sys
import wave

import numpy as np

FRAME = 0.02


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
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
        return x[::w.getnchannels()], w.getframerate()


def measure(x, sr):
    """Level of the speech in dB and its length in seconds without pauses."""
    n = int(FRAME * sr)
    k = len(x) // n
    if not k:
        return None, 0.0
    power = (x[:k * n].reshape(k, n) ** 2).mean(1)
    loud = np.percentile(power, 95)
    if loud < 1e-9:
        return None, 0.0
    speech = power > loud * 10 ** -3
    # gaps up to 0.2 s belong to the words
    gap = int(0.2 / FRAME)
    spoken, last = 0, None
    for i in np.nonzero(speech)[0]:
        spoken += 1 if last is None or i - last > gap else i - last
        last = i
    return 10 * np.log10(power[power > loud * 0.01].mean()), spoken * FRAME


def compare(rows, level_limit, pace_limit):
    """rows: id, level in dB, seconds of speech, letters or None. Returns the medians and findings."""
    levels = [r[1] for r in rows if r[1] is not None and r[2] >= 1.5]
    # short paragraphs have no reliable pace
    paces = {r[0]: r[3] / r[2] for r in rows if r[3] and r[3] >= 60 and r[2] >= 1.5}
    level = float(np.median(levels)) if levels else None
    pace = float(np.median(list(paces.values()))) if paces else None
    found = []
    for name, db, seconds, _ in rows:
        if db is None:
            found.append((name, "silent", "no speech found"))
            continue
        if seconds >= 1.5 and abs(db - level) > level_limit:
            found.append((name, "louder" if db > level else "quieter", f"{db - level:+.1f} dB from the median"))
        if name in paces and abs(paces[name] / pace - 1) * 100 > pace_limit:
            found.append((name, "faster" if paces[name] > pace else "slower",
                          f"{(paces[name] / pace - 1) * 100:+.0f} % from the median"))
    return level, pace, found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--script", help="reading script (JSON), needed for the pace")
    ap.add_argument("--level", type=float, default=2.0, help="dB away from the median, lower finds more")
    ap.add_argument("--pace", type=float, default=12.0, help="percent away from the median, lower finds more")
    a = ap.parse_args()
    letters = {}
    if a.script:
        with open(safe_path(a.script), encoding="utf-8-sig") as f:
            letters = {str(p["id"]): len(re.findall(r"\w", p["text"])) for p in json.load(f)["paragraphs"]}
    rows, failed = [], 0
    for path in a.files:
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            level, seconds = measure(*read(safe_path(path)))
        except (ValueError, wave.Error, EOFError, OSError) as e:
            print(f"{path}: cannot be read ({e})")
            failed += 1
            continue
        if a.script and name not in letters:
            print(f"{path}: no paragraph {name} in the script, pace not checked")
        rows.append((name, level, seconds, letters.get(name)))
    if len(rows) < 5:
        print("note: fewer than 5 files, so the median says little")
    level, pace, found = compare(rows, a.level, a.pace)
    for name, kind, detail in found:
        print(f"{name}  {kind}: {detail}")
    print(f"{len(rows)} files checked, {len(found)} findings, median level "
          + (f"{level:.1f} dB" if level is not None else "unknown")
          + (f", median pace {pace:.1f} letters per second of speech" if pace else ", pace not checked"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
