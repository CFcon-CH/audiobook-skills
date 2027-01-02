#!/usr/bin/env python3
"""List every different word of a text that nobody has settled yet, so that loan words are found before the voice says them.

Standard library only. Words from the names list, and from texts that were recorded and accepted before, are
left out. Spellings that often trip a voice come first. The script can't know how a word is spoken: read the
whole list, pick the words that need a decision, look them up and add them to the names list.
"""
import argparse
import csv
import json
import os
import re
import sys

from find_readings import safe_path

WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")
HINTS = [
    ("accent", r"[^\W\d_a-zäöüß]"),
    ("two vowels at the end", r"(?:ae|ao|ea|eo|ia|io|iu|oa|oe|ua|ue|uo)s?$"),
    ("unusual letters", r"q(?!u)|^(?:gn|kh|ps|pt|rh|sz|ts|x)|(?:gh|kh|dj|aa|uu|ii)|(?:eau|oir|age|ette|ment)s?$"),
]


def load_text(path):
    with open(safe_path(path), encoding="utf-8-sig") as f:
        return "\n".join(p["text"] for p in json.load(f)["paragraphs"]) if path.endswith(".json") else f.read()


def settled(names, known):
    """Words of the names list, if they have a spoken form, and of texts that were accepted before."""
    out = set()
    for path in names:
        with open(safe_path(path), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f, delimiter=";"):
                if (r.get("spoken") or "").strip():
                    out |= {w.lower() for w in WORD.findall(r.get("written") or "")}
    for path in known:
        out |= {w.lower() for w in WORD.findall(load_text(path))}
    return out


def find(text, done=()):
    """[(word, count, hint, example)], words with a hint first, otherwise in the order of the text."""
    found = {}
    for m in WORD.finditer(text):
        key = m[0].lower()
        if key in done:
            continue
        if key not in found:
            near = text[max(0, m.start() - 30):m.end() + 30]
            hint = next((name for name, p in HINTS if re.search(p, key)), "")
            found[key] = [m[0], 0, hint, " ".join(near.split())]
        found[key][1] += 1
    return sorted(map(tuple, found.values()), key=lambda r: not r[2])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", help="clean text or reading script (JSON)")
    ap.add_argument("--names", nargs="+", default=[], help="names list, its words are settled")
    ap.add_argument("--known", nargs="+", default=[], help="texts or reading scripts that were recorded and accepted")
    ap.add_argument("--out", required=True, help="CSV with word;count;hint;example")
    a = ap.parse_args()
    out = safe_path(a.out)
    if os.path.exists(out):
        sys.exit(f"{a.out} exists already and was not changed. Choose a new name.")
    rows = find(load_text(a.text), settled(a.names, a.known))
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["word", "count", "hint", "example"])
        w.writerows(rows)
    print(f"{len(rows)} different words that nobody has settled, {sum(bool(r[2]) for r in rows)} with a hint. "
          "Read all of them, the hints only sort the list.")


if __name__ == "__main__":
    main()
