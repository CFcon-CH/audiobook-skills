#!/usr/bin/env python3
"""Make an M4B audiobook with chapters and cover. Needs ffmpeg and ffprobe."""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import tempfile


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def esc(text):
    """Escape for the ffmpeg metadata format."""
    for c in "\\=;#\n":
        text = text.replace(c, "\\" + c)
    return text


def probe(path, *what):
    r = subprocess.run(["ffprobe", "-v", "error", *what, "-of", "json", path],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def read_chapters(path, length):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [(float(r["start_s"].replace(",", ".")), r["title"].strip()) for r in csv.DictReader(f, delimiter=";")]
    if not rows:
        sys.exit("The chapter list is empty.")
    starts = [r[0] for r in rows]
    if starts != sorted(set(starts)) or starts[0] < 0 or starts[-1] >= length:
        sys.exit("Chapter times must rise and lie inside the audio.")
    if starts[0] > 0:
        rows[0] = (0.0, rows[0][1])
        print("note: first chapter moved to 0:00")
    return rows


def new_file(path, overwrite):
    """Path for a result. A file that is already there stops the script, unless the user said otherwise."""
    full = safe_path(path)
    if os.path.exists(full) and not overwrite:
        sys.exit(f"{path} exists already and was not changed. Choose a new name, or add --overwrite.")
    return full


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("audio")
    ap.add_argument("--chapters", required=True, help="CSV with columns start_s;title")
    ap.add_argument("--title", required=True)
    ap.add_argument("--author", default="")
    ap.add_argument("--narrator", default="")
    ap.add_argument("--cover", help="JPEG")
    ap.add_argument("--bitrate", default="192k")
    ap.add_argument("--out", required=True)
    ap.add_argument("--overwrite", action="store_true", help="replace results that exist already")
    a = ap.parse_args()
    if not re.fullmatch(r"[0-9]{1,6}k?", a.bitrate):
        ap.error("--bitrate must look like 192k")
    # absolute paths, so that ffmpeg can't take a file name for an option
    a.audio, a.chapters, a.out = safe_path(a.audio), safe_path(a.chapters), new_file(a.out, a.overwrite)
    a.cover = safe_path(a.cover) if a.cover else None
    if a.out in (a.audio, a.chapters, a.cover):
        ap.error("--out must be a different file")
    length = float(probe(a.audio, "-show_entries", "format=duration")["format"]["duration"])
    chapters = read_chapters(a.chapters, length)
    meta = [";FFMETADATA1", f"title={esc(a.title)}", f"album={esc(a.title)}", "genre=Audiobook", "media_type=2"]
    if a.author:
        meta += [f"artist={esc(a.author)}", f"album_artist={esc(a.author)}"]
    if a.narrator:
        meta.append(f"composer={esc(a.narrator)}")
    ends = [c[0] for c in chapters[1:]] + [length]
    for (start, title), end in zip(chapters, ends):
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={round(start * 1000)}", f"END={round(end * 1000)}",
                 f"title={esc(title)}"]
    with tempfile.TemporaryDirectory() as tmp:
        info = os.path.join(tmp, "meta.txt")
        with open(info, "w", encoding="utf-8") as f:
            f.write("\n".join(meta) + "\n")
        cmd = ["ffmpeg", "-v", "error", "-y", "-nostdin", "-i", a.audio, "-i", info]
        if a.cover:
            cmd += ["-i", a.cover]
        cmd += ["-map", "0:a"]
        if a.cover:
            cmd += ["-map", "2:v", "-c:v", "copy", "-disposition:v", "attached_pic"]
        cmd += ["-map_metadata", "1", "-map_chapters", "1", "-c:a", "aac", "-b:a", a.bitrate,
                "-movflags", "+faststart", "-f", "mp4", a.out]
        subprocess.run(cmd, check=True)
    result = probe(a.out, "-show_chapters", "-show_entries", "format=duration")
    got = float(result["format"]["duration"])
    if len(result["chapters"]) != len(chapters) or abs(got - length) > 0.5:
        sys.exit(f"Check failed: {len(result['chapters'])} chapters, {got:.1f} s instead of {length:.1f} s")
    print(f"{a.out}: {got / 60:.1f} min, {len(chapters)} chapters")


if __name__ == "__main__":
    main()
