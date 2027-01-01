#!/usr/bin/env python3
"""Keep the logbook of an audiobook production: takes, approvals, costs, open points, next step.

Standard library only. The logbook is a file that only grows, one entry per line. Nothing in it is ever
changed or deleted, so anyone can read later what was decided, when, and in whose words.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys

STAGES = ("voice", "mix", "master", "package")
TITLE = "# Production handover"


def safe_path(path, base="."):
    """Absolute path inside base. Anything that leads out of it is refused, links included."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(os.path.join(root, "")):
        sys.exit(f"{path} is outside {root}. Run this from the folder that holds your project.")
    return full


def read_json(path):
    with open(safe_path(path), encoding="utf-8-sig") as f:
        return json.load(f)


def fingerprint(path):
    """SHA-256 of a file, or None if it is gone."""
    if not os.path.isfile(safe_path(path)):
        return None
    digest = hashlib.sha256()
    with open(safe_path(path), "rb") as f:
        while block := f.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def text_mark(text):
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()[:16]


def job_mark(job):
    """Everything that decides how a job sounds. The approved take is left out, it is filled in later."""
    return text_mark(json.dumps({k: v for k, v in job.items() if k != "take"}, sort_keys=True))


def load(path):
    """Entries of the logbook, and the numbers of lines that can't be read, for example after a crash."""
    if not os.path.exists(path):
        return [], []
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    out, bad = [], []
    for n, line in enumerate(lines, 1):
        try:
            if line.strip():
                out.append(json.loads(line))
        except ValueError:
            bad.append(n)
    return out, bad


def append(path, entry):
    entry = {"time": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), **entry}
    data = json.dumps(entry, ensure_ascii=False).encode() + b"\n"
    with open(path, "ab+") as f:
        if f.tell():
            f.seek(-1, os.SEEK_END)
            # a crash may have cut the last line off
            data = data if f.read(1) == b"\n" else b"\n" + data
        f.write(data)


class Chapter:
    """What the logbook says about one chapter."""

    def __init__(self, entry):
        self.name, self.script, self.title = entry["chapter"], entry["script"], entry["title"]
        self.orders, self.takes, self.verdicts, self.costs = [], {}, {}, 0.0
        try:
            story = read_json(self.script)["paragraphs"]
        except (OSError, ValueError) as e:
            sys.exit(f"The script of {self.name} can't be read: {e}")
        self.texts = {str(p["id"]): text_mark(p["text"]) for p in story}

    def jobs(self):
        """{"job-3": mark} of all jobs that were ordered."""
        return {name: mark for o in self.orders for name, mark in o["jobs"].items()}

    def mark(self, part):
        """Mark of what this part should say today. Stages have none."""
        return self.jobs().get(part) or self.texts.get(part) or ("" if part in STAGES else None)

    def decided(self, part):
        """(take, verdict) of the newest approved take that still fits the text, or None."""
        for take in reversed(self.takes.get(part, [])):
            verdict = self.verdicts.get((part, take["take"]))
            if verdict and verdict["verdict"] == "approve" and take["mark"] == self.mark(part):
                return take, verdict
        return None

    def undecided(self, part):
        """The newest take, if it fits the text and nobody has judged it."""
        take = self.takes.get(part, [None])[-1]
        fits = take and take["mark"] == self.mark(part) and (part, take["take"]) not in self.verdicts
        return take if fits else None

    def valid(self, part):
        """(take, state) of what counts for this part now: approved, or new and not judged. (None, state) if nothing does.
        A stage no longer counts when something that it was made from was replaced."""
        found, new = self.decided(part), self.undecided(part)
        sources = self.sources(part)
        for take, state in ((found and found[0], "done"), (new, "to judge")):
            if take and take["from"] == sources and None not in sources.values():
                return take, state
        return None, "outdated" if found or new else "open"

    def sources(self, part):
        """{part: take} that a stage is made from. Empty for paragraphs and jobs."""
        if part not in STAGES:
            return {}
        n = STAGES.index(part)
        found = {x: self.valid(x)[0] for x in ([STAGES[n - 1]] if n else self.texts)}
        return {x: take and take["take"] for x, take in found.items()}

    def next_step(self):
        has = lambda part: self.valid(part)[0]
        names = lambda parts: ", ".join(parts[:12]) + (f" and {len(parts) - 12} more" if len(parts) > 12 else "")
        record = [x for x in self.jobs() if not has(x)]
        if record:
            return f"record {names(record)}"
        missing = [x for x in self.texts if not has(x)]
        if missing:
            how = "cut and join their takes, or build jobs for what is new" if self.orders else \
                "build the jobs, name the price and get an approval"
            return f"{len(missing)} paragraphs have no valid recording ({names(missing)}): {how}"
        judge = [x for x in [*self.jobs(), *self.texts] if not self.decided(x)]
        for stage in STAGES:
            state = self.valid(stage)[1]
            if state == "to judge":
                judge.append(stage)
            elif state != "done" and not judge:
                return f"make the {stage}" + (" again, something it was made from has changed" if state == "outdated" else "")
        return f"get a verdict on {names(judge)}" if judge else "nothing, this chapter is finished"


