#!/usr/bin/env python3
"""Join paragraph WAVs with their pauses and write a timeline. Standard library only."""
import argparse
import csv
import json
import os
import sys
import wave


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script", help="reading script (JSON)")
    ap.add_argument("--audio", required=True, help="folder with <id>.wav files")
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeline", help="CSV with start and length of every paragraph")
    ap.add_argument("--pause", type=float, default=1.8, help="seconds, if a paragraph has no pause_after")
    ap.add_argument("--lead-in", type=float, default=0.3, help="silence at the start in seconds")
    a = ap.parse_args()
    with open(safe_path(a.script), encoding="utf-8-sig") as f:
        paragraphs = json.load(f)["paragraphs"]
    folder = safe_path(a.audio)
    files = [safe_path(f"{p['id']}.wav", folder) for p in paragraphs]
    missing = [f for f in files if not os.path.exists(f)]
    if missing:
        sys.exit("Missing recordings: " + ", ".join(missing))
    with wave.open(files[0]) as w:
        fmt = (w.getnchannels(), w.getsampwidth(), w.getframerate())
    rate, frame = fmt[2], fmt[0] * fmt[1]
    for name in files:
        with wave.open(name) as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != fmt:
                sys.exit(f"{name} has a different format than {files[0]}. Convert it first.")
    rows, pos = [], int(a.lead_in * rate)
    with wave.open(safe_path(a.out), "wb") as out:
        out.setnchannels(fmt[0])
        out.setsampwidth(fmt[1])
        out.setframerate(rate)
        # 8-bit WAV is unsigned, so its silence is 128
        zero = b"\x80" if fmt[1] == 1 else b"\x00"
        out.writeframes(zero * (pos * frame))
        for i, (p, name) in enumerate(zip(paragraphs, files)):
            with wave.open(name) as w:
                n = w.getnframes()
                out.writeframes(w.readframes(n))
            gap = 0 if i == len(files) - 1 else p.get("pause_after", a.pause)
            kind = p["parts"][0]["type"] if p.get("parts") else "narration"
            rows.append([p["id"], kind, round(pos / rate, 3), round(n / rate, 3), gap, p["text"][:60]])
            out.writeframes(zero * (int(gap * rate) * frame))
            pos += n + int(gap * rate)
    if a.timeline:
        with open(safe_path(a.timeline), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["id", "type", "start_s", "length_s", "pause_after_s", "text"])
            w.writerows(rows)
    print(f"{len(files)} paragraphs, {int(pos / rate // 60)}:{pos / rate % 60:04.1f} min written to {a.out}")


if __name__ == "__main__":
    main()
