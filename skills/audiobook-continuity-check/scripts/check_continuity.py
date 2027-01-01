#!/usr/bin/env python3
"""Compare the volumes of a series: names, voices, directions, characters, sound of the narrator, motifs.

Needs the skill audiobook-voice-check beside this one, with numpy, scipy and praat-parselmouth, to measure
recordings. Without recordings the standard library is enough.
"""
import argparse
import csv
import importlib
import json
import os
import re
import sys

ENOUGH = 10  # paragraphs, fewer say little about a narrator


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def open_text(path):
    """A text file of the project, with or without a byte order mark. The line ends stay as the CSV reader needs them."""
    return open(safe_path(path), encoding="utf-8-sig", newline="")


def read_json(path):
    with open_text(path) as f:
        return json.load(f)


def read_rows(path):
    with open_text(path) as f:
        return [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f, delimiter=";")]


def load_volumes(series):
    out = []
    for v in series["volumes"]:
        names = {r["written"]: r for path in v.get("names", []) for r in read_rows(path) if r.get("written")}
        script = read_json(v["script"])
        config = read_json(v["config"]) if v.get("config") else {}
        out.append({"name": v["name"], "script": script, "config": config, "names": names, "audio": v.get("audio"),
                    "music": read_rows(v["music"]) if v.get("music") else [],
                    "narrator": v.get("narrator") or config.get("voice_id") or "narrator",
                    "text": "\n".join(p["text"] for p in script["paragraphs"])})
    return out


def first_use(volumes, pick):
    """Compare pick(volume) = {key: value} with the first volume that has the key.
    Yields (key, first volume, its value, other volume, other value)."""
    seen = {}
    for v in volumes:
        for key, value in pick(v).items():
            if key not in seen:
                seen[key] = v["name"], value
            elif value != seen[key][1]:
                yield key, *seen[key], v["name"], value


def names(volumes):
    """Names that are spoken or stressed differently, and names that a later volume uses but does not list."""
    out = []
    groups = {}
    for v in volumes:
        groups.setdefault(v["narrator"], []).append(v)
    # a spelling that helps one voice may not suit another, the stress is the same for all
    for group in groups.values():
        for key, a, x, b, y in first_use(group, lambda v: {n: r["spoken"] for n, r in v["names"].items() if r.get("spoken")}):
            out.append(f"{b}: {key} is written '{y}' for the voice, in {a} '{x}'")
    for key, a, x, b, y in first_use(volumes, lambda v: {n: r["stress"] for n, r in v["names"].items() if r.get("stress")}):
        out.append(f"{b}: {key} has the stress {y}, in {a} {x}")
    known = {}
    for v in volumes:
        for name, where in known.items():
            if name not in v["names"] and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", v["text"]):
                out.append(f"{v['name']}: {name} occurs in the text but not in the names list, {where} has it")
        for name in v["names"]:
            known.setdefault(name, v["name"])
    return out


def setup(volumes):
    """Voice, model, settings and directions. Compared within one narrator, characters across all."""
    def voice(v):
        c = v["config"]
        keys = ("voice_id", "model", "settings", "narration", "verse")
        return {(v["narrator"], k): c[k] for k in keys if k in c}
    out = [f"{b}: {key[1]} is {json.dumps(y, ensure_ascii=False)}, in {a} {json.dumps(x, ensure_ascii=False)}"
           for key, a, x, b, y in first_use(volumes, voice)]
    for what, pick in (("direction", lambda v: v["config"].get("speakers", {})),
                       ("description", lambda v: v["script"].get("characters", {}))):
        out += [f"{b}: the {what} of {key} is '{y}', in {a} '{x}'" for key, a, x, b, y in first_use(volumes, pick)]
    return out


def motifs(volumes, known):
    """Musical motifs against the list of the series."""
    out, used = [], set()
    for v in volumes:
        for row in v["music"]:
            name = row.get("motif", "")
            used.add(name)
            if name not in known:
                out.append(f"{v['name']}: the motif {name!r} at {row.get('start_s', '?')} s is not in the list of the series")
                continue
            for field in ("key", "bpm", "instrument"):
                want, got = str(known[name].get(field, "")), row.get(field, "")
                if want and got and want != got:
                    out.append(f"{v['name']}: {name} at {row.get('start_s', '?')} s has {field} {got}, the series {want}")
    if any(v["music"] for v in volumes):
        out += [f"The motif {name!r} is never used" for name in known if name not in used]
    return out