class Production:
    """The state of everything, worked out from the logbook."""

    def __init__(self, entries):
        self.chapters, self.notes, self.decisions, self.last_note = {}, {}, [], 0
        for e in entries:
            getattr(self, e["do"])(e)

    def chapter(self, e):
        self.chapters[e["chapter"]] = Chapter(e)

    def order(self, e):
        self.chapters[e["chapter"]].orders.append(e)

    def take(self, e):
        chapter = self.chapters[e["chapter"]]
        chapter.takes.setdefault(e["part"], []).append(e)
        chapter.costs += e["cost"]

    def verdict(self, e):
        self.chapters[e["chapter"]].verdicts[e["part"], e["take"]] = e

    def note(self, e):
        self.notes[e["number"]] = e
        self.last_note = e["number"]

    def close(self, e):
        self.notes.pop(e["number"])

    def decision(self, e):
        self.decisions.append(e)

    def find(self, name):
        if name not in self.chapters:
            sys.exit(f"No chapter {name}. Known are: {', '.join(self.chapters) or 'none'}")
        return self.chapters[name]

    def split(self, part):
        """Chapter and part of a name like ch01/12, ch01/job-3 or ch01/mix."""
        name, _, rest = part.partition("/")
        chapter = self.find(name)
        if chapter.mark(rest) is None:
            sys.exit(f"{name} has no part {rest!r}. Give a paragraph id, an ordered job such as job-3, or one of: "
                     + ", ".join(STAGES))
        return chapter, rest


def add_chapter(a, p):
    if a.name in p.chapters:
        sys.exit(f"{a.name} is in the logbook already.")
    if not re.fullmatch(r"[\w.-]+", a.name):
        sys.exit("A chapter name may hold letters, digits, points, hyphens and underscores.")
    script = read_json(a.script)
    clash = [str(x["id"]) for x in script["paragraphs"] if str(x["id"]) in STAGES or str(x["id"]).startswith("job-")]
    if clash:
        sys.exit(f"These paragraph ids mean something else here: {', '.join(clash)}")
    yield {"do": "chapter", "chapter": a.name, "script": a.script, "title": a.title or script.get("title", a.name)}


def add_order(a, p):
    chapter, jobs = p.find(a.chapter), read_json(a.jobs)
    names = {f"job-{j['job']}": job_mark(j) for j in jobs}
    double = sorted(set(names) & set(chapter.jobs()))
    if double:
        sys.exit(f"Already ordered: {', '.join(double)}. Build new jobs with --previous, so that the numbers go on.")
    price = round(sum(j.get("credits", 0) for j in jobs), 2)
    if price > a.limit:
        sys.exit(f"The jobs cost {price:g}, the limit is {a.limit:g}. Ask for a new approval.")
    yield {"do": "order", "chapter": a.chapter, "file": a.jobs, "jobs": names, "price": price, "limit": a.limit,
           "words": a.words}


def add_take(a, p):
    chapter, part = p.split(a.part)
    mark = fingerprint(a.file)
    if mark is None:
        sys.exit(f"{a.file} does not exist.")
    for c in p.chapters.values():
        for name, takes in c.takes.items():
            for t in takes:
                if t["file"] == a.file and t["sha256"] != mark:
                    sys.exit(f"{a.file} was take {t['take']} of {c.name}/{name} and now holds something else. "
                             "Get the old file back and save the new take under a name of its own.")
    if any(t["sha256"] == mark for t in chapter.takes.get(part, [])):
        sys.exit(f"This recording is in the logbook already for {a.part}.")
    yield {"do": "take", "chapter": chapter.name, "part": part, "take": len(chapter.takes.get(part, [])) + 1, "file": a.file,
           "sha256": mark, "mark": chapter.mark(part), "from": chapter.sources(part), "cost": a.cost}
    limit = sum(o["limit"] for o in chapter.orders)
    if a.cost and chapter.costs + a.cost > limit:
        print(f"WARNING: {chapter.name} has cost {chapter.costs + a.cost:g}, approved were {limit:g}. "
              "Stop and ask before you record more.")


