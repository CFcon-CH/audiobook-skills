#!/usr/bin/env python3
"""Turn a reading script into text-to-speech jobs with a price. Standard library only."""
import argparse
import collections
import csv
import json
import math
import os
import re
import sys

IDENTITY = ("voice_id", "model", "settings")
STRENGTHS = ("moving", "heartrending")
CHARACTER = ("speech", "verse")  # only what a character says or sings is moving, never the narrator
# Starting values, learned with one voice. The config can replace each of them under "feelings".
FEELINGS = {
    "moving": "soft, slow, tender, moved, sorrowful",
    "heartrending": "slow, heartbroken, pleading, trembling voice, close to tears",
}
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
    # the 3 in "3,5" or "10:30" is not a number of its own
    return re.sub(rf"(?<!\w)(?<!\d[.,:/])(?:{pattern})(?!\w|[.,:/]\d)", lambda m: names[m[0]], text)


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


def split_last(text):
    """Split narration before its last sentence: the rest, and the sentence that leads on."""
    found = list(re.finditer(r"[.!?][\"»«“”]*\s+", text.strip()))
    return (text.strip()[:found[-1].end()].strip(), text.strip()[found[-1].end():]) if found else ("", text.strip())


def strength(part):
    """How strongly a part is read. The narrator stays calm, also when older scripts mark a narrated sentence."""
    return (part.get("feeling") or {}).get("strength") if part["type"] in CHARACTER else None


def undecided(script):
    """Moving passages for which nobody has chosen yet how strongly they are read."""
    return [(str(p["id"]), x) for p in script["paragraphs"] for x in p["parts"]
            if x.get("feeling") and x["type"] in CHARACTER and strength(x) not in (*STRENGTHS, "calm")]


def lead_in(parts):
    """Take the narrated sentence before a moving passage out of parts, so that both are one breath."""
    if not parts or parts[-1]["type"] != "narration":
        return []
    rest, last = split_last(parts[-1]["text"])
    if not rest and len(parts) > 1 and parts[-2]["type"] == "speech" and is_tag(parts[-2]["text"], last):
        return []  # it belongs to the speech before it
    part = parts.pop()
    if rest:
        parts.append({**part, "text": rest})
    return [{**part, "text": last}]


def lead_out(parts):
    """The same for the sentence after it. The rest of the narration stays at the front of parts."""
    if not parts or parts[0]["type"] != "narration":
        return []
    part = parts.pop(0)
    first, rest = split_tag(part["text"])
    if rest:
        parts.insert(0, {**part, "text": rest})
    return [{**part, "text": first}]


def gather(parts):
    """Put each moving passage together with the sentences around it, from one real pause to the next."""
    out, todo = [], [dict(p) for p in parts]
    while todo:
        if strength(todo[0]) not in STRENGTHS:
            out.append(todo.pop(0))
            continue
        group = lead_in(out)
        while todo and strength(todo[0]) in STRENGTHS:
            group.append(todo.pop(0))
            after = lead_out(todo)
            group += after
            if after and todo and todo[0]["type"] == "narration":
                break  # a full stop inside the narration: here the voice may rest
        speaker = next(x.get("speaker") for x in group if strength(x) in STRENGTHS)
        out.append({"type": "feeling", "speaker": speaker, "text": " ".join(x["text"].strip() for x in group),
                    "group": group})
    return out


def pieces(paragraph):
    """Units that must be recorded in one breath."""
    out, parts, i = [], gather(paragraph["parts"]), 0
    while i < len(parts):
        p = parts[i]
        if p["type"] == "feeling":
            out.append(p)
            i += 1
            continue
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
    if strength(unit) in STRENGTHS:
        return unit["feeling"].get("direction") or {**FEELINGS, **cfg.get("feelings", {})}[strength(unit)]
    if unit["type"] == "speech":
        return cfg.get("speakers", {}).get(unit["speaker"], cfg["narration"])
    if unit["type"] == "verse":
        return cfg.get("paragraphs", {}).get(str(paragraph["id"]), cfg.get("verse", cfg["narration"]))
    return cfg.get("paragraphs", {}).get(str(paragraph["id"]), cfg["narration"])


