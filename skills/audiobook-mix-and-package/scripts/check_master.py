#!/usr/bin/env python3
"""Measure the files that listeners get: loudness, true peak, length, chapters, readable to the end.

Needs ffmpeg and ffprobe. Changes nothing. Encoding to AAC or MP3 moves the peaks, so a master that
was fine as WAV can be too high afterwards.
"""
import argparse
import json
import os
import re
import subprocess
import sys


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-of", "json", "-show_format", "-show_streams", "-show_chapters",
                        path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise ValueError(r.stderr.strip() or "ffprobe failed")
    d = json.loads(r.stdout)
    audio = [s for s in d["streams"] if s["codec_type"] == "audio"]
    if not audio:
        raise ValueError("no audio in this file")
    return {"seconds": float(d["format"]["duration"]), "chapters": len(d.get("chapters", [])),
            "codec": audio[0]["codec_name"], "rate": audio[0]["sample_rate"]}


def parse(text):
    """Loudness and true peak from the summary of ffmpeg's ebur128 filter."""
    summary = text[text.rfind("Summary:"):]
    i = re.search(r"\bI:\s+(-?[\d.]+|-?inf|nan) LUFS", summary)
    p = re.search(r"\bPeak:\s+(-?[\d.]+|-?inf|nan) dBFS", summary)
    if not i or not p:
        raise ValueError("ffmpeg gave no loudness summary")
    return float(i[1]), float(p[1])


def measure(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-xerror", "-i", path, "-map", "0:a:0",
                        "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise ValueError("cannot be read to the end: " + " ".join(r.stderr.split("\n")[-3:]).strip())
    return parse(r.stderr)


def judge(loudness, peak, a):
    out = []
    if not abs(loudness - a.target) <= a.tolerance:
        out.append(f"loudness {loudness:.1f} LUFS, target {a.target:g} +/- {a.tolerance:g}")
    if not peak <= a.max_peak:
        out.append(f"true peak {peak:.1f} dBTP, limit {a.max_peak:g}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="the finished M4B and MP3 files")
    ap.add_argument("--master", help="the WAV they were made from, to compare the length")
    ap.add_argument("--target", type=float, default=-18.0, help="LUFS")
    ap.add_argument("--tolerance", type=float, default=1.0, help="LU")
    ap.add_argument("--max-peak", type=float, default=-1.0, help="dBTP")
    a = ap.parse_args()
    length = probe(safe_path(a.master))["seconds"] if a.master else None
    bad = 0
    for name in a.files:
        path = safe_path(name)
        try:
            info = probe(path)
            loudness, peak = measure(path)
        except ValueError as e:
            print(f"{name}\n  PROBLEM: {e}")
            bad += 1
            continue
        found = judge(loudness, peak, a)
        if length is not None and abs(info["seconds"] - length) > 0.5:
            found.append(f"{info['seconds']:.1f} s long, the master has {length:.1f} s")
        if name.lower().endswith(".m4b") and not info["chapters"]:
            found.append("no chapters")
        print(f"{name}\n  {info['seconds'] / 60:.1f} min, {info['codec']}, {info['rate']} Hz, {info['chapters']} chapters, "
              f"{loudness:.1f} LUFS, true peak {peak:.1f} dBTP")
        for f in found:
            print(f"  PROBLEM: {f}")
        bad += bool(found)
    print(f"{len(a.files)} files measured, {bad} with problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
