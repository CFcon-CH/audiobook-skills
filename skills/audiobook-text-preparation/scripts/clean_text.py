#!/usr/bin/env python3
"""Turn the raw text of a book (.txt or .epub) into clean paragraphs and list every change.

Standard library only. The input is never changed. For a PDF, extract the text first:
pdftotext -layout book.pdf book.txt
"""
import argparse
import collections
import html.parser
import os
import posixpath
import re
import statistics
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

ROMAN = r"(?=[IVXLC])(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})"
WORDS = "chapter|part|book|canto|act|scene|kapitel|teil|buch|abschnitt|akt|chapitre|partie|livre|cap[ií]tulo|parte|libro"
HEADING = re.compile(rf"(?:(?:{WORDS})\s+(?P<a>\d{{1,3}}|{ROMAN}|\w{{3,12}})\b.{{0,60}}"
                     rf"|(?P<c>\d{{1,3}})\.\s+(?:kapitel|teil|buch|abschnitt|akt)\b.{{0,60}}"
                     rf"|(?P<b>{ROMAN})\.?|prolog(?:ue)?|epilog(?:ue)?)[.:]?", re.I)
END = re.compile(r"[.!?…:;][\"'»«›‹“”’)\]]*$")
HEAD = "\ue000"  # marks a heading of an EPUB until the text is clean
NOTE = re.compile(r"foot-?notes?|end-?notes?|rearnotes?|noteref", re.I)
VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


