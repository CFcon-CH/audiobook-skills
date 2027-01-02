#!/usr/bin/env python3
"""Check a reading script and write a readable version. Standard library only."""
import argparse
import bisect
import collections
import csv
import difflib
import json
import os
import re
import sys

TYPES = {"title", "narration", "speech", "verse"}
STRENGTHS = ("moving", "heartrending")
FIELDS = ["paragraph", "kind", "after", "source", "script", "approved"]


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


def tokens(text):
    """Words as they are written, each with the characters that follow it. Line breaks count as spaces."""
    text = re.sub(r"\s+", " ", text).strip()
    return [("", re.match(r"\W*", text)[0])] + re.findall(r"(\w+)(\W*)", text)


def differences(old, new):
    """Every change as (number of the word in new, kind, words before it, old form, new form)."""
    a, b = tokens(old), tokens(new)
    raw = lambda t: "".join(w + gap for w, gap in t).strip()
    plain = lambda t: [w.lower() for w, _ in t]
    out = []
    for op, i, j, k, m in difflib.SequenceMatcher(None, plain(a), plain(b), autojunk=False).get_opcodes():
        if op != "equal":
            out.append((k, "wording", raw(a[max(0, i - 4):i]), raw(a[i:j]), raw(b[k:m])))
            continue
        for n in range(j - i):
            (word, gap), (word2, gap2) = a[i + n], b[k + n]
            before = raw(a[max(0, i + n - 4):i + n])
            if word != word2:
                out.append((k + n, "case", before, word, word2))
            if gap.strip() != gap2.strip() or bool(gap) != bool(gap2):
                # with the word on the left, because a lone comma says little
                out.append((k + n, "punctuation", before, (word + gap).strip(), (word2 + gap2).strip()))
    return out


def compare(script, source=None):
    """Changes against the source, and parts that don't say exactly what their paragraph says.
    Each is (paragraph, kind, words before it, source, script)."""
    out, paragraphs = [], script.get("paragraphs", [])
    if source is not None:
        ends, total = [], 1
        for p in paragraphs:
            total += len(tokens(p.get("text", ""))) - 1
            ends.append(total)
        for at, *rest in differences(source, "\n".join(p.get("text", "") for p in paragraphs)):
            n = min(bisect.bisect_right(ends, at), len(ends) - 1)
            out.append((str(paragraphs[n].get("id", "?")), *rest))
    for p in paragraphs:
        text, parts = p.get("text", ""), " ".join(x.get("text", "") for x in p.get("parts", []))
        if words(parts) != words(text):
            continue  # reported as an error of its own
        for _, kind, *rest in differences(text, parts):
            # the space between two parts is not part of the text
            if re.sub(r"\s", "", rest[1]) != re.sub(r"\s", "", rest[2]):
                out.append((str(p.get("id", "?")), f"{kind} in parts", *rest))
    return out


def unapproved(changes, rows):
    """Changes that no row of the list approves.

    A row holds for one place. With * as its paragraph it holds everywhere, for case and punctuation."""
    cell = lambda r, f: (r.get(f) or "").strip()
    yes = [r for r in rows if cell(r, "approved").lower() == "yes"]
    once = collections.Counter(tuple(cell(r, f) for f in FIELDS[:-1]) for r in yes)
    everywhere = [(cell(r, "source"), cell(r, "script")) for r in yes if cell(r, "paragraph") == "*" and cell(r, "source")]
    left = []
    for change in changes:
        text = change[3]
        for old, new in everywhere:
            text = text.replace(old, new)
        if once[change]:
            once[change] -= 1
        elif change[1].startswith("wording") or text != change[4]:
            left.append(change)
    return left


def open_quotes(text):
    """True if the quotation marks in the text don't come out even."""
    n = text.count
    low = n("\u201e")  # with a low opening mark, the high ones close
    high = n("\u201c") + n("\u201d") == low if low else n("\u201c") == n("\u201d")
    return not high or n("\u00bb") != n("\u00ab") or n('"') % 2 == 1


def feelings(script):
    """Every part that is marked as a moving passage, with the id of its paragraph."""
    return [(str(p.get("id", "?")), x) for p in script.get("paragraphs", []) for x in p.get("parts", []) if x.get("feeling")]


def check_feelings(script):
    """The search for moving passages is not optional, and each find needs a suggestion, a reason and a choice."""
    errors, warnings = [], []
    if script.get("feelings_checked") is not True:
        errors.append("The text was not searched for moving passages. Do it, then set feelings_checked to true.")
    found = feelings(script)
    for pid, x in found:
        f = x["feeling"]
        if x.get("type") not in ("speech", "verse"):
            errors.append(f"{pid}: only speech and verse can be moving, the narrator stays calm: {x.get('text', '')[:40]}")
            continue
        if f.get("suggested") not in STRENGTHS or not f.get("why"):
            errors.append(f"{pid}: a moving passage needs 'suggested' ({' or '.join(STRENGTHS)}) and 'why'")
        if not f.get("strength"):
            warnings.append(f"{pid}: the user has not chosen a strength yet, suggested {f.get('suggested')}: {x.get('text', '')[:40]}")
        elif f["strength"] not in (*STRENGTHS, "calm"):
            errors.append(f"{pid}: unknown strength {f['strength']!r}")
    strong = {pid for pid, x in found if x["feeling"].get("strength") in STRENGTHS}
    if len(strong) > 3 and len(strong) > len(script["paragraphs"]) / 3:
        warnings.append(f"{len(strong)} of {len(script['paragraphs'])} paragraphs hold a moving passage. "
                        "If everything moves, nothing does.")
    return errors, warnings