def write_take(chapter, part, name):
    """Name the approved take in the job file, where build_jobs.py looks for it."""
    path = next(o["file"] for o in chapter.orders if part in o["jobs"])
    jobs = read_json(path)
    for job in jobs:
        if f"job-{job['job']}" == part:
            job["take"] = name
    temporary = safe_path(path + ".new")
    with open(temporary, "w", encoding="utf-8") as f:
        json.dump(jobs, f, ensure_ascii=False, indent=1)
    os.replace(temporary, safe_path(path))


def add_verdict(a, p):
    if a.part.endswith("/all"):
        chapter = p.find(a.part[:-4])
        chosen = [(x, chapter.undecided(x)) for x in [*chapter.jobs(), *chapter.texts] if chapter.undecided(x)]
        if not chosen or a.take:
            sys.exit(f"{a.part} stands for the newest take of every job and paragraph without a verdict. There is none, or a number was given.")
    else:
        chapter, part = p.split(a.part)
        takes = chapter.takes.get(part, [])
        number = a.take or len(takes)
        if not 1 <= number <= len(takes):
            sys.exit(f"{a.part} has {len(takes)} takes.")
        chosen = [(part, takes[number - 1])]
    for part, take in chosen:
        name = f"Take {take['take']} of {chapter.name}/{part}"
        if fingerprint(take["file"]) != take["sha256"]:
            sys.exit(f"{name} is gone or was changed: {take['file']}. What was heard is not what lies there now.")
        if a.verdict == "approve" and take["mark"] != chapter.mark(part):
            sys.exit(f"{name} was recorded from an older text. Record it again, or bring the old text back.")
    for part, take in chosen:
        if part.startswith("job-"):
            write_take(chapter, part, take["file"] if a.verdict == "approve" else "")
        yield {"do": "verdict", "verdict": a.verdict, "chapter": chapter.name, "part": part, "take": take["take"],
               "words": a.words, "meaning": a.meaning}


def add_note(a, p):
    if a.about != "*":
        p.find(a.about.partition("/")[0])
    yield {"do": "note", "number": p.last_note + 1, "about": a.about, "text": a.text, "waits": a.waits}


def add_close(a, p):
    if a.number not in p.notes:
        sys.exit(f"There is no open point {a.number}.")
    yield {"do": "close", "number": a.number, "text": a.text}


def add_decision(a, p):
    yield {"do": "decision", "text": a.text, "words": a.words}


def problems(p, bad):
    """Files that are gone or changed, and approvals that no longer fit the text."""
    out = [f"line {n} of the logbook can't be read and doesn't count, look at it" for n in bad]
    for c in p.chapters.values():
        for part, takes in c.takes.items():
            for t in takes:
                verdict = c.verdicts.get((part, t["take"]), {}).get("verdict")
                name = f"{c.name}/{part}, take {t['take']}"
                if fingerprint(t["file"]) != t["sha256"]:
                    out.append(f"{name}: {t['file']} is gone or was changed" + (", and it was approved" if verdict == "approve" else ""))
            if c.verdicts.get((part, takes[-1]["take"]), {}).get("verdict") == "approve" and not c.decided(part):
                out.append(f"{c.name}/{part}: the text changed after the approval")
        for o in c.orders:
            try:
                now = {f"job-{j['job']}": job_mark(j) for j in read_json(o["file"])}
            except (OSError, ValueError):
                now = {}
            if now != o["jobs"]:
                out.append(f"{c.name}: {o['file']} is gone or was changed after the order")
    return out