class Page(html.parser.HTMLParser):
    """Text of one EPUB page, a blank line between blocks. Notes are collected apart from it."""
    BLOCKS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "tr", "section", "hr"}
    SKIP = {"head", "script", "style"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.hidden, self.notes, self.note, self.depth = [], 0, [], None, 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if self.note:
            self.depth += tag == self.note
        elif tag not in ("body", "section") and NOTE.search(f"{d.get('class') or ''} {d.get('epub:type') or ''}"):
            self.note, self.depth = tag, 1
            self.notes.append("")
        elif tag in self.SKIP:
            self.hidden += 1
        elif tag in ("h1", "h2", "h3"):
            self.out.append("\n\n" + HEAD)
        elif tag in self.BLOCKS:
            self.out.append("\n\n")
        elif tag == "br":
            self.out.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag in self.BLOCKS or tag == "br":
            self.handle_starttag(tag, [])
            if tag == self.note:
                self.depth -= 1

    def handle_endtag(self, tag):
        if self.note:
            self.depth -= tag == self.note
            if not self.depth:
                self.note = None
        elif tag in self.SKIP:
            self.hidden = max(0, self.hidden - 1)
        elif tag in self.BLOCKS:
            self.out.append("\n\n")

    def handle_data(self, data):
        # line breaks in the source mean nothing in HTML
        data = re.sub(r"[ \t\r\n]+", " ", data)
        if self.note:
            self.notes[-1] += data
        elif not self.hidden:
            self.out.append(data)


def read_epub(path):
    """Text and the notes that were taken out of it."""
    notes = []
    with zipfile.ZipFile(path) as z:
        box = ET.fromstring(z.read("META-INF/container.xml"))
        opf = next(e.get("full-path") for e in box.iter() if e.tag.endswith("}rootfile"))
        root = ET.fromstring(z.read(opf))
        items = {e.get("id"): e.get("href") for e in root.iter() if e.tag.endswith("}item")}
        pages = []
        for ref in (e for e in root.iter() if e.tag.endswith("}itemref")):
            name = posixpath.normpath(posixpath.join(posixpath.dirname(opf), urllib.parse.unquote(items[ref.get("idref")])))
            page = Page()
            page.feed(z.read(name).decode("utf-8-sig"))
            page.close()
            pages.append("".join(page.out))
            notes += [("note", posixpath.basename(name), n.strip()) for n in page.notes if n.strip()]
    return "\n\n".join(pages), notes


def is_heading(line):
    m = HEADING.fullmatch(line.strip())
    return bool(m) and not (m["b"] and not m["b"].isupper())


def number(text):
    if text.isdigit():
        return int(text)
    v = [VALUES.get(c, 0) for c in text.upper()]
    if 0 in v:
        return None
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


def head_key(line):
    return re.sub(r"\d+", "#", " ".join(line.split())).lower()


def drop_page_furniture(pages, removed):
    """Page numbers and running heads. Only the outer lines of a page can be one."""
    edges = []
    for page in pages:
        filled = [i for i, l in enumerate(page) if l.strip()]
        edges.append(list(dict.fromkeys(filled[:2] + filled[-2:])))
    count = collections.Counter()
    for page, edge in zip(pages, edges):
        count.update({head_key(page[i]) for i in edge})
    for n, (page, edge) in enumerate(zip(pages, edges), 1):
        for i in edge:
            line = page[i].strip()
            kind = None
            if re.fullmatch(r"[-–—\[( ]*\d{1,4}[-–—\]) ]*", line):
                kind = "page number"
            elif len(line) < 80 and count[head_key(line)] >= 3 and not is_heading(line):
                kind = "running head"
            if kind:
                removed.append((kind, f"page {n}", line))
                page[i] = None
    return [[l for l in page if l is not None] for page in pages]


def paragraphs(pages):
    """Lists of lines. The first of a page is marked "margin" if it has no indent where others have one,
    otherwise "top"."""
    out, counts = [], [collections.Counter(len(l) - len(l.lstrip()) for l in page if l.strip()) for page in pages]
    # an indent opens a paragraph only if most lines of the book stand at the margin of their page
    indented = 2 * sum(c[min(c)] for c in counts if c) > sum(sum(c.values()) for c in counts)
    for page, indents in zip(pages, counts):
        left = min(indents, default=0)
        inside = indented and len(indents) > 1
        new, first = True, True
        for line in page:
            if not line.strip():
                new = True
                continue
            deep = indented and len(line) - len(line.lstrip()) > left
            if new or deep or is_heading(line):
                out.append([("margin" if inside and not deep else "top") if first else None, []])
            out[-1][1].append(line.strip())
            new = bool(is_heading(line))
            first = False
    return out


def bridge(paras, notes):
    """Join a paragraph that a page break cut in two."""
    out = []
    for first, lines in paras:
        text = first and out and not is_heading(out[-1][-1]) and not is_heading(lines[0])
        ended = bool(out and END.search(out[-1][-1]))
        if text and (first == "margin" or not ended and lines[0][:1].islower()):
            if ended:
                notes.append(f"joined across a page break, because the line has no indent: \"{lines[0][:60]}\"")
            out[-1] += lines
        else:
            out.append(list(lines))
    return out


def join_lines(lines, text, joined):
    s = lines[0]
    for line in lines[1:]:
        a = re.split(r"\W", s[:-1])[-1] if s.endswith("-") else ""
        n = re.match(r"\w+", line)
        if not (a and n):
            s += " " + line
            continue
        b = n[0]
        if not b[0].islower() or b in ("und", "oder", "bis", "and", "or", "to"):
            # "Haus- und Hof" keeps its space, "Anna-Maria" does not
            s += (" " if b[0].islower() else "") + line
        elif re.search(rf"(?<!\w){a}-{b}(?!\w)", text):
            joined.append(f"{a}-{b}")
            s += line
        else:
            joined.append(f"{a}{b}")
            s = s[:-1] + line
    return s


def clean(raw):
    """Return paragraphs and a report. No word is lost without an entry in the report."""
    removed, joined, verse, notes, heads = [], [], [], [], set()
    raw = raw.replace("\r\n", "\n").replace("\r", "\n").replace("\u00ad", "").replace("\ufeff", "")
    start = re.search(r"^\*\*\* ?START OF.*$", raw, re.M)
    end = re.search(r"^\*\*\* ?END OF.*$", raw, re.M)
    if start and end and start.end() < end.start():
        removed.append(("Project Gutenberg notice", "start", f"{len(raw[:start.end()].split())} words"))
        removed.append(("Project Gutenberg notice", "end", f"{len(raw[end.start():].split())} words"))
        raw = raw[start.end():end.start()]
    pages = [p.expandtabs(4).split("\n") for p in raw.split("\f")]
    if len(pages) > 1:
        pages = drop_page_furniture(pages, removed)
    kept = "\n".join(l for p in pages for l in p)
    paras = bridge(paragraphs(pages), notes)
    full = [len(l) for p in paras for l in p[:-1]]
    width = statistics.median(full) if full else 0
    out, lone = [], []
    for lines in paras:
        lone += [l for l in lines if re.fullmatch(r"\d{1,4}", l)]
        # verse: short lines that begin with a capital. Narrow prose goes on in lower case.
        capital = sum(not l.lstrip("\"'»«›‹„“”‚‘’(")[:1].islower() for l in lines[1:])
        if len(lines) >= 3 and max(map(len, lines)) < 0.75 * max(width, 60) and capital > 0.7 * (len(lines) - 1):
            verse.append(len(out) + 1)
            out.append("\n".join(re.sub(r"\s+", " ", l) for l in lines))
        else:
            out.append(re.sub(r"\s+", " ", join_lines(lines, kept, joined)))
    checked, marked, lined = "".join(out), out, verse
    out, verse = [], []
    for i, p in enumerate(marked, 1):
        text = p.replace(HEAD, "").strip()
        if text:
            out.append(text)
            if HEAD in p:
                heads.add(len(out))
            if i in lined:
                verse.append(len(out))
    if lone:
        some = ", ".join(lone[:12])
        notes.append(f"{len(lone)} lines hold only a number and were kept: {some}. Page numbers, chapters or years?")
    letters = lambda s: re.sub(r"[\s-]", "", s)
    if letters(kept) != letters(checked):
        sys.exit("Check failed: the cleaned text differs from the source. Nothing was written.")
    return out, {"removed": removed, "joined": joined, "verse": verse, "notes": notes, "heads": heads}


def headings(paras, heads=()):
    found, notes, last = [], [], {}
    for i, p in enumerate(paras, 1):
        m = HEADING.fullmatch(p) if len(p) < 90 else None
        if m and m["b"] and not m["b"].isupper():
            m = None
        if m or i in heads:
            found.append((i, p))
        if not m:
            continue
        n = number(m["a"] or m["b"] or m["c"] or "")
        kind = re.sub(r"[\W\d_]+.*", "", p).lower() if m["a"] else "plain"
        if n:
            if kind in last and n not in (last[kind] + 1, 1):
                notes.append(f"paragraph {i}: {p!r} follows number {last[kind]}. Is a heading missing or misread?")
            last[kind] = n
    return found, notes


def report(paras, info):
    found, notes = headings(paras, info["heads"])
    lines = ["# Text preparation", "", f"{len(paras)} paragraphs, {sum(len(p.split()) for p in paras)} words", ""]
    lines += ["## To decide", ""] + [f"- {n}" for n in info["notes"] + notes or ["nothing"]]
    if info["verse"]:
        lines.append(f"- line breaks kept, verse or a list? Paragraphs {', '.join(map(str, info['verse']))}")
    lines += ["", "## Chapters found", ""] + ([f"- {i}: {p}" for i, p in found] or ["- none"])
    short = lambda i: f"- {i}: {paras[i - 1][:90]}"
    n = len(paras)
    lines += ["", "## Start and end", "", "Use the numbers with `--from` and `--to` to leave out front and back matter.", ""]
    lines += [short(i) for i in range(1, min(n, 15) + 1)] + ["- ..."] + [short(i) for i in range(max(16, n - 9), n + 1)]
    lines += ["", "## Taken out", ""] + ([f"- {k}, {w}: {t}" for k, w, t in info["removed"]] or ["- nothing"])
    lines += ["", "## Words joined at a line end", ""] + ([f"- {w}" for w in info["joined"]] or ["- none"])
    return "\n".join(lines) + "\n"


def new_file(path, overwrite):
    """Path for a result. A file that is already there stops the script, unless the user said otherwise."""
    full = safe_path(path)
    if os.path.exists(full) and not overwrite:
        sys.exit(f"{path} exists already and was not changed. Choose a new name, or add --overwrite.")
    return full


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("book", help=".txt or .epub")
    ap.add_argument("--out", required=True, help="clean text, one blank line between paragraphs")
    ap.add_argument("--report", help="list of every change and open question (Markdown)")
    ap.add_argument("--encoding", default="utf-8-sig", help="for old text files, for example cp1252")
    ap.add_argument("--from", dest="first", type=int, default=1, help="first paragraph to keep, see the report")
    ap.add_argument("--to", dest="last", type=int, help="last paragraph to keep")
    ap.add_argument("--overwrite", action="store_true", help="replace results that exist already")
    a = ap.parse_args()
    book, out = safe_path(a.book), safe_path(a.out)
    notes = safe_path(a.report) if a.report else None
    if book in (out, notes) or out == notes:
        ap.error("the book, --out and --report must be three different files")
    for path in filter(None, (a.out, a.report)):
        new_file(path, a.overwrite)
    taken = []
    if book.lower().endswith(".epub"):
        raw, taken = read_epub(book)
    else:
        with open(book, "rb") as f:
            data = f.read()
        if data[:5] == b"%PDF-":
            ap.error("this is a PDF. Extract its text first: pdftotext -layout book.pdf book.txt")
        try:
            raw = data.decode(a.encoding)
        except UnicodeDecodeError as e:
            ap.error(f"not {a.encoding} at byte {e.start}. Try --encoding cp1252 and check the umlauts and accents.")
    paras, info = clean(raw)
    info["removed"] = taken + info["removed"]
    last = a.last or len(paras)
    if not 1 <= a.first <= last <= len(paras):
        ap.error(f"--from and --to must lie between 1 and {len(paras)}")
    # the report always numbers the whole book, so that the numbers stay valid
    if notes:
        with open(notes, "w", encoding="utf-8") as f:
            f.write(report(paras, info))
    kept = paras[a.first - 1:last]
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n\n".join(kept) + "\n")
    print(f"{len(kept)} of {len(paras)} paragraphs written to {a.out}, {len(headings(paras, info['heads'])[0])} chapters found, "
          f"{len(info['removed'])} removals, {len(info['joined'])} words joined")
    return 0


if __name__ == "__main__":
    sys.exit(main())