def sibling(name):
    """A script of audiobook-voice-check. It measures, so that nothing is measured in two ways."""
    here = os.path.dirname(os.path.abspath(__file__))
    folder = os.path.join(here, "..", "..", "audiobook-voice-check", "scripts")
    if not os.path.isdir(folder):
        sys.exit("To measure recordings, put the skill audiobook-voice-check beside this one, or use --no-sound.")
    if folder not in sys.path:
        sys.path.append(folder)
    return importlib.import_module(name)


def measure(path, letters):
    """{measure: value} of one paragraph, or None if it is too short."""
    import numpy as np
    x, rate = sibling("sound").read(path)
    level, seconds = sibling("check_balance").measure(x / 32768, rate)
    if level is None or seconds < 1.5 or letters < 60:
        return None
    _, pitch = sibling("check_pitch").track(path)
    voiced = pitch[pitch > 0]
    if len(voiced) < 50:
        return None
    low, high = np.percentile(voiced, (10, 90))
    spectrum = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / rate)
    band = lambda a, b: spectrum[(f >= a) & (f < b)].sum() + 1e-9
    return {"level in dB": level, "pace in letters per second": letters / seconds,
            "pitch in semitones above 100 Hz": float(12 * np.log2(np.median(voiced) / 100)),
            "melody in semitones": float(12 * np.log2(high / low)),
            "brightness in dB": float(10 * np.log10(band(2000, 8000) / band(100, 1000)))}


def narration(script):
    """Paragraphs in which only the narrator speaks. Characters may sound different on purpose."""
    return [p for p in script["paragraphs"]
            if all(x["type"] == "narration" for x in p.get("parts") or [{"type": "narration"}])]


def listen(volume):
    """Measures of all narrated paragraphs: {measure: [values]}, and how many there are."""
    folder, rows = safe_path(volume["audio"]), []
    for p in narration(volume["script"]):
        path = safe_path(f"{p['id']}.wav", folder)
        if os.path.exists(path):
            found = measure(path, len(re.findall(r"\w", p["text"])))
            rows += [found] if found else []
    return {k: [r[k] for r in rows] for k in (rows[0] if rows else {})}, len(rows)


def sound(volumes):
    """Median of each volume against the spread inside the first volume of the same narrator."""
    import numpy as np
    out, first = [], {}
    for v in volumes:
        if not v["audio"]:
            continue
        values, count = listen(v)
        print(f"\n{v['name']}, {v['narrator']}, {count} paragraphs of narration")
        if count < ENOUGH:
            print(f"  fewer than {ENOUGH} can be measured, listen yourself")
            continue
        for k, x in values.items():
            middle = float(np.median(x))
            if v["narrator"] not in first:
                print(f"  {k}: {middle:.1f} (from {np.percentile(x, 10):.1f} to {np.percentile(x, 90):.1f})")
                continue
            name, base = first[v["narrator"]]
            low, high = np.percentile(base[k], (10, 90))
            print(f"  {k}: {middle:.1f}")
            if not low <= middle <= high:
                out.append(f"{v['name']}: {k} is {middle:.1f}, in {name} it lies between {low:.1f} and {high:.1f}")
        first.setdefault(v["narrator"], (v["name"], values))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("series", help="list of the volumes (JSON)")
    ap.add_argument("--no-sound", action="store_true", help="don't measure the recordings")
    a = ap.parse_args()
    series = read_json(a.series)
    volumes = load_volumes(series)
    accepted = set(series.get("accepted", []))
    total = 0
    parts = [("Names", names(volumes)), ("Voice, directions, characters", setup(volumes)),
             ("Motifs", motifs(volumes, series.get("motifs", {})))]
    if not a.no_sound:
        parts.append(("Sound of the narrator", sound(volumes)))
    for title, found in parts:
        left = [x for x in found if x not in accepted]
        total += len(left)
        print(f"\n{title}: {len(left)} differences" + (f", {len(found) - len(left)} accepted" if len(found) > len(left) else ""))
        for x in left:
            print(f"  {x}")
    print(f"\n{len(volumes)} volumes compared, {total} differences")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