def overview(p, bad):
    """The state in Markdown, for the user and for whoever goes on with the work."""
    lines = [TITLE, "", "Written by production.py from the logbook. Don't edit it, it is replaced each time.", ""]
    lines += ["| Chapter | Paragraphs approved | Jobs recorded | " + " | ".join(STAGES) + " | Spent / approved |",
              "| --- |" + " --- |" * (len(STAGES) + 3)]
    for c in p.chapters.values():
        count = lambda parts: f"{sum(bool(c.decided(x)) for x in parts)} of {len(parts)}"
        lines.append(f"| {c.name}: {c.title} | {count(c.texts)} | {count(c.jobs())} | {' | '.join(c.valid(x)[1] for x in STAGES)} | "
                     f"{c.costs:g} / {sum(o['limit'] for o in c.orders):g} |")
    lines += ["", "## Next steps", ""] + [f"- **{c.name}:** {c.next_step()}" for c in p.chapters.values()]
    lines += ["", "## Open points", ""]
    lines += [f"- {n}. {e['about']}: {e['text']}" + (" (waits for the user)" if e["waits"] else "")
              for n, e in p.notes.items()] or ["- none"]
    lines += ["", "## Decisions that hold for everything", ""]
    lines += [f"- {e['time'][:10]}: {e['text']} (\"{e['words']}\")" for e in p.decisions] or ["- none"]
    lines += ["", "## Approved files", ""]
    for c in p.chapters.values():
        lines += [f"### {c.name}: {c.title}", "", f"Script: {c.script}", ""]
        for o in c.orders:
            lines.append(f"- order {o['file']}: {o['price']:g}, at most {o['limit']:g} (\"{o['words']}\")")
        for part in [*c.jobs(), *c.texts, *STAGES]:
            if (found := c.decided(part)) and c.valid(part)[0] == found[0]:
                lines.append(f"- {part}: {found[0]['file']}, take {found[0]['take']} (\"{found[1]['words']}\")")
        lines.append("")
    lines += ["## Problems", ""] + ([f"- {x}" for x in problems(p, bad)] or ["- none"])
    return "\n".join(lines) + "\n"


def parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", default="production.jsonl", help="the logbook")
    sub = ap.add_subparsers(dest="command", required=True)

    def add(name, what, do=None):
        s = sub.add_parser(name, help=what, description=what)
        s.set_defaults(make=do)
        return s
    words = "what the user said, word for word"
    s = add("chapter", "add a chapter", add_chapter)
    s.add_argument("name", help="short, for example ch01 or v2-ch01")
    s.add_argument("script", help="its reading script (JSON)")
    s.add_argument("--title")
    s = add("order", "write down that the user approved the price of a job file", add_order)
    s.add_argument("chapter")
    s.add_argument("jobs", help="job file of build_jobs.py")
    s.add_argument("--limit", type=float, required=True, help="the most it may cost, retakes included")
    s.add_argument("--words", required=True, help=words)
    s = add("take", "add a recording", add_take)
    s.add_argument("part", help="ch01/job-3, ch01/12 or ch01/mix")
    s.add_argument("file")
    s.add_argument("--cost", type=float, default=0.0)
    for name in ("approve", "reject"):
        s = add(name, f"write down that the user wants to {name} a take", add_verdict)
        s.set_defaults(verdict=name)
        s.add_argument("part", help="as with take. ch01/all means every job and paragraph without a verdict")
        s.add_argument("take", type=int, nargs="?", help="number of the take, the newest if left out")
        s.add_argument("--words", required=True, help=words)
        s.add_argument("--meaning", default="", help="how you understood it, if the words leave that open")
    s = add("note", "add an open point", add_note)
    s.add_argument("about", help="a chapter, a part such as ch01/12, or * for everything")
    s.add_argument("text")
    s.add_argument("--waits", action="store_true", help="only the user can settle it")
    s = add("close", "settle an open point", add_close)
    s.add_argument("number", type=int)
    s.add_argument("text", help="how it was settled")
    s = add("decide", "write down a decision that holds for the whole production", add_decision)
    s.add_argument("text")
    s.add_argument("--words", required=True, help=words)
    s = add("status", "show where the production stands")
    s.add_argument("--out", help="write it to this Markdown file as well")
    add("check", "compare every file with the logbook")
    return ap


def main():
    a = parser().parse_args()
    log = safe_path(a.log)
    entries, bad = load(log)
    if not entries and a.command != "chapter":
        sys.exit(f"{a.log} does not exist or is empty. Begin with the command chapter.")
    p = Production(entries)
    if a.make:
        for entry in a.make(a, p):
            append(log, entry)
            print(json.dumps(entry, ensure_ascii=False))
        return 0
    if a.command == "check":
        found = problems(p, bad)
        print("\n".join([*found, f"{len(found)} problems"]))
        return 1 if found else 0
    text = overview(p, bad)
    print(text)
    if a.out:
        out = safe_path(a.out)
        if os.path.exists(out):
            with open(out, encoding="utf-8", errors="replace") as f:
                if not f.read(99).startswith(TITLE):
                    sys.exit(f"{a.out} holds something else and was not changed.")
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
