#!/usr/bin/env python3
"""Check a reading script and write a readable version. Standard library only."""
import argparse
import difflib
import json
import os
import re
import sys

TYPES = {"title", "narration", "speech", "verse"}


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def words(text):
    """Words only: punctuation, quotation marks and case do not count."""
    return re.findall(r"\w+", text.lower())


def open_quotes(text):
    """True if the quotation marks in the text don't come out even."""
    n = text.count
    low = n("\u201e")  # with a low opening mark, the high ones close
    high = n("\u201c") + n("\u201d") == low if low else n("\u201c") == n("\u201d")
    return not high or n("\u00bb") != n("\u00ab") or n('"') % 2 == 1


def check(script, source=None):
    errors, warnings = [], []
    paragraphs = script.get("paragraphs", [])
    if not paragraphs:
        return ["The script has no paragraphs."], warnings
    seen, stressed, everything = set(), 0, []
    for p in paragraphs:
        pid = str(p.get("id", "?"))
        text = p.get("text", "")
        if pid in seen:
            errors.append(f"{pid}: this id is used twice")
        seen.add(pid)
        if re.search(r"[\\/:]", pid):
            errors.append(f"{pid}: an id becomes a file name and can't contain / \\ or :")
        everything += words(text)
        if open_quotes(text):
            warnings.append(f"{pid}: quotation marks don't come out even. Check where the speech starts and ends.")
        parts = p.get("parts", [])
        if not parts:
            errors.append(f"{pid}: no parts")
        elif words(" ".join(x.get("text", "") for x in parts)) != words(text):
            errors.append(f"{pid}: the parts do not add up to the paragraph text")
        for x in parts:
            if x.get("type") not in TYPES:
                errors.append(f"{pid}: unknown part type {x.get('type')!r}")
            if x.get("type") == "speech" and not x.get("speaker"):
                errors.append(f"{pid}: speech without a speaker: {x.get('text', '')[:40]}")
        note = p.get("reading") or {}
        for field in ("pace", "sense"):
            if not note.get(field):
                errors.append(f"{pid}: reading note has no '{field}'")
        stressed += bool(note.get("stress"))
        flat = " ".join(words(text))
        for phrase in note.get("stress", []):
            if "*" not in phrase:
                warnings.append(f"{pid}: no *word* marked in stress phrase: {phrase}")
            if f" {' '.join(words(phrase))} " not in f" {flat} ":
                errors.append(f"{pid}: stress phrase is not in the text: {phrase}")
    if stressed > len(paragraphs) * 0.6:
        warnings.append(f"{stressed} of {len(paragraphs)} paragraphs have a stressed word. Keep the strongest ones.")
    if source is not None:
        a, b = words(source), everything
        for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op != "equal":
                errors.append(
                    f"wording differs from the source near '{' '.join(a[max(0, i - 4):i])}': "
                    f"source '{' '.join(a[i:j][:12])}', script '{' '.join(b[k:m][:12])}'")
    return errors, warnings


def markdown(script):
    out = [f"# Reading notes: {script.get('title', 'Untitled')}", ""]
    if script.get("overview"):
        out += [script["overview"], ""]
    if script.get("characters"):
        out += ["## Characters", ""]
        out += [f"- **{k}:** {v}" for k, v in script["characters"].items()] + [""]
    out += ["## Paragraphs", "", "The word between asterisks carries the sense and is lifted only slightly.", ""]
    for p in script["paragraphs"]:
        n = p.get("reading") or {}
        start = p["text"][:45] + ("..." if len(p["text"]) > 45 else "")
        line = f"**{p['id']}** ({start}) Pace: {n.get('pace', '?')}."
        if n.get("stress"):
            line += f" Stress: {'; '.join(n['stress'])}."
        line += f" {n.get('sense', '')}"
        if n.get("watch"):
            line += f" Watch: {'; '.join(n['watch'])}"
        out += [line, ""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script", help="reading script (JSON)")
    ap.add_argument("--source", help="original text, to prove that no word changed")
    ap.add_argument("--markdown", help="write readable notes to this file")
    a = ap.parse_args()
    with open(safe_path(a.script), encoding="utf-8-sig") as f:
        script = json.load(f)
    source = None
    if a.source:
        with open(safe_path(a.source), encoding="utf-8-sig") as f:
            source = f.read()
    errors, warnings = check(script, source)
    for w in warnings:
        print("note: ", w)
    for e in errors:
        print("ERROR:", e)
    if a.markdown:
        with open(safe_path(a.markdown), "w", encoding="utf-8") as f:
            f.write(markdown(script))
        print("Notes written to", a.markdown)
    print(f"{len(script.get('paragraphs', []))} paragraphs, {len(errors)} errors, {len(warnings)} notes"
          + ("" if a.source else " (wording not compared, no --source given)"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
