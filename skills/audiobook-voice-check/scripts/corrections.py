#!/usr/bin/env python3
"""Keep the user's corrections in one book for all stories, and hold every new text and recording against it.

  add     write down a correction: what was wrong, what is right and why, in the user's own words
  find    list every place of a reading script where a correction applies, before it is recorded
  listen  cut those places, and the phrases marked as unsure, out of a recording into one short file

add and find use the standard library only. listen needs numpy, praat-parselmouth and faster-whisper.
"""
import argparse
import csv
import json
import os
import re
import sys

from check_words import safe_path, words

COLUMNS = ["number", "kind", "written", "wrong", "right", "why", "fix", "words", "take", "start_s", "end_s"]
BEFORE, AFTER = 2.5, 1.5  # seconds around a phrase, because stress is only heard in its sentence


def load(path):
    full = safe_path(path)
    if not os.path.exists(full):
        return []
    with open(full, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        if not set(COLUMNS) <= set(reader.fieldnames or []):
            sys.exit(f"{path} is not a correction book with {';'.join(COLUMNS)}. It was not changed.")
        return list(reader)


def load_script(path):
    with open(safe_path(path), encoding="utf-8-sig") as f:
        return json.load(f)


def phrases(text, entry):
    """The passages of a text that an entry speaks about, as they are written there.

    A word is also found with a short ending. A stressed phrase has to be the same."""
    want, tokens = words(entry["written"]), list(re.finditer(r"\w+", text))
    have, out = [t[0].lower() for t in tokens], []
    for i in range(len(have) - len(want) + 1 if want else 0):
        *first, last = have[i:i + len(want)]
        ending = last[len(want[-1]):] if last.startswith(want[-1]) else None
        if first == want[:-1] and ending is not None and len(ending) <= (2 if entry["kind"] == "word" else 0):
            out.append(text[tokens[i].start():tokens[i + len(want) - 1].end()])
    return out


def find(script, book):
    """(paragraph, entry, phrase, is it noted under watch?) for every place where an entry applies.

    The spelling of a word is settled once for the whole text. A stress has to be noted at each place."""
    out = []
    notes = [" ".join((p.get("reading") or {}).get("watch", [])) for p in script["paragraphs"]]
    for p, watch in zip(script["paragraphs"], notes):
        for e in (x for x in book if x["kind"] != "rule"):
            noted = re.search(rf"(?<!\w){re.escape(e['number'])}(?!\w)",
                              " ".join(notes) if e["kind"] == "word" else watch) is not None
            out += [(p, e, phrase, noted) for phrase in phrases(p["text"], e)]
    return out


def command_add(a):
    book = load(a.book)
    if a.take and not os.path.exists(safe_path(a.take)):
        sys.exit(f"{a.take} does not exist.")
    if a.take and (a.start is None or a.end is None or not 0 <= a.start < a.end):
        sys.exit("With --take, say where in it the accepted sentence begins and ends: --start and --end.")
    number = f"C{max((int(e['number'][1:]) for e in book), default=0) + 1}"
    book.append({"number": number, "kind": a.kind, "written": a.written, "wrong": a.wrong, "right": a.right,
                 "why": a.why, "fix": a.fix, "words": a.words, "take": a.take or "",
                 "start_s": "" if a.start is None else a.start, "end_s": "" if a.end is None else a.end})
    full = safe_path(a.book)
    with open(full + ".new", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(dict.fromkeys([*book[0], *COLUMNS])), delimiter=";")
        w.writeheader()
        w.writerows(book)
    os.replace(full + ".new", full)
    print(f"{number} added to {a.book}")
    return 0


def command_find(a):
    book = load(a.book)
    places = find(load_script(a.script), book)
    for p, e, phrase, noted in places:
        print(f"{p['id']}  {e['number']}  {phrase}: {e['right']}" + ("" if noted else "  NOT IN watch"))
    print("\nReasons to keep in mind for the whole text:")
    for e in book:
        print(f"{e['number']}  {e['kind']}  {e['written']}: {e['right']}. Why: {e['why']}"
              + (f". What helped: {e['fix']}" if e["fix"] else ""))
    missing = sum(not noted for *_, noted in places)
    print(f"\n{len(places)} places for {len(book)} corrections, {missing} not noted under watch")
    return 1 if missing else 0


def to_hear(script, book):
    """{paragraph id: (text, [(phrase, reason, entry or None)])}"""
    out = {}
    for p, e, phrase, _ in find(script, book):
        out.setdefault(str(p["id"]), (p["text"], []))[1].append((phrase, f"{e['number']}: {e['right']}", e))
    for p in script["paragraphs"]:
        for phrase in (p.get("reading") or {}).get("unsure", []):
            out.setdefault(str(p["id"]), (p["text"], []))[1].append((phrase, f"unsure: {phrase}", None))
    return out


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


class Tape:
    """One sound made of excerpts and pauses."""

    def __init__(self):
        self.parts, self.rate, self.length = [], None, 0.0

    def add(self, sound, start, end, pause):
        import numpy as np
        part = sound.extract_part(max(0, start), min(sound.duration, end))
        self.rate = self.rate or part.sampling_frequency
        if part.sampling_frequency != self.rate:
            part = part.resample(self.rate)
        at = self.length
        self.parts += [part.values[0], np.zeros(int(pause * self.rate))]
        self.length = sum(len(x) for x in self.parts) / self.rate
        return at

    def save(self, path):
        import numpy as np
        import parselmouth
        parselmouth.Sound(np.concatenate(self.parts), self.rate).save(path, "WAV")


def command_listen(a):
    import parselmouth
    from check_names import locate, new_file
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("Install faster-whisper.")
    target, folder = new_file(a.out, a.overwrite), safe_path(a.audio)
    script = load_script(a.script)
    model, tape, missing = None, Tape(), 0
    for pid, (text, wanted) in to_hear(script, load(a.book)).items():
        # an id comes from the script file and must not lead out of the folder
        path = safe_path(pid + ".wav", folder)
        if not os.path.exists(path):
            print(f"{pid}  file missing")
            missing += len(wanted)
            continue
        model = model or WhisperModel(a.model, device="auto", compute_type="int8")
        segments, _ = model.transcribe(path, language=a.language or script.get("language"), word_timestamps=True)
        heard = [(t, w.start, w.end) for s in segments for w in s.words for t in words(w.word)]
        sound = parselmouth.Sound(path).convert_to_mono()
        keys = [" ".join(words(w[0])) for w in wanted]
        found, seen = locate(text, heard, dict.fromkeys(keys)), []
        for key, (_, reason, entry) in zip(keys, wanted):
            # the second time an entry meets the same phrase, it means its second place in the paragraph
            mine = [x[1:] for x in found if x[0] == key]
            start, end = mine[seen.count((key, reason))] if seen.count((key, reason)) < len(mine) else (None, None)
            seen.append((key, reason))
            if start is None:
                print(f"{pid}  not found in the recording, listen yourself: {reason}")
                missing += 1
                continue
            accepted = entry and entry["take"]
            at = tape.add(sound, start - BEFORE, end + AFTER, 0.5 if accepted else 1.5)
            line = f"{clock(at)}  {pid} at {start:.1f} s  {reason}"
            if accepted:
                known = parselmouth.Sound(safe_path(accepted)).convert_to_mono()
                line += f"  (accepted: {clock(tape.add(known, float(entry['start_s']), float(entry['end_s']), 1.5))})"
            print(line)
    if tape.parts:
        tape.save(target)
        print(f"{a.out}: {clock(tape.length)} to listen to")
    print(f"{missing} places missing")
    return 1 if missing else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="write down one correction")
    add.add_argument("--kind", required=True, choices=["word", "stress", "rule"],
                     help="word: how a word is spoken. stress: which word of a phrase carries the weight. rule: for the whole reading")
    add.add_argument("--written", required=True, help="the word or phrase as it stands in the text, for a rule its subject")
    for name, text in (("wrong", "what was heard"), ("right", "how it has to sound"),
                       ("why", "the reason in the sense of the text or the origin of the word"),
                       ("words", "what the user said, in their own words, with the date")):
        add.add_argument(f"--{name}", required=True, help=text)
    add.add_argument("--fix", default="", help="what made the voice say it rightly")
    add.add_argument("--take", help="accepted recording")
    add.add_argument("--start", type=float, help="seconds, where the accepted sentence begins")
    add.add_argument("--end", type=float, help="seconds, where it ends")
    look = sub.add_parser("find", help="places of a new text where a correction applies")
    hear = sub.add_parser("listen", help="one file with the places that need an ear")
    for p in (look, hear):
        p.add_argument("script", help="reading script (JSON)")
    hear.add_argument("--audio", required=True, help="folder with <id>.wav")
    hear.add_argument("--out", required=True, help="WAV to write")
    hear.add_argument("--language")
    hear.add_argument("--model", default="small", help="faster-whisper model name or folder")
    hear.add_argument("--overwrite", action="store_true", help="replace a result that exists already")
    for p in (add, look, hear):
        p.add_argument("--book", default="corrections.csv", help="the correction book, one for all stories")
    a = ap.parse_args()
    return {"add": command_add, "find": command_find, "listen": command_listen}[a.command](a)


if __name__ == "__main__":
    sys.exit(main())
