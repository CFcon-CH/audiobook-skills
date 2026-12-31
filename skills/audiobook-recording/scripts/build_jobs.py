#!/usr/bin/env python3
"""Turn a reading script into text-to-speech jobs with a price. Standard library only."""
import argparse
import csv
import json
import math
import os
import re
import sys

QUOTES = "\"'»«›‹„“”‚‘’ "


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def load_names(path):
    with open(safe_path(path), encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    return {r["written"].strip(): r["spoken"].strip() for r in rows if r.get("written") and r.get("spoken")}


def speak(text, names):
    """Replace names by their spoken form in one pass, longest first, whole words only."""
    if not names:
        return text
    pattern = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.sub(rf"(?<!\w)(?:{pattern})(?!\w)", lambda m: names[m[0]], text)


def is_tag(speech, narration):
    """True if the narration continues the sentence of the speech before it ('...', he said)."""
    core = speech.rstrip(QUOTES)
    start = narration.lstrip()
    return bool(start) and (core.endswith(",") or start[0] == "," or start[0].islower())


def split_tag(text):
    """Split narration after its first sentence: the tag, and the rest."""
    m = re.search(r"[.!?;:][\"»«“”]*\s+", text)
    return (text[:m.end()].strip(), text[m.end():].strip()) if m else (text.strip(), "")


def join(a, b):
    return a + ("" if b[:1] in ",.;" else " ") + b


def pieces(paragraph):
    """Units that must be recorded in one breath."""
    out, parts, i = [], [dict(p) for p in paragraph["parts"]], 0
    while i < len(parts):
        p = parts[i]
        unit = {"type": p["type"], "speaker": p.get("speaker"), "text": p["text"].strip()}
        i += 1
        while p["type"] == "speech" and i < len(parts) and parts[i]["type"] == "narration" \
                and is_tag(unit["text"], parts[i]["text"]):
            tag, rest = split_tag(parts[i]["text"])
            unit["text"] = join(unit["text"], tag)
            if rest:
                parts[i]["text"] = rest
                break
            i += 1
            # "...," said he, "..." continues the same sentence
            if tag.endswith(",") and i < len(parts) and parts[i]["type"] == "speech" \
                    and parts[i].get("speaker") == p.get("speaker"):
                unit["text"] = join(unit["text"], parts[i]["text"].strip())
                i += 1
            else:
                break
        out.append(unit)
    return out


def direction(unit, paragraph, cfg):
    if unit["type"] == "speech":
        return cfg.get("speakers", {}).get(unit["speaker"], cfg["narration"])
    if unit["type"] == "verse":
        return cfg.get("paragraphs", {}).get(str(paragraph["id"]), cfg.get("verse", cfg["narration"]))
    return cfg.get("paragraphs", {}).get(str(paragraph["id"]), cfg["narration"])


def build(script, cfg, names):
    limit, jobs, open_jobs, section = cfg.get("max_chars", 1700), [], {}, object()
    for p in script["paragraphs"]:
        if p.get("section") != section:
            section, open_jobs = p.get("section"), {}
        for n, unit in enumerate(pieces(p)):
            tag = direction(unit, p, cfg)
            # characters keep a job of their own, even if two share a direction
            key = (unit["speaker"], tag)
            text = speak(unit["text"], names)
            job = open_jobs.get(key)
            size = len(tag) + 3 + sum(len(x["text"]) + 2 for x in job["pieces"]) if job else 0
            if job is None or size + len(text) > limit:
                job = {"job": len(jobs) + 1, "section": section, "speaker": unit["speaker"] or "narrator",
                       "direction": tag, "pieces": []}
                jobs.append(job)
                open_jobs[key] = job
            job["pieces"].append({"paragraph": str(p["id"]), "piece": n, "text": text})
    for job in jobs:
        job["text"] = f"[{job['direction']}] " + "\n\n".join(x["text"] for x in job["pieces"])
        job["characters"] = len(job["text"])
        if cfg.get("price"):
            job["credits"] = round(math.ceil(job["characters"] / cfg["price"]["per_chars"]) * cfg["price"]["credits"], 2)
    return jobs


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script")
    ap.add_argument("--config", required=True, help="directions, size limit and price (JSON)")
    ap.add_argument("--names", help="CSV with columns written;spoken")
    ap.add_argument("--out", default="jobs.json")
    a = ap.parse_args()
    with open(safe_path(a.script), encoding="utf-8-sig") as f:
        script = json.load(f)
    with open(safe_path(a.config), encoding="utf-8-sig") as f:
        cfg = json.load(f)
    jobs = build(script, cfg, load_names(a.names) if a.names else {})
    with open(safe_path(a.out), "w", encoding="utf-8") as f:
        json.dump(jobs, f, ensure_ascii=False, indent=1)
    limit = cfg.get("max_chars", 1700)
    known = set(cfg.get("speakers", {}))
    missing = sorted({j["speaker"] for j in jobs} - known - {"narrator"})
    if missing:
        print("note: no direction for", ", ".join(missing), "(narrator's direction used)")
    for j in jobs:
        if j["characters"] > limit:
            print(f"note: job {j['job']} has {j['characters']} characters, above the limit of {limit}. Split a paragraph.")
    print(f"{len(jobs)} jobs, {sum(j['characters'] for j in jobs)} characters written to {a.out}")
    if cfg.get("price"):
        total = sum(j["credits"] for j in jobs)
        print(f"Price {total:.2f} credits, ceiling with 20 % retakes {total * 1.2:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