def check(script, source=None, approved=()):
    paragraphs = script.get("paragraphs", [])
    if not paragraphs:
        return ["The script has no paragraphs."], []
    errors, warnings = check_feelings(script)
    if script.get("words_checked") is not True:
        warnings.append("Nobody has looked up the loan words yet. Do it, then set words_checked to true.")
    seen, stressed = set(), 0
    for p in paragraphs:
        pid = str(p.get("id", "?"))
        text = p.get("text", "")
        if pid in seen:
            errors.append(f"{pid}: this id is used twice")
        seen.add(pid)
        if re.search(r"[\\/:]", pid):
            errors.append(f"{pid}: an id becomes a file name and can't contain / \\ or :")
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
        for field in ("stress", "unsure"):
            for phrase in note.get(field, []):
                if "*" not in phrase:
                    warnings.append(f"{pid}: no *word* marked in {field} phrase: {phrase}")
                if f" {' '.join(words(phrase))} " not in f" {flat} ":
                    errors.append(f"{pid}: {field} phrase is not in the text: {phrase}")
    if stressed > len(paragraphs) * 0.6:
        warnings.append(f"{stressed} of {len(paragraphs)} paragraphs have a stressed word. Keep the strongest ones.")
    for where, kind, before, old, new in unapproved(compare(script, source), approved):
        errors.append(f"{where}: {kind} differs after '{before}': "
                      f"{'text' if kind.endswith('parts') else 'source'} '{old[:80]}', "
                      f"{'parts' if kind.endswith('parts') else 'script'} '{new[:80]}'")
    return errors, warnings


def markdown(script):
    out = [f"# Reading notes: {script.get('title', 'Untitled')}", ""]
    if script.get("overview"):
        out += [script["overview"], ""]
    if script.get("characters"):
        out += ["## Characters", ""]
        out += [f"- **{k}:** {v}" for k, v in script["characters"].items()] + [""]
    if feelings(script):
        out += ["## Moving passages", "", "Your choice for each: moving, heartrending or calm.", ""]
        out += [f"- **{pid}** {x['text']} Suggested: {x['feeling'].get('suggested')}, because {x['feeling'].get('why')}. "
                f"Chosen: {x['feeling'].get('strength') or 'open'}." for pid, x in feelings(script)] + [""]
    out += ["## Paragraphs", "", "The word between asterisks carries the sense and is lifted only slightly.", ""]
    for p in script["paragraphs"]:
        n = p.get("reading") or {}
        start = p["text"][:45] + ("..." if len(p["text"]) > 45 else "")
        line = f"**{p['id']}** ({start}) Pace: {n.get('pace', '?')}."
        if n.get("stress"):
            line += f" Stress: {'; '.join(n['stress'])}."
        if n.get("unsure"):
            line += f" Unsure, to be heard: {'; '.join(n['unsure'])}."
        line += f" {n.get('sense', '')}"
        if n.get("watch"):
            line += f" Watch: {'; '.join(n['watch'])}"
        out += [line, ""]
    return "\n".join(out)


def read_list(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        if not set(FIELDS) <= set(reader.fieldnames or []):
            sys.exit(f"{path} is not a list with {';'.join(FIELDS)}. It was not changed.")
        return list(reader)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script", help="reading script (JSON)")
    ap.add_argument("--source", help="original text, to prove that nothing changed")
    ap.add_argument("--markdown", help="write readable notes to this file")
    ap.add_argument("--changes", help="CSV of all changes. Write yes under approved for those that are wanted. "
                    "Rows that are already there are kept.")
    a = ap.parse_args()
    if a.changes and not a.source:
        ap.error("--changes needs --source")
    files = [safe_path(x) for x in (a.script, a.source, a.markdown, a.changes) if x]
    if len(set(files)) < len(files):
        ap.error("the script, --source, --markdown and --changes must be different files")
    with open(safe_path(a.script), encoding="utf-8-sig") as f:
        script = json.load(f)
    source = None
    if a.source:
        with open(safe_path(a.source), encoding="utf-8-sig") as f:
            source = f.read()
    rows = read_list(files[-1]) if a.changes and os.path.exists(files[-1]) else []
    errors, warnings = check(script, source, rows)
    if a.changes:
        new = [dict(zip(FIELDS, c)) for c in unapproved(compare(script, source), [{**r, "approved": "yes"} for r in rows])]
        # a spreadsheet may have moved or added columns
        fields = list(dict.fromkeys([*(rows[0] if rows else []), *FIELDS]))
        with open(files[-1], "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fields, delimiter=";")
            w.writeheader()
            w.writerows(rows + new)
        print(f"{len(new)} new changes added to {a.changes}. Write yes under approved for those that are wanted.")
    for w in warnings:
        print("note: ", w)
    for e in errors:
        print("ERROR:", e)
    if a.markdown:
        if os.path.exists(safe_path(a.markdown)):
            with open(safe_path(a.markdown), encoding="utf-8", errors="replace") as f:
                if not f.read(20).startswith("# Reading notes: "):
                    sys.exit(f"{a.markdown} holds something else than reading notes and was not changed.")
        with open(safe_path(a.markdown), "w", encoding="utf-8") as f:
            f.write(markdown(script))
        print("Notes written to", a.markdown)
    print(f"{len(script.get('paragraphs', []))} paragraphs, {len(errors)} errors, {len(warnings)} notes"
          + ("" if a.source else " (wording not compared, no --source given)"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
