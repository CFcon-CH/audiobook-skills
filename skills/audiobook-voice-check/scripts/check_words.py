#!/usr/bin/env python3
"""Compare recordings with the script, word by word.

Transcribing needs faster-whisper. With --transcripts only the standard library is used.
"""
import argparse
import difflib
import json
import os
import re
import sys


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def words(text):
    return re.findall(r"\w+", text.lower())


def compare(expected, heard):
    """Differences as (index in heard, expected words, heard words)."""
    out = []
    for op, i, j, k, m in difflib.SequenceMatcher(None, expected, heard, autojunk=False).get_opcodes():
        # a compound written in two words is no difference
        if op != "equal" and "".join(expected[i:j]) != "".join(heard[k:m]):
            out.append((k, expected[i:j], heard[k:m], expected[max(0, i - 3):i]))
    return out


def transcribe(model, path, language):
    segments, _ = model.transcribe(path, language=language, word_timestamps=True)
    heard, times = [], []
    for s in segments:
        for w in s.words:
            for token in words(w.word):
                heard.append(token)
                times.append(w.start)
    return heard, times


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--audio", help="folder with <id>.wav")
    ap.add_argument("--transcripts", help="folder with <id>.txt")
    ap.add_argument("--language")
    ap.add_argument("--model", default="small", help="faster-whisper model name or folder")
    a = ap.parse_args()
    if bool(a.audio) == bool(a.transcripts):
        ap.error("give either --audio or --transcripts")
    with open(safe_path(a.script), encoding="utf-8-sig") as f:
        script = json.load(f)
    model = None
    if a.audio:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            sys.exit("Install faster-whisper, or use --transcripts.")
        model = WhisperModel(a.model, device="auto", compute_type="int8")
    folder = safe_path(a.audio or a.transcripts)
    total, missing = 0, []
    for p in script["paragraphs"]:
        # an id comes from the script file and must not lead out of the folder
        path = safe_path(str(p["id"]) + (".wav" if a.audio else ".txt"), folder)
        if not os.path.exists(path):
            missing.append(str(p["id"]))
            continue
        if a.audio:
            heard, times = transcribe(model, path, a.language or script.get("language"))
        else:
            with open(path, encoding="utf-8-sig") as f:
                heard = words(f.read())
            times = []
        for k, want, got, before in compare(words(p["text"]), heard):
            total += 1
            at = f"{times[min(k, len(times) - 1)]:.1f} s" if times else f"word {k + 1}"
            print(f"{p['id']}  {at}  after '{' '.join(before)}': "
                  f"script '{' '.join(want) or '-'}', heard '{' '.join(got) or '-'}'")
    if missing:
        print("Not checked, file missing:", ", ".join(missing))
    print(f"{len(script['paragraphs']) - len(missing)} paragraphs checked, {total} differences")
    return 1 if total or missing else 0


if __name__ == "__main__":
    sys.exit(main())
