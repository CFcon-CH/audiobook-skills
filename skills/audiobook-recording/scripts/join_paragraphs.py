#!/usr/bin/env python3
"""Join paragraph WAVs with their pauses and write a timeline. Standard library only."""
import argparse
import csv
import json
import os
import sys

import wav


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def new_file(path, overwrite):
    """Path for a result. A file that is already there stops the script, unless the user said otherwise."""
    full = safe_path(path)
    if os.path.exists(full) and not overwrite:
        sys.exit(f"{path} exists already and was not changed. Choose a new name, or add --overwrite.")
    return full


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script", help="reading script (JSON)")
    ap.add_argument("--audio", required=True, help="folder with <id>.wav files")
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeline", help="CSV with start and length of every paragraph")
    ap.add_argument("--pause", type=float, default=1.8, help="seconds, if a paragraph has no pause_after")
    ap.add_argument("--lead-in", type=float, default=0.3, help="silence at the start in seconds")
    ap.add_argument("--overwrite", action="store_true", help="replace results that exist already")
    a = ap.parse_args()
    with open(safe_path(a.script), encoding="utf-8-sig") as f:
        paragraphs = json.load(f)["paragraphs"]
    folder = safe_path(a.audio)
    files = [safe_path(f"{p['id']}.wav", folder) for p in paragraphs]
    missing = [f for f in files if not os.path.exists(f)]
    if missing:
        sys.exit("Missing recordings: " + ", ".join(missing))
    out, timeline = new_file(a.out, a.overwrite), new_file(a.timeline, a.overwrite) if a.timeline else None
    if out in files or timeline in files or timeline == out or safe_path(a.script) in (out, timeline):
        sys.exit("--out and --timeline must be files of their own, not a recording or the script.")
    try:
        sounds = [wav.layout(f) for f in files]
    except ValueError as e:
        sys.exit(str(e))
    first = sounds[0]
    for name, s in zip(files, sounds):
        if s[:4] != first[:4]:
            sys.exit(f"{name} has a different format than {files[0]}. Convert it first.")
    rate, frame = first.rate, first.channels * first.bits // 8
    gaps = [p.get("pause_after", a.pause) for p in paragraphs[:-1]] + [0]
    rows, pos = [], int(a.lead_in * rate)
    total = pos + sum(s.size // frame + int(g * rate) for s, g in zip(sounds, gaps))
    with open(out, "wb") as f:
        f.write(wav.header(first, total * frame))
        f.write(bytes(pos * frame))
        for p, name, s, gap in zip(paragraphs, files, sounds, gaps):
            n = s.size // frame
            with open(name, "rb") as w:
                w.seek(s.start)
                f.write(w.read(s.size))
            kind = p["parts"][0]["type"] if p.get("parts") else "narration"
            rows.append([p["id"], kind, round(pos / rate, 3), round(n / rate, 3), gap, p["text"][:60]])
            f.write(bytes(int(gap * rate) * frame))
            pos += n + int(gap * rate)
        f.write(bytes(total * frame % 2))
    if timeline:
        with open(timeline, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["id", "type", "start_s", "length_s", "pause_after_s", "text"])
            w.writerows(rows)
    print(f"{len(files)} paragraphs, {int(pos / rate // 60)}:{pos / rate % 60:04.1f} min written to {a.out}")


if __name__ == "__main__":
    main()
