#!/usr/bin/env python3
"""Measure every occurrence of a name and compare them with each other, syllable by syllable.

Finds a name that is stressed wrongly in one place and rightly everywhere else. Needs numpy and
praat-parselmouth. Finding the names in the recording needs faster-whisper, unless you give --places.
The names list needs a column "stress", for example 2/3: the second of three syllables.
With --yardstick, every place is measured against accepted recordings of the same name by the same
narrator, also from earlier books. keep_names.py collects them.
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
ENOUGH = 3  # recordings of a name that make a yardstick
SHORTEST = 0.04  # seconds. If the stressed syllable is usually shorter, its length says nothing
LIFT = 2  # semitones. If the voice rises that much on the right syllable, the stress can be heard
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
    column = np.arange(m)
    for i in range(1, n):
        # skip, step or hold one frame. Going along evenly is the cheapest
        options = np.full((3, m), np.inf)
        options[0, 2:] = cost[i - 1, :-2] + 0.5
        options[1, 1:] = cost[i - 1, :-1]
        options[2] = cost[i - 1] + 0.5
        pick = options.argmin(0)
        back[i] = column - 2 + pick
        cost[i] = options[pick, column] + d[i]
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


def as_good_as(r, fine):
    """Is a place no weaker than one that the user has heard and found right? Small differences don't count."""
    return r["ms"] >= 0.9 * fine["ms"] and r["level"] >= fine["level"] - 1 and r["pitch"] >= fine["pitch"] - 1


def against_yardstick(rows, short, quiet, low, confirmed=()):
    """Like compare, but the accepted recordings come from other sentences and other books.

    There one value alone often differs without any fault, so two have to agree. confirmed: the values of
    the recordings in which the user has judged the name itself."""
    return [why if len(why) > 1 and r["pitch"] < LIFT and not any(as_good_as(r, c) for c in confirmed) else []
            for (r, _), why in zip(rows, compare(rows, short, quiet, low))]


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


def read_yardstick(folder):
    """The accepted recordings of one narrator. The last value says if the user judged the name itself."""
    path = os.path.join(folder, "yardstick.csv")
    with open(safe_path(path), encoding="utf-8-sig", newline="") as f:
        levels = [(r.get("level") or "").strip() == "confirmed" for r in csv.DictReader(f, delimiter=";")]
    return [(*p[:4], sure) for p, sure in zip(read_places(path), levels)]


def new_file(path, overwrite):
    """Path for a result. A file that is already there stops the script, unless the user said otherwise."""
    full = safe_path(path)
    if os.path.exists(full) and not overwrite:
        sys.exit(f"{path} exists already and was not changed. Choose a new name, or add --overwrite.")
    return full


def cut_out(places, folder, source):
    """Curves of every place whose time is known: (place, curves, where it comes from)"""
    import parselmouth
    out, file, sound = [], None, None
    for p in places:
        if p[2] is None or p[3] is None:
            continue
        if p[1] != file:
            file, sound = p[1], parselmouth.Sound(safe_path(p[1], folder)).convert_to_mono()
        out.append((p, curves(sound, p[2], p[3]), source))
    return out


def verdicts(measured, a):
    """Reasons for each measured place, and how it was compared.

    measured: (place, features, source). The yardstick is used alone if it is large enough. If not, it joins
    the other occurrences in this book."""
    usual = [m[1]["ms"] for m in measured if m[2] == "yardstick"]
    if len(usual) < ENOUGH:
        rows = [(m[1], m[2] == "book" and m[0][4]) for m in measured]
        few = sum(not x for _, x in rows) < ENOUGH
        return compare(rows, a.short, a.quiet, a.low), "few" if few else "book"
    if np.median(usual) < SHORTEST * 1000:
        return [[] for _ in measured], "short"
    rows = [(m[1], m[2] != "yardstick") for m in measured]
    confirmed = [m[1] for m in measured if m[2] == "yardstick" and m[0][4]]
    return against_yardstick(rows, a.short, a.quiet, a.low, confirmed), "yardstick"


NOTES = {
    "few": "fewer than 3 recordings to compare with, listen to each",
    "short": "the stressed syllable of this name is usually too short to be measured, listen to each",
}


