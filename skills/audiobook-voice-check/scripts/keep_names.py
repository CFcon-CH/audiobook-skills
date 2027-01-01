#!/usr/bin/env python3
"""Keep accepted recordings of names as the yardstick for everything recorded later.

Takes the places that check_names.py saved, cuts each name out of its recording and files it under the
narrator, together with the words in which the user accepted it. Needs numpy and praat-parselmouth.
Only keep what a person has heard and accepted. A wrong yardstick makes every later check wrong.
"""
import argparse
import csv
import os
import sys

from check_names import read_places, safe_path, words

AROUND = 0.25
MOST = 12
COLUMNS = ["name", "file", "start_s", "end_s", "level", "words", "source"]


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def keep(place, audio, folder, number):
    """Cut one name out. Returns its new file and where in it the name begins and ends."""
    import parselmouth
    name, file, start, end, _ = place
    sound = parselmouth.Sound(safe_path(file, audio)).convert_to_mono()
    first, last = max(0, start - AROUND), min(sound.duration, end + AROUND)
    target = f"{'-'.join(words(name))}-{number:02d}.wav"
    full = safe_path(target, folder)
    if os.path.exists(full):
        sys.exit(f"{target} exists already in the yardstick, but not in its list. Look at it first.")
    sound.extract_part(first, last).save(full, "WAV")
    return target, start - first, end - first


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("places", help="CSV with name;file;start_s;end_s, holding only what was accepted")
    ap.add_argument("--audio", required=True, help="folder with the recordings")
    ap.add_argument("--yardstick", required=True, help="folder of this narrator, one folder per narrator")
    ap.add_argument("--words", required=True, help="what the user said, in their own words, with the date")
    ap.add_argument("--level", choices=["confirmed", "accepted"], required=True,
                    help="confirmed: the user judged the name itself. accepted: only the recording as a whole")
    ap.add_argument("--first", action="store_true", help="put these first: the best example, played for comparison")
    a = ap.parse_args()
    folder, audio = safe_path(a.yardstick), safe_path(a.audio)
    os.makedirs(folder, exist_ok=True)
    table = os.path.join(folder, "yardstick.csv")
    rows, new = load(table), []
    for p in read_places(a.places):
        source = f"{p[1]} at {p[2]:.2f} s" if p[2] is not None and p[3] is not None else None
        same = [r for r in rows + new if r["name"] == p[0]]
        if source is None:
            print(f"{p[0]}  {p[1]}  no time given, left out")
        elif any(r["source"] == source for r in same):
            print(f"{p[0]}  {source}  is kept already")
        elif len(same) >= MOST:
            print(f"{p[0]}  {source}  left out, {MOST} are enough")
        else:
            number = max([int(r["file"].rsplit("-", 1)[1][:-4]) for r in same], default=0) + 1
            file, start, end = keep(p, audio, folder, number)
            new.append({"name": p[0], "file": file, "start_s": f"{start:.2f}", "end_s": f"{end:.2f}",
                        "level": a.level, "words": a.words, "source": source})
    with open(table + ".new", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, delimiter=";")
        w.writeheader()
        w.writerows(new + rows if a.first else rows + new)
    os.replace(table + ".new", table)
    print(f"{len(new)} kept, {len(rows) + len(new)} in {a.yardstick}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
