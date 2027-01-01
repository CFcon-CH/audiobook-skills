#!/usr/bin/env python3
"""Keep accepted recordings of names as the yardstick for everything recorded later.

Takes the places that check_names.py saved, cuts each name out of its recording and files it under the
narrator, together with the words in which the user accepted it. Needs numpy and praat-parselmouth.
Only keep what a person has heard and accepted. A wrong yardstick makes every later check wrong.
If the best example of a name turns out to be wrong, --wrong takes it out, with all that nobody has confirmed.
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


def save(table, rows):
    with open(table + ".new", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, delimiter=";")
        w.writeheader()
        w.writerows(rows)
    os.replace(table + ".new", table)


def drop_wrong(name, rows, folder):
    """Take out the best example, and every recording of the name that the user has not judged by itself."""
    mine = [r for r in rows if r["name"] == name]
    if not mine:
        sys.exit(f"{name} is not in this yardstick.")
    out = [r for r in mine if r is mine[0] or r["level"] != "confirmed"]
    for r in out:
        print(f"{name}  {r['source']}  taken out")
    left = [r for r in rows if not any(r is x for x in out)]
    save(os.path.join(folder, "yardstick.csv"), left)
    for r in out:
        os.remove(safe_path(r["file"], folder))
    print(f"{len(mine) - len(out)} left. Play every occurrence of {name} to the user again.")


def make_room(name, rows, level, folder):
    """Is there room for one more? A confirmed recording takes the place of one that is only accepted."""
    same = [r for r in rows if r["name"] == name]
    if len(same) < MOST:
        return True
    weaker = [r for r in same if r["level"] != "confirmed"]
    if level != "confirmed" or not weaker:
        return False
    rows[:] = [r for r in rows if r is not weaker[-1]]
    os.remove(safe_path(weaker[-1]["file"], folder))
    return True


def add(places, rows, a, folder):
    """File each place. Returns the new rows. Rows that are there already may be confirmed or moved out."""
    audio, new, best = safe_path(a.audio), [], set()
    number = {}
    for r in rows:
        number[r["name"]] = max(number.get(r["name"], 0), int(r["file"].rsplit("-", 1)[1][:-4]))
    for p in places:
        if p[2] is None or p[3] is None:
            print(f"{p[0]}  {p[1]}  no time given, left out")
            continue
        source = f"{p[1]} at {p[2]:.2f} s"
        known = next((r for r in rows if r["name"] == p[0] and r["source"] == source), None)
        if known and a.level == "confirmed" and known["level"] != "confirmed":
            known.update(level=a.level, words=a.words)
            print(f"{p[0]}  {source}  is confirmed now")
        elif known:
            print(f"{p[0]}  {source}  is kept already")
        elif not make_room(p[0], rows, a.level, folder):
            print(f"{p[0]}  {source}  left out, {MOST} are enough")
        else:
            number[p[0]] = number.get(p[0], 0) + 1
            file, start, end = keep(p, audio, folder, number[p[0]])
            row = {"name": p[0], "file": file, "start_s": f"{start:.2f}", "end_s": f"{end:.2f}",
                   "level": a.level, "words": a.words, "source": source}
            rows.append(row)
            new.append(row)
        best.add((p[0], source))
    if a.first:
        rows.sort(key=lambda r: (r["name"], r["source"]) not in best)
    return new


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("places", nargs="?", help="CSV with name;file;start_s;end_s, holding only what was accepted")
    ap.add_argument("--audio", help="folder with the recordings")
    ap.add_argument("--yardstick", required=True, help="folder of this narrator, one folder per narrator")
    ap.add_argument("--words", help="what the user said, in their own words, with the date")
    ap.add_argument("--level", choices=["confirmed", "accepted"],
                    help="confirmed: the user judged the name itself. accepted: only the recording as a whole")
    ap.add_argument("--first", action="store_true", help="put these first: the best example, played for comparison")
    ap.add_argument("--wrong", metavar="NAME", help="the user rejected the best example of this name")
    a = ap.parse_args()
    folder = safe_path(a.yardstick)
    table = os.path.join(folder, "yardstick.csv")
    if a.wrong:
        drop_wrong(a.wrong, load(table), folder)
        return 0
    if not (a.places and a.audio and a.words and a.level):
        ap.error("give the places, --audio, --words and --level, or --wrong")
    if a.first and a.level != "confirmed":
        ap.error("only a recording in which the user judged the name itself can be the best example")
    os.makedirs(folder, exist_ok=True)
    rows = load(table)
    new = add(read_places(a.places), rows, a, folder)
    save(table, rows)
    print(f"{len(new)} kept, {len(rows)} in {a.yardstick}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