def check_name(name, stress, places, folder, kept, a):
    """Report on one name. Returns the places that stand out and the number of places left for the ear."""
    stressed, count = stress
    print(f"\n{name}, stress on syllable {stressed} of {count}, {len(places)} times")
    lost = [p for p in places if p[2] is None or p[3] is None]
    for p in lost:
        print(f"  {p[1]}  not found in the recording, listen")
    by_ear = len(lost)
    shots = cut_out(kept, a.yardstick, "yardstick") + cut_out(places, folder, "book")
    # the yardstick alone serves as the pattern, if there is one
    trusted = [src == "yardstick" if kept else not p[4] for p, _, src in shots]
    measured = []
    for (p, _, src), found in zip(shots, measure([x[1] for x in shots], count, trusted)):
        if found:
            measured.append((p, features(found, stressed), src))
        elif src == "book":
            print(f"  {p[1]}  {p[2]:.2f} s  the {count} syllables can't be told apart, listen")
            by_ear += 1
    reasons, how = verdicts(measured, a)
    marked, mine = [], 0
    for (p, r, src), why in zip(measured, reasons):
        if src == "yardstick":
            continue
        mine += 1
        if why:
            marked.append(p)
        print(f"  {p[1]}  {p[2]:.2f} s  {r['ms']:.0f} ms, {r['level']:+.1f} dB, {r['pitch']:+.1f} semitones"
              + ("  retake" if p[4] else "") + (f"  CHECK: {'; '.join(why)}" if why else ""))
    if a.yardstick and how in ("few", "book"):
        print("  the yardstick has fewer than 3 usable recordings of this name, so this book was compared with itself")
    if marked and how == "yardstick" and not kept[0][4]:
        print("  the user has never judged the best example of this name. Play it to them first, it may be the wrong one")
    if how in NOTES:
        print("  " + NOTES[how])
        by_ear += mine
    return marked, by_ear


def listening_file(path, marked, folder, kept, yardstick):
    """Each marked place in its sentence, a short pause, then the first recording of the yardstick"""
    import parselmouth
    parts, rate = [], None
    for name, file, start, end, _ in marked:
        sound = parselmouth.Sound(safe_path(file, folder)).convert_to_mono()
        rate = rate or sound.sampling_frequency
        parts += [sound.extract_part(max(0, start - 1), min(sound.duration, end + 0.7)), 0.5]
        first = next((k for k in kept if k[0] == name), None)
        if first:
            parts += [parselmouth.Sound(safe_path(first[1], yardstick)).convert_to_mono(), 1.2]
    sounds = [parselmouth.Sound(np.zeros(int(p * rate)), rate) if isinstance(p, float) else
              p if p.sampling_frequency == rate else p.resample(rate) for p in parts]
    parselmouth.Sound(np.concatenate([x.values[0] for x in sounds]), rate).save(path, "WAV")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", nargs="?", help="reading script (JSON), not needed with --places")
    ap.add_argument("--names", required=True, help="CSV with the columns written and stress")
    ap.add_argument("--audio", required=True, help="folder with the recordings")
    ap.add_argument("--places", help="CSV with name;file;start_s;end_s;retake instead of speech recognition")
    ap.add_argument("--save", help="write the places that were found, to correct them or to add a retake")
    ap.add_argument("--yardstick", help="folder with accepted recordings of this narrator, see keep_names.py")
    ap.add_argument("--listen", help="write a WAV with each marked place, followed by the yardstick")
    ap.add_argument("--language")
    ap.add_argument("--model", default="small", help="faster-whisper model name or folder")
    ap.add_argument("--short", type=float, default=60, help="percent of the usual strong time, higher finds more")
    ap.add_argument("--quiet", type=float, default=5, help="dB, lower finds more")
    ap.add_argument("--low", type=float, default=4, help="semitones, lower finds more")
    ap.add_argument("--overwrite", action="store_true", help="replace results that exist already")
    a = ap.parse_args()
    if bool(a.script) == bool(a.places):
        ap.error("give either the reading script or --places")
    for path in filter(None, (a.save, a.listen)):
        new_file(path, a.overwrite)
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
    kept = read_yardstick(a.yardstick) if a.yardstick else []
    marked, by_ear = [], 0
    for name, how in stress.items():
        mine = [p for p in places if p[0] == name]
        if mine:
            found, ear = check_name(name, how, mine, folder, [k for k in kept if k[0] == name], a)
            marked += found
            by_ear += ear
    print(f"\n{len(places)} places, {len(marked)} stand out, {by_ear} only by ear")
    if marked:
        print("Play the marked places to the user. Don't record anything again before they have heard them.")
    if a.listen and marked:
        listening_file(safe_path(a.listen), marked, folder, kept, a.yardstick)
        print(f"{a.listen}: {len(marked)} places to listen to")
    return 1 if marked or by_ear else 0


if __name__ == "__main__":
    sys.exit(main())