def voiced(unit, paragraph, cfg, names):
    """First direction and text of a unit. In a moving passage the direction changes right before the words it is for."""
    first, text, current = None, "", None
    for x in unit.get("group", [unit]):
        tag = direction(x, paragraph, cfg)
        words = speak(x["text"].strip(), names)
        if first is None:
            first, text = tag, words
        else:
            text = join(text, words) if tag == current else f"{text} [{tag}] {words}"
        current = tag
    return first, text


def sound(source):
    """Everything besides text and direction that decides how a take sounds."""
    return json.dumps([source.get(k) for k in IDENTITY], sort_keys=True, ensure_ascii=False)


def unusable(job):
    """Why no take of this job can be used again, or None."""
    if any(k not in job for k in (*IDENTITY, "take")):
        return "don't say with which voice, model and settings they were recorded, or which take was approved"
    return None if job["take"] else "have no approved take"


def trusted(jobs, cfg):
    """Fill in what old job files don't say. Only on the user's word."""
    return [{**{k: cfg.get(k) for k in IDENTITY}, "take": "not recorded", **j} for j in jobs]


def recorded(jobs):
    """Pieces of earlier jobs, by voice, speaker, direction and text. Hand-made changes to a text don't count."""
    old = collections.defaultdict(list)
    for job in jobs:
        if unusable(job):
            continue
        for x in job["pieces"]:
            old[sound(job), job["speaker"], job["direction"], x.get("built", x["text"])].append(
                {"old_job": job["job"], "old_take": job["take"], "old_paragraph": x["paragraph"],
                 "old_piece": x["piece"]})
    return old


def explain(jobs, cfg):
    """Old jobs that can't be reused, grouped by the reason."""
    out = collections.defaultdict(list)
    for job in jobs:
        why = unusable(job) or (None if sound(job) == sound(cfg) else "were recorded with another voice, model or settings")
        if why:
            out[why].append(job["job"])
    return out


def build(script, cfg, names, old=None, reused=None, first=1):
    """With old, pieces that were recorded before are listed in reused and get no job."""
    limit, jobs, open_jobs, section = cfg.get("max_chars", 1700), [], {}, object()
    for p in script["paragraphs"]:
        if p.get("section") != section:
            section, open_jobs = p.get("section"), {}
        for n, unit in enumerate(pieces(p)):
            tag, text = voiced(unit, p, cfg, names)
            # characters keep a job of their own, even if two share a direction. So does each moving passage.
            key = (unit["speaker"], tag, len(jobs) if "group" in unit else None)
            takes = (old or {}).get((sound(cfg), unit["speaker"] or "narrator", tag, text))
            if takes:
                # the take from the same place first, if a sentence occurs more than once
                same = [t for t in takes if t["old_paragraph"] == str(p["id"])]
                take = (same or takes)[0]
                takes.remove(take)
                reused.append({"paragraph": str(p["id"]), "piece": n, **take})
                continue
            job = open_jobs.get(key)
            size = len(tag) + 3 + sum(len(x["text"]) + 2 for x in job["pieces"]) if job else 0
            if job is None or size + len(text) > limit:
                job = {"job": len(jobs) + first, "section": section, "speaker": unit["speaker"] or "narrator",
                       "direction": tag, **{k: cfg.get(k) for k in IDENTITY}, "take": "", "pieces": []}
                if "group" in unit:
                    job["strength"] = " and ".join(dict.fromkeys(filter(None, map(strength, unit["group"]))))
                jobs.append(job)
                open_jobs[key] = job
            job["pieces"].append({"paragraph": str(p["id"]), "piece": n, "text": text, "built": text})
    for job in jobs:
        job["text"] = f"[{job['direction']}] " + "\n\n".join(x["text"] for x in job["pieces"])
        job["characters"] = len(job["text"])
        if cfg.get("price"):
            job["credits"] = round(math.ceil(job["characters"] / cfg["price"]["per_chars"]) * cfg["price"]["credits"], 2)
    return jobs


