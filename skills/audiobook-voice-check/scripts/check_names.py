#!/usr/bin/env python3
"""Measure every occurrence of a name and compare them with each other, syllable by syllable.

Finds a name that is stressed wrongly in one place and rightly everywhere else. Needs numpy and
praat-parselmouth. Finding the names in the recording needs faster-whisper, unless you give --places.
The names list needs a column "stress", for example 2/3: the second of three syllables.
The results are hints for the ear, not a verdict.
"""
import argparse
import csv
import difflib
import json
import os
import re
import sys

import numpy as np

STEP = 0.005
MARGIN = 0.12
BANDS = [100, 300, 500, 750, 1050, 1400, 1800, 2300, 2900, 3700, 5000, 7000]


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def words(text):
    return re.findall(r"\w+", text.lower())


def load_stress(path):
    """{name: (stressed syllable, number of syllables)} and the names without that information."""
    out, open_ = {}, []
    with open(safe_path(path), encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            name = (r.get("written") or "").strip()
            m = re.fullmatch(r"\s*(\d+)\s*/\s*(\d+)\s*", r.get("stress") or "")
            if name and m and 1 <= int(m[1]) <= int(m[2]) and int(m[2]) > 1:
                out[name] = int(m[1]), int(m[2])
            elif name:
                open_.append(name)
    return out, open_


def locate(text, heard, names):
    """Places of the names in one paragraph. heard: (word, start, end) from a recogniser.

    The script says where a name belongs, so a misspelled name is found as well.
    Returns (name, start, end), with None for a place that can't be told apart."""
    want, out = words(text), []
    spot = {}
    blocks = difflib.SequenceMatcher(None, want, [h[0] for h in heard], autojunk=False).get_opcodes()
    for op, i, j, k, m in blocks:
        for n in range(i, j):
            if op == "equal":
                spot[n] = k + n - i
            elif op == "replace" and j - i == m - k:
                spot[n] = k + n - i
    for name in names:
        parts = words(name)
        for i in range(len(want) - len(parts) + 1):
            if want[i:i + len(parts)] == parts:
                at = [spot.get(n) for n in range(i, i + len(parts))]
                out.append((name, None, None) if None in at else (name, heard[at[0]][1], heard[at[-1]][2]))
    return out


def dips(level, voiced, count):
    """Edges of `count` syllables, cut at the deepest dips of the level. None if there are too few."""
    if not voiced.any():
        return None
    on = np.nonzero(voiced & (level > level[voiced].max() - 20))[0]
    edges = [int(on[0]), int(on[-1]) + 1]
    for _ in range(count - 1):
        best = (3.0, None)
        for lo, hi in zip(edges, edges[1:]):
            # depth of a dip: down from the lower of the two peaks beside it
            left = np.maximum.accumulate(level[lo:hi])
            right = np.maximum.accumulate(level[lo:hi][::-1])[::-1]
            depth = np.minimum(left, right) - level[lo:hi]
            if depth.max() > best[0]:
                best = float(depth.max()), lo + int(np.argmax(depth))
        if best[1] is None:
            return None
        edges = sorted([*edges, best[1]])
    return edges


def syllables(level, pitch, edges):
    """(strong time in seconds, peak level, median pitch) per syllable, or [] if one has no voice.

    Strong time is how long a syllable stays within 10 dB of the loudest moment of the word."""
    voiced, out = pitch > 0, []
    inside = np.zeros(len(level), bool)
    inside[edges[0]:edges[-1]] = True
    if not (voiced & inside).any():
        return []
    top = level[voiced & inside].max()
    for lo, hi in zip(edges, edges[1:]):
        v = voiced[lo:hi]
        if not v.any():
            return []
        out.append((float((v & (level[lo:hi] > top - 10)).sum() * STEP), float(level[lo:hi][v].max()),
                    float(np.median(pitch[lo:hi][v]))))
    return out


def align(short, long):
    """Lay one word over a longer stretch, which may begin and end anywhere.

    Returns the mean distance and, for each frame of `short`, the matching frame of `long`."""
    d = np.sqrt(((short[:, None] - long[None]) ** 2).mean(2))
    n, m = d.shape
    cost = np.full((n, m), np.inf)
    back = np.zeros((n, m), int)
    cost[0] = d[0]
    for i in range(1, n):
        for j in range(m):
            # hold, step or skip one frame, each a little dearer than going along evenly
            options = [(cost[i - 1, j] + 0.5, j)]
            if j:
                options.append((cost[i - 1, j - 1], j - 1))
            if j > 1:
                options.append((cost[i - 1, j - 2] + 0.5, j - 2))
            value, back[i, j] = min(options)
            cost[i, j] = value + d[i, j]
    j = int(np.argmin(cost[-1]))
    total, path = cost[-1, j] / n, [j]
    for i in range(n - 1, 0, -1):
        j = back[i, j]
        path.append(j)
    return float(total), path[::-1]


def curves(sound, start, end):
    """Level of the vowel range, pitch and sound colour around one word, every 5 ms.

    Also returns the frames where the word is said to begin and end."""
    first, last = max(0, start - MARGIN), min(sound.duration, end + MARGIN)
    part = sound.extract_part(max(0, first - 0.05), min(sound.duration, last + 0.05), preserve_times=True)
    x, sr = part.values[0], part.sampling_frequency
    times = np.arange(first, last, STEP)
    index = np.clip(((times - part.xmin) * sr).astype(int), 0, len(x) - 1)
    f = np.fft.rfftfreq(len(x), 1 / sr)
    spectrum = np.fft.rfft(x)
    window = np.hanning(max(3, int(0.02 * sr)))

    def band(lo, hi):
        y = np.fft.irfft(spectrum * ((f >= lo) & (f < hi)), len(x)) ** 2
        return 10 * np.log10(np.maximum(np.convolve(y, window / window.sum(), "same")[index], 1e-12))

    colour = np.array([band(lo, hi) for lo, hi in zip(BANDS, BANDS[1:])]).T
    colour = np.maximum(colour, colour.max() - 50)
    f0 = part.to_pitch(STEP, 60, 500)
    pitch = np.nan_to_num(np.array([f0.get_value_at_time(t) for t in times]))
    return {"level": band(250, 4000), "pitch": pitch, "colour": colour,
            "from": int(round((start - first) / STEP)), "to": int(round((end - first) / STEP))}


def measure(shots, count, accepted):
    """Syllables of every occurrence of one name.

    Word times are only good to about 0.05 s. So the occurrence that resembles the others most is cut into
    syllables, and its edges are carried over to the others. Only accepted recordings serve as that pattern."""
    best = None
    for i, s in enumerate(shots):
        if not accepted[i] and any(accepted):
            continue
        cut = s["pitch"][s["from"]:s["to"]] > 0
        edges = dips(s["level"][s["from"]:s["to"]], cut, count)
        if edges is None:
            continue
        core = s["colour"][s["from"]:s["to"]][edges[0]:edges[-1]]
        fits = [align(core, o["colour"]) for o in shots]
        total = float(np.median([x[0] for n, x in enumerate(fits) if n != i and accepted[n]] or [0]))
        if best is None or total < best[0]:
            best = total, edges, fits
    if best is None:
        return [[] for _ in shots]
    _, edges, fits = best
    marks = [min(e - edges[0], edges[-1] - edges[0] - 1) for e in edges]
    out = []
    for s, (_, path) in zip(shots, fits):
        at = [path[m] for m in marks]
        out.append(syllables(s["level"], s["pitch"], [*at[:-1], at[-1] + 1]))
    return out


def features(found, stressed):
    """Strong time of the stressed syllable, and its level and pitch against the other syllables."""
    s = found[stressed - 1]
    rest = found[:stressed - 1] + found[stressed:]
    return {"ms": s[0] * 1000, "level": s[1] - max(r[1] for r in rest),
            "pitch": 12 * np.log2(s[2] / np.median([r[2] for r in rest]))}


def compare(rows, short, quiet, low):
    """Reasons per row (features, is a retake). Compared with the median of the others, retakes left out."""
    out = []
    for i, (r, _) in enumerate(rows):
        others = [x for n, (x, retake) in enumerate(rows) if n != i and not retake]
        if len(others) < 2:
            out.append([])
            continue
        mid = {k: float(np.median([x[k] for x in others])) for k in r}
        why = []
        if r["ms"] < mid["ms"] * short / 100:
            why.append(f"stressed syllable strong for {r['ms']:.0f} ms, others {mid['ms']:.0f}")
        if r["level"] < mid["level"] - quiet:
            why.append(f"stressed syllable {mid['level'] - r['level']:.1f} dB weaker than in the others")
        if r["pitch"] < mid["pitch"] - low:
            why.append(f"stressed syllable {mid['pitch'] - r['pitch']:.1f} semitones lower than in the others")
        out.append(why)
    return out


def find_places(a, names, folder):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("Install faster-whisper, or give the places with --places.")
    with open(safe_path(a.script), encoding="utf-8-sig") as f:
        script = json.load(f)
    model, out = None, []
    for p in script["paragraphs"]:
        inside = [n for n in names if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", p["text"])]
        if not inside:
            continue
        file = f"{p['id']}.wav"
        # an id comes from the script file and must not lead out of the folder
        path = safe_path(file, folder)
        if not os.path.exists(path):
            out += [(n, file, None, None, False) for n in inside]
            continue
        model = model or WhisperModel(a.model, device="auto", compute_type="int8")
        segments, _ = model.transcribe(path, language=a.language or script.get("language"), word_timestamps=True)
        heard = [(t, w.start, w.end) for s in segments for w in s.words for t in words(w.word)]
        out += [(n, file, s, e, False) for n, s, e in locate(p["text"], heard, inside)]
    return out


def read_places(path):
    out = []
    with open(safe_path(path), encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            s, e = (r["start_s"] or "").strip(), (r["end_s"] or "").strip()
            out.append((r["name"].strip(), r["file"].strip(), float(s) if s else None, float(e) if e else None,
                        bool((r.get("retake") or "").strip())))
    return out


def new_file(path, overwrite):
    """Path for a result. A file that is already there stops the script, unless the user said otherwise."""
    full = safe_path(path)
    if os.path.exists(full) and not overwrite:
        sys.exit(f"{path} exists already and was not changed. Choose a new name, or add --overwrite.")
    return full


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", nargs="?", help="reading script (JSON), not needed with --places")
    ap.add_argument("--names", required=True, help="CSV with the columns written and stress")
    ap.add_argument("--audio", required=True, help="folder with the recordings")
    ap.add_argument("--places", help="CSV with name;file;start_s;end_s;retake instead of speech recognition")
    ap.add_argument("--save", help="write the places that were found, to correct them or to add a retake")
    ap.add_argument("--language")
    ap.add_argument("--model", default="small", help="faster-whisper model name or folder")
    ap.add_argument("--short", type=float, default=60, help="percent of the usual strong time, higher finds more")
    ap.add_argument("--quiet", type=float, default=5, help="dB, lower finds more")
    ap.add_argument("--low", type=float, default=4, help="semitones, lower finds more")
    ap.add_argument("--overwrite", action="store_true", help="replace results that exist already")
    a = ap.parse_args()
    if bool(a.script) == bool(a.places):
        ap.error("give either the reading script or --places")
    if a.save:
        new_file(a.save, a.overwrite)
    stress, unknown = load_stress(a.names)
    if unknown:
        print("No stress given, not checked:", ", ".join(unknown))
    folder = safe_path(a.audio)
    places = read_places(a.places) if a.places else find_places(a, list(stress), folder)
    if a.save:
        with open(safe_path(a.save), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["name", "file", "start_s", "end_s", "retake"])
            w.writerows([(n, p, *("" if t is None else f"{t:.2f}" for t in (s, e)), "yes" if x else "")
                         for n, p, s, e, x in places])
    import parselmouth
    sounds, hints, by_ear = {}, 0, 0
    for name, (stressed, count) in stress.items():
        mine, shots, rows = [p for p in places if p[0] == name], [], []
        if not mine:
            continue
        print(f"\n{name}, stress on syllable {stressed} of {count}, {len(mine)} times")
        for _, file, start, end, retake in mine:
            if start is None or end is None:
                print(f"  {file}  not found in the recording, listen")
                by_ear += 1
                continue
            if file not in sounds:
                sounds = {file: parselmouth.Sound(safe_path(file, folder)).convert_to_mono()}
            shots.append((file, start, retake, curves(sounds[file], start, end)))
        measured = measure([x[3] for x in shots], count, [not x[2] for x in shots])
        for (file, start, retake, _), found in zip(shots, measured):
            if not found:
                print(f"  {file}  {start:.2f} s  the {count} syllables can't be told apart, listen")
                by_ear += 1
            else:
                rows.append((file, start, retake, features(found, stressed)))
        reasons = compare([(r[3], r[2]) for r in rows], a.short, a.quiet, a.low)
        for (file, start, retake, r), why in zip(rows, reasons):
            hints += bool(why)
            print(f"  {file}  {start:.2f} s  {r['ms']:.0f} ms, {r['level']:+.1f} dB, {r['pitch']:+.1f} semitones"
                  + ("  retake" if retake else "") + (f"  CHECK: {'; '.join(why)}" if why else ""))
        if sum(not r[2] for r in rows) < 3:
            print("  fewer than 3 recordings to compare with, listen to each")
            by_ear += len(rows)
    print(f"\n{len(places)} places, {hints} stand out, {by_ear} only by ear")
    return 1 if hints or by_ear else 0


if __name__ == "__main__":
    sys.exit(main())
