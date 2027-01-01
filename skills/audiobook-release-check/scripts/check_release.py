#!/usr/bin/env python3
"""Check a finished audiobook before it is published: complete, chapters, metadata, cover, rights, platform rules.

Needs ffmpeg and ffprobe. Changes nothing.
"""
import argparse
import csv
import datetime
import json
import math
import os
import re
import subprocess
import sys

RULES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "platforms.json")
OLD = 90  # days after which the rules of the platforms should be looked up again


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def read_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def plain(text):
    return " ".join(re.findall(r"\w+", str(text).lower()))


def probe(path):
    """What ffprobe knows about a file: seconds, tags, chapters, audio and picture."""
    r = subprocess.run(["ffprobe", "-v", "error", "-of", "json", "-show_format", "-show_streams", "-show_chapters", path],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return None
    d = json.loads(r.stdout)
    of = lambda kind: next((s for s in d["streams"] if s["codec_type"] == kind), {})
    audio, picture = of("audio"), of("video")
    return {"seconds": float(d["format"].get("duration", 0)), "mb": int(d["format"]["size"]) / 1e6,
            "tags": {k.lower(): v for k, v in d["format"].get("tags", {}).items()},
            "chapters": [(float(c["start_time"]), c.get("tags", {}).get("title", "")) for c in d["chapters"]],
            "rate": int(audio.get("sample_rate", 0)), "channels": audio.get("channels", 0),
            "kbps": int(audio.get("bit_rate", 0)) / 1000, "audio": bool(audio),
            "width": picture.get("width", 0), "height": picture.get("height", 0)}


def levels(path, rate):
    """RMS, peak and the quietest half second in dB, measured in windows of half a second."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-af",
                        f"asetnsamples=n={rate // 2}:p=0,astats=metadata=1:reset=1:measure_perchannel=none"
                        ":measure_overall=RMS_level+Peak_level+Number_of_samples,ametadata=mode=print:file=-", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    of = lambda name: [float(x) for x in re.findall(rf"Overall\.{name}=(\S+)", r.stdout)]
    rms, peaks, sizes = of("RMS_level"), of("Peak_level"), of("Number_of_samples")
    power = sum(10 ** (x / 10) * n for x, n in zip(rms, sizes)) / sum(sizes)
    # the last window is shorter, so it counts for the whole but not as the quietest
    return 10 * math.log10(max(power, 1e-20)), max(peaks), min(rms[:-1] or rms)


def check_text(book):
    """Every paragraph of every script must be in the timeline of its chapter, in the same order."""
    out = []
    for c in book["chapters"]:
        name = c["title"]
        if not (c.get("script") and c.get("timeline")):
            out.append(f"{name}: no script and timeline given, so nobody can tell whether the text is complete")
            continue
        want = [str(p["id"]) for p in read_json(safe_path(c["script"]))["paragraphs"]]
        with open(safe_path(c["timeline"]), encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f, delimiter=";"))
        got = [r["id"] for r in rows]
        if want != got:
            missing, extra = [x for x in want if x not in got], [x for x in got if x not in want]
            out.append(f"{name}: " + (f"paragraphs missing: {', '.join(missing)}. " if missing else "")
                       + (f"Not in the script: {', '.join(extra)}. " if extra else "")
                       + ("The order differs." if not missing and not extra else ""))
        if c.get("file") and rows:
            end = float(rows[-1]["start_s"]) + float(rows[-1]["length_s"])
            info = probe(safe_path(c["file"]))
            if info and info["seconds"] < end - 0.5:
                out.append(f"{name}: the file lasts {info['seconds']:.1f} s, the text alone {end:.1f} s. The end is missing.")
    return out


def check_marks(book):
    """Chapter marks of the M4B against the list of chapters."""
    if not book.get("book"):
        return []
    info = probe(safe_path(book["book"]))
    if not info:
        return [f"{book['book']} can't be read"]
    out, want, got = [], [c["title"] for c in book["chapters"]], [t for _, t in info["chapters"]]
    if [plain(x) for x in want] != [plain(x) for x in got]:
        out.append(f"{book['book']} has the chapters {got}, expected are {want}")
    edges = [s for s, _ in info["chapters"]] + [info["seconds"]]
    out += [f"{book['book']}: the chapter {t!r} lasts only {b - a:.1f} s"
            for (a, t), b in zip(info["chapters"], edges[1:]) if b - a < 2]
    if got and edges[0] > 0.1:
        out.append(f"{book['book']}: the first chapter begins at {edges[0]:.1f} s and not at the start")
    return out


def check_data(book):
    """Required facts about the book, and the tags of the files."""
    out = [f"{field} is not given" for field in ("title", "author", "narrator", "language") if not book.get(field)]
    if "ai_voice" not in book:
        out.append("ai_voice is not given. Say true if any voice is synthetic or cloned")
    if book.get("ai_voice") and not book.get("ai_notice"):
        out.append("ai_notice is missing: the sentence that tells listeners about the AI voice, and where it stands")
    for path in files(book):
        info = probe(safe_path(path))
        if not info or not info["audio"]:
            out.append(f"{path} can't be read, or holds no sound")
            continue
        tags = info["tags"]
        wanted = {"artist": book.get("author")}
        if path == book.get("book"):
            wanted["title"] = book.get("title")
        else:
            wanted["album"] = book.get("title")
        out += [f"{path}: the tag {k} is {tags.get(k, '')!r}, expected is {v!r}"
                for k, v in wanted.items() if v and plain(tags.get(k, "")) != plain(v)]
        if not info["width"]:
            out.append(f"{path}: no cover inside")
    return out


def files(book):
    return [*([book["book"]] if book.get("book") else []), *(c["file"] for c in book["chapters"] if c.get("file"))]


def check_rights(book, today):
    """Every ingredient needs an owner, a licence and a proof that can be shown."""
    out, entries = [], book.get("rights", [])
    for kind in ("text", "voice", "music", "cover"):
        if not any(r.get("for") == kind for r in entries):
            out.append(f"no entry for the {kind}" + (". If there is none, say so with \"licence\": \"none used\"" if kind == "music" else ""))
    for r in entries:
        name = f"{r.get('for', '?')}, {r.get('what', '?')}"
        if r.get("licence") == "none used":
            continue
        out += [f"{name}: {field} is missing" for field in ("what", "owner", "licence", "proof") if not r.get(field)]
        proof = r.get("proof", "")
        if proof and not proof.startswith("https://") and not os.path.exists(safe_path(proof)):
            out.append(f"{name}: the proof {proof} does not exist")
        if book.get("platforms") and r.get("publishing") is not True:
            out.append(f"{name}: nobody has confirmed that it may be published. Set \"publishing\": true once you have read it in the licence")
        if r.get("until") and r["until"] < today.isoformat():
            out.append(f"{name}: the licence ended on {r['until']}")
        if r.get("credit") and plain(r["credit"]) not in plain(book.get("credits", "")):
            out.append(f"{name}: the licence asks for the credit \"{r['credit']}\", it is not in credits")
    return out


def check_cover(path, rule):
    if not path:
        return ["no cover given"]
    info, out = probe(safe_path(path)), []
    if not info or not info["width"]:
        return [f"{path} can't be read"]
    w, h = info["width"], info["height"]
    if path.rsplit(".", 1)[-1].lower() not in rule["formats"]:
        out.append(f"{path}: allowed are {', '.join(rule['formats'])}")
    if min(w, h) < rule.get("min", 0) or max(w, h) > rule.get("max", 10 ** 9):
        limits = f"at least {rule['min']}" + (f" and at most {rule['max']}" if "max" in rule else "")
        out.append(f"{path}: {w} x {h} pixels, allowed are {limits}")
    if min(w, h) < rule.get("recommended", 0):
        out.append(f"{path}: {w} x {h} pixels, recommended are {rule['recommended']}")
    if rule.get("square") and w != h:
        out.append(f"{path}: {w} x {h} pixels is not square")
    if info["mb"] > rule.get("max_mb", 10 ** 9):
        out.append(f"{path}: {info['mb']:.1f} MB, allowed are {rule['max_mb']}")
    return out


def check_sound(path, info, rule):
    """One file against the rules of one platform."""
    out = []
    kind = path.rsplit(".", 1)[-1].lower()
    if kind not in rule["formats"]:
        return [f"{path}: allowed are {', '.join(rule['formats'])}"]
    least = rule.get("min_kbps") or rule.get("min_kbps_mono" if info["channels"] == 1 else "min_kbps_stereo", 0)
    # files without loss always have more, and a header can make the rate look a little smaller
    if kind in ("mp3", "m4a", "aac") and info["kbps"] < least * 0.98:
        out.append(f"{path}: {info['kbps']:.0f} kbit/s, at least {least}")
    if rule.get("sample_rate") and info["rate"] != rule["sample_rate"]:
        out.append(f"{path}: {info['rate']} Hz, expected are {rule['sample_rate']}")
    if info["seconds"] / 60 > rule.get("max_minutes", 10 ** 9):
        out.append(f"{path}: {info['seconds'] / 60:.0f} minutes, at most {rule['max_minutes']}")
    if info["mb"] > rule.get("max_mb", 10 ** 9):
        out.append(f"{path}: {info['mb']:.0f} MB, at most {rule['max_mb']}")
    if "rms" in rule:
        rms, peak, noise = levels(safe_path(path), info["rate"])
        low, high = rule["rms"]
        if not low <= rms <= high:
            out.append(f"{path}: RMS {rms:.1f} dB, allowed are {low} to {high}")
        if "max_peak" in rule and peak > rule["max_peak"]:
            out.append(f"{path}: peak {peak:.1f} dB, at most {rule['max_peak']}")
        if noise > rule["max_noise"]:
            out.append(f"{path}: the quietest half second has {noise:.1f} dB, at most {rule['max_noise']}. Noise, or music without a rest")
    return out


def check_platform(book, rule):
    out = []
    if book.get("ai_voice") and rule["ai_voice"] == "no":
        out.append(f"AI voice: {rule['ai_note']}")
    if "cover" in rule:
        out += check_cover(book.get("cover"), rule["cover"])
    if "formats" in rule:
        paths = [c["file"] for c in book["chapters"] if c.get("file")]
        infos = {p: i for p in paths if (i := probe(safe_path(p))) and i["audio"]}
        if not infos:
            out.append("no chapter files given, one file per chapter is needed")
        for path, info in infos.items():
            out += check_sound(path, info, rule)
        if rule.get("same_channels") and len({i["channels"] for i in infos.values()}) > 1:
            out.append("mono and stereo files are mixed")
        if sum(i["mb"] for i in infos.values()) > rule.get("max_mb_total", 10 ** 9):
            out.append(f"all files together are larger than {rule['max_mb_total']} MB")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("release", help="description of the release (JSON)")
    ap.add_argument("--rules", help="your own list of platform rules (JSON), instead of references/platforms.json")
    a = ap.parse_args()
    book = read_json(safe_path(a.release))
    rules = read_json(safe_path(a.rules) if a.rules else RULES)
    today = datetime.date.today()
    unknown = [x for x in book.get("platforms", []) if x not in rules["platforms"]]
    if unknown:
        ap.error(f"no rules for {', '.join(unknown)}. Known are: {', '.join(rules['platforms'])}")
    parts = [("Text complete", check_text(book)), ("Chapter marks", check_marks(book)), ("Metadata", check_data(book)),
             ("Rights", check_rights(book, today))]
    hand = []
    for key in book.get("platforms", []):
        rule = rules["platforms"][key]
        parts.append((rule["name"], check_platform(book, rule)))
        hand += [f"{rule['name']}: {x}" for x in rule.get("by_hand", [])]
        if book.get("ai_voice") and rule["ai_voice"] == "yes":
            hand.append(f"{rule['name']}: {rule['ai_note']}")
        hand.append(f"{rule['name']}: read the rules again at {' '.join(rule['sources'])}")
    for title, found in parts:
        print(f"{title}: {'ok' if not found else f'{len(found)} problems'}")
        for x in found:
            print(f"  PROBLEM: {x}")
    if hand:
        print("\nTo do by hand:")
        for x in hand:
            print(f"  - {x}")
        age = (today - datetime.date.fromisoformat(rules["checked"])).days
        print(f"\nThe rules were looked up on {rules['checked']}, {age} days ago."
              + (" That is too long. Look them up before you rely on this." if age > OLD else ""))
    total = sum(len(found) for _, found in parts)
    print(f"\n{total} problems")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