def in_both_strengths(script, wanted):
    """Only the moving passages of the wanted paragraphs, once in each strength, so that the user can compare."""
    out = []
    for p in script["paragraphs"]:
        if str(p["id"]) not in wanted or not any(x.get("feeling") and x["type"] in CHARACTER for x in p["parts"]):
            continue
        for s in STRENGTHS:
            parts = [{**x, "feeling": {**x["feeling"], "strength": s}} if x.get("feeling") else x for x in p["parts"]]
            out.append({**p, "parts": [y for x in gather(parts) if x["type"] == "feeling" for y in x["group"]]})
    return {**script, "paragraphs": out}


def require_choice(script):
    """Stop before anything is planned, unless the text was searched for moving passages and each one is decided."""
    if script.get("feelings_checked") is not True:
        sys.exit("The text was not searched for moving passages yet: laments, pleas, prayers, words of comfort. "
                 "Do that first, see step 5 of audiobook-reading-direction, then set feelings_checked to true.")
    left = undecided(script)
    for pid, x in left:
        print(f"{pid}: {(x['feeling'].get('suggested') or 'no')} suggested, not decided: {x['text'][:60]}")
    if left:
        sys.exit(f"{len(left)} moving passages wait for a choice. Ask the user for each one: moving, heartrending "
                 "or calm. To hear both strengths first, use --both with the paragraph ids.")


def new_file(path, overwrite):
    """Path for a result. A file that is already there stops the script, unless the user said otherwise."""
    full = safe_path(path)
    if os.path.exists(full) and not overwrite:
        sys.exit(f"{path} exists already and was not changed. Choose a new name, or add --overwrite.")
    return full


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script")
    ap.add_argument("--config", required=True, help="directions, size limit and price (JSON)")
    ap.add_argument("--names", nargs="+", default=[], help="one or more CSVs with columns written;spoken")
    ap.add_argument("--out", default="jobs.json")
    ap.add_argument("--previous", nargs="+", default=[], help="all job files that were recorded so far. "
                    "Only new and changed pieces get a job.")
    ap.add_argument("--reuse", help="CSV that says which old take belongs where (needed with --previous)")
    ap.add_argument("--trust-old", action="store_true", help="old job files that don't say so were recorded with the "
                    "voice, model and settings of this config, and their takes were approved")
    ap.add_argument("--both", nargs="+", metavar="ID", help="a sample for the user's choice: only the moving passages "
                    "of these paragraphs, each in both strengths")
    ap.add_argument("--overwrite", action="store_true", help="replace results that exist already")
    a = ap.parse_args()
    if bool(a.previous) != bool(a.reuse):
        ap.error("--previous and --reuse belong together")
    if safe_path(a.out) in [safe_path(p) for p in a.previous]:
        ap.error("--out would overwrite a job file that is already recorded. Choose a new name.")
    for path in filter(None, (a.out, a.reuse)):
        new_file(path, a.overwrite)
    with open(safe_path(a.script), encoding="utf-8-sig") as f:
        script = json.load(f)
    if a.both:
        script = in_both_strengths(script, a.both)
        if not script["paragraphs"]:
            ap.error("none of these paragraphs holds a moving passage")
    else:
        require_choice(script)
    with open(safe_path(a.config), encoding="utf-8-sig") as f:
        cfg = json.load(f)
    names, before, reused = {}, [], []
    for path in a.names:
        names.update(load_names(path))
    for path in a.previous:
        with open(safe_path(path), encoding="utf-8-sig") as f:
            before += json.load(f)
    if before and not (cfg.get("voice_id") and cfg.get("model")):
        ap.error(f"{a.config} needs voice_id and model. Without them nobody can tell whether an old take still fits.")
    if a.trust_old:
        before = trusted(before, cfg)
    first = max((j["job"] for j in before), default=0) + 1
    jobs = build(script, cfg, names, recorded(before), reused, first)
    with open(safe_path(a.out), "w", encoding="utf-8") as f:
        json.dump(jobs, f, ensure_ascii=False, indent=1)
    if a.reuse:
        with open(safe_path(a.reuse), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, ["paragraph", "piece", "old_job", "old_take", "old_paragraph", "old_piece"], delimiter=";")
            w.writeheader()
            w.writerows(reused)
        print(f"{len(reused)} pieces are already recorded, listed in {a.reuse}")
    for why, numbers in explain(before, cfg).items():
        print(f"note: jobs {', '.join(map(str, numbers))} {why}. Nothing of them is reused.")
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
