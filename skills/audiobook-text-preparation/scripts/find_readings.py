#!/usr/bin/env python3
"""List numbers, abbreviations, Roman numerals and symbols that a voice could read wrongly.

Standard library only. Writes a CSV in the format of the names list. Fill in the column "spoken".
"""
import argparse
import csv
import json
import os
import re
import sys

ABBREVIATIONS = ("Mr|Mrs|Ms|Dr|Prof|St|Sr|Jr|Capt|Col|Gen|Lt|Rev|Hon|Esq|No|Nos|vol|pp|vs|etc|approx|"
                 "Hr|Hrn|Fr|Frl|Nr|Bd|Abb|Abs|Str|bzw|usw|ca|evtl|ggf|geb|gest|sog|vgl|Jh|Jhd|Mio|Mrd|Tsd|Kap|Anm|Hrsg")
NUMBER = r"\d+(?:[.,:/]\d+)*"
KINDS = [
    ("web address", r"(?:https?://|www\.)\S+|\S+@\S+\.\w+"),
    ("footnote mark", r"\[\d{1,3}\]|[¹²³⁴-⁹⁰]+"),
    ("abbreviation", r"(?<!\w)(?:[A-Za-zÄÖÜäöü]{1,3}\.\s?){1,3}[A-Za-zÄÖÜäöü]{1,3}\.(?!\w)"),
    ("abbreviation", rf"(?<!\w)(?:{ABBREVIATIONS})\.(?!\w)"),
    ("amount", rf"[$€£¥]\s?{NUMBER}|{NUMBER}\s?(?:[$€£¥%‰°]\w?)"),
    ("ordinal, or a number that ends a sentence", r"(?<![\w.,:/])\d{1,3}\.(?=\s+[^\W\d_])"),
    ("number", rf"(?<!\w){NUMBER}(?:st|nd|rd|th|er|ern|s)?(?!\w)"),
    ("mixed", r"(?<!\w)(?=\w*\d)(?=\w*[^\W\d])\w+(?!\w)"),
    ("Roman numeral or capitals", r"(?<!\w)[IVXLCDM]{2,}(?!\w)|(?<!\w)[VX](?=\.?(?:\s|$))|(?<=[a-zäöü] )I(?=\. [a-zäöü])"),
    ("capitals", r"(?<!\w)[A-ZÄÖÜ]{2,5}(?!\w)"),
    ("symbol", r"[&§†‡+=*#@~^_|<>\\]|°"),
]
PATTERN = re.compile("|".join(f"(?P<k{i}>{p})" for i, (_, p) in enumerate(KINDS)))
# "it. At" looks like an abbreviation. One-letter parts or lower case after the point make it one.
SHORT = re.compile(r"(?:[A-Za-zÄÖÜäöü]\.\s?)+[A-Za-zÄÖÜäöü]{1,3}\.|[a-zäöü]{1,3}\.(?:[a-zäöü]{1,3}\.)+")


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def find(text):
    """{written: [kind, count, example]} in order of appearance."""
    found, pos = {}, 0
    while m := PATTERN.search(text, pos):
        kind, word = KINDS[int(m.lastgroup[1:])][0], m[0].strip()
        if m.lastgroup == "k2" and not SHORT.fullmatch(word):
            # step over the first word only, a real abbreviation may follow
            pos = m.start() + re.match(r"\w+", m[0]).end()
            continue
        pos = m.end()
        if word in found:
            found[word][1] += 1
        else:
            near = text[max(0, m.start() - 30):m.end() + 30]
            found[word] = [kind, 1, " ".join(near.split())]
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", help="clean text or reading script (JSON)")
    ap.add_argument("--out", required=True, help="CSV. Rows that are already there are kept.")
    a = ap.parse_args()
    with open(safe_path(a.text), encoding="utf-8-sig") as f:
        text = "\n".join(p["text"] for p in json.load(f)["paragraphs"]) if a.text.endswith(".json") else f.read()
    out, rows = safe_path(a.out), []
    if out == safe_path(a.text):
        ap.error("--out must be a different file")
    fields = ["written", "spoken", "note"]
    if os.path.exists(out):
        with open(out, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, delimiter=";")
            if not {"written", "spoken"} <= set(reader.fieldnames or []):
                ap.error(f"{a.out} exists and is not a list with written;spoken")
            fields = list(dict.fromkeys([*reader.fieldnames, *fields]))
            rows = list(reader)
    known = {r["written"].strip() for r in rows}
    found = find(text)
    new = [{"written": w, "spoken": "", "note": f"{k}, {n}x: {e}"} for w, (k, n, e) in found.items() if w not in known]
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fields, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows + new)
    empty = sum(not (r["spoken"] or "").strip() for r in rows + new)
    print(f"{len(found)} different places to decide, {len(new)} new in {a.out}, {empty} without a spoken form")
    return 0


if __name__ == "__main__":
    sys.exit(main())
