import copy
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent


for folder in (ROOT / "skills").glob("*/scripts"):
    sys.path.append(str(folder))


def load(skill, name):
    path = ROOT / "skills" / skill / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reading = load("audiobook-reading-direction", "check_reading")
jobs = load("audiobook-recording", "build_jobs")
check = load("audiobook-voice-check", "check_words")
EXAMPLE = json.loads((ROOT / "examples/the-last-jug.json").read_text(encoding="utf-8"))
SOURCE = (ROOT / "examples/the-last-jug.txt").read_text(encoding="utf-8")


def paragraph(*parts):
    return {"id": "1", "parts": [dict(type=t, speaker=s, text=x) for t, s, x in parts]}


class Reading(unittest.TestCase):
    def test_example_is_valid(self):
        self.assertEqual(reading.check(EXAMPLE, SOURCE), ([], []))

    def test_changed_word_is_found(self):
        errors, _ = reading.check(EXAMPLE, SOURCE.replace("well", "pond", 1))
        self.assertEqual(len(errors), 1)
        self.assertIn("pond", errors[0])

    def test_faults_in_the_script_are_found(self):
        s = copy.deepcopy(EXAMPLE)
        s["paragraphs"][1]["reading"]["stress"] = ["for *eight* years"]
        s["paragraphs"][2]["parts"].pop()
        s["paragraphs"][3]["parts"][0]["speaker"] = ""
        s["paragraphs"][1]["reading"]["unsure"] = ["seven *months*", "the town"]
        errors, notes = map(" ".join, reading.check({**s, "words_checked": False}))
        self.assertIn("looked up the loan words", notes)
        self.assertIn("no *word* marked in unsure phrase: the town", notes)
        self.assertIn("Unsure, to be heard: seven *months*; the town.", reading.markdown(s))
        for text in ("unsure phrase is not", "stress phrase", "do not add up", "without a speaker"):
            self.assertIn(text, errors)


    def test_punctuation_and_case_are_found(self):
        old, new = 'He said: "Go, now!" It was so.', 'He said, "go now." It was so.'
        found = [(k, a, b) for _, k, _, a, b in reading.differences(old, new)]
        self.assertEqual(found, [("punctuation", 'said: "', 'said, "'), ("case", "Go", "go"), ("punctuation", "Go,", "go"),
                                 ("punctuation", 'now!"', 'now."')])
        self.assertEqual(reading.differences("One.\n\n  Two.", "One. Two."), [])

    def test_parts_must_match_their_text(self):
        s = copy.deepcopy(EXAMPLE)
        part = s["paragraphs"][1]["parts"][0]
        part["text"] = part["text"].replace(".", "!", 1)
        errors, _ = reading.check(s, SOURCE)
        self.assertEqual(len(errors), 1)
        self.assertIn("in parts", errors[0])

    def test_an_approval_holds_for_its_place_only(self):
        script = {"paragraphs": [{"id": "1", "text": "»Yes«, he said. »No«, he said."}]}
        found = reading.compare(script, "„Yes“, he said. „No“, he said.")
        self.assertEqual({c[0] for c in found}, {"1"})
        row = {**dict(zip(reading.FIELDS, found[0])), "approved": "yes"}
        self.assertEqual(reading.unapproved(found, [row]), found[1:])
        everywhere = [{"paragraph": "*", "source": a, "script": b, "approved": "yes"} for a, b in ("„»", "“«")]
        self.assertEqual(reading.unapproved(found, everywhere), [])
        self.assertEqual(reading.unapproved(found, [{**r, "approved": ""} for r in everywhere]), found)

    def test_list_of_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "s.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            pathlib.Path(tmp, "s.txt").write_text(SOURCE.replace("years.", "years!", 1), encoding="utf-8")

            def run(*extra):
                return subprocess.run([sys.executable, reading.__file__, "s.json", "--source", "s.txt", *extra], cwd=tmp,
                                      capture_output=True, text=True).returncode
            self.assertEqual(run("--changes", "c.csv"), 1)
            path = pathlib.Path(tmp, "c.csv")
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            path.write_text("\n".join([lines[0], lines[1] + "yes"]), encoding="utf-8")
            self.assertEqual(run("--changes", "c.csv"), 0)
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 2)
            self.assertEqual(run(), 1)
            self.assertEqual(run("--markdown", "s.txt"), 2)
            path.write_text("something else", encoding="utf-8")
            self.assertEqual(run("--markdown", "c.csv"), 1)
            self.assertEqual(path.read_text(encoding="utf-8"), "something else")


class Jobs(unittest.TestCase):
    def texts(self, *parts):
        return [u["text"] for u in jobs.pieces(paragraph(*parts))]

    def test_tag_after_speech_stays_with_it(self):
        self.assertEqual(self.texts(("speech", "A", '"Go," '), ("narration", None, "John said. He left.")),
                         ['"Go," John said.', "He left."])

    def test_interrupted_speech_stays_together(self):
        self.assertEqual(self.texts(("speech", "A", "»No,«"), ("narration", None, "he said,"),
                                    ("speech", "A", "»never.«")), ["»No,« he said, »never.«"])

    def test_tag_before_speech_is_separate(self):
        self.assertEqual(len(self.texts(("narration", None, "He said:"), ("speech", "A", "»Go!«"))), 2)

    def test_new_sentence_after_speech_is_separate(self):
        self.assertEqual(len(self.texts(("speech", "A", "»Go!«"), ("narration", None, "She left."))), 2)

    def test_names_whole_words_once(self):
        self.assertEqual(jobs.speak("Harun, Harunal, Harun", {"Harun": "Harún", "Harún": "x"}), "Harún, Harunal, Harún")

    def test_every_word_is_recorded(self):
        built = jobs.build(EXAMPLE, {"narration": "calm"}, {})
        got = sorted(reading.words(" ".join(p["text"] for j in built for p in j["pieces"])))
        self.assertEqual(got, sorted(reading.words(SOURCE)))


class Words(unittest.TestCase):
    def test_added_word(self):
        self.assertEqual(check.compare(["a", "b"], ["a", "um", "b"]), [(1, [], ["um"], ["a"])])

    def test_split_compound_is_ignored(self):
        self.assertEqual(check.compare(["doorway"], ["door", "way"]), [])


class Paths(unittest.TestCase):
    def test_every_script_stays_in_its_folder(self):
        for path in (ROOT / "skills").glob("*/scripts/*.py"):
            text = path.read_text(encoding="utf-8")
            if "argparse" not in text:
                continue  # a module of the scripts, it only gets checked paths
            if "def safe_path" in text:
                helper = text[text.index("def safe_path"):].split("\n\n\n")[0]
                scope = {"os": os, "sys": sys}
                exec(helper, scope)
                safe = scope["safe_path"]
            else:  # taken over from the script beside it
                safe = load(path.parent.parent.name, path.stem).safe_path
            with tempfile.TemporaryDirectory() as tmp:
                root = os.path.realpath(tmp)
                self.assertEqual(safe("a/1.wav", tmp), os.path.join(root, "a", "1.wav"))
                self.assertEqual(safe("-y.wav", tmp), os.path.join(root, "-y.wav"))
                for bad in ("../1.wav", "a/../../1.wav", root + "-other/1.wav", os.path.abspath(os.sep + "etc")):
                    with self.assertRaises(SystemExit, msg=f"{path.name}: {bad}"):
                        safe(bad, tmp)

    def test_open_quotation_marks(self):
        for text in ("»Yes«, he said, »gladly.«", "„Yes“, he said.", "“Yes,” he said.", '"Yes," he said.', "It's late."):
            self.assertFalse(reading.open_quotes(text), text)
        for text in ("»Yes, he said.", "„Yes, he said.", "“Yes, he said.", '"Yes, he said.'):
            self.assertTrue(reading.open_quotes(text), text)

    def test_id_with_a_path_is_found(self):
        s = copy.deepcopy(EXAMPLE)
        s["paragraphs"][0]["id"] = "../secret"
        self.assertIn("can't contain", " ".join(reading.check(s)[0]))

    def test_id_cannot_leave_the_audio_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "texts"))
            for name, text in (("secret.txt", "private"),
                               ("s.json", '{"paragraphs": [{"id": "../secret", "text": "x"}]}')):
                pathlib.Path(tmp, name).write_text(text, encoding="utf-8")
            for skill, tool, extra in (("audiobook-voice-check", "check_words", ["--transcripts", "texts"]),
                                       ("audiobook-recording", "join_paragraphs", ["--audio", "texts", "--out", "o.wav"])):
                r = subprocess.run([sys.executable, str(ROOT / "skills" / skill / "scripts" / f"{tool}.py"), "s.json",
                                    *extra], cwd=tmp, capture_output=True, text=True)
                self.assertEqual(r.returncode, 1)
                self.assertIn("is outside", r.stderr)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "needs numpy")
class Pitch(unittest.TestCase):
    def ends(self, final):
        import numpy as np
        pitch = load("audiobook-voice-check", "check_pitch")
        speech = np.concatenate([np.full(80, 170.0), np.linspace(140, final, 30)])
        f0 = np.concatenate([speech, np.zeros(80), np.full(80, 170.0)])
        level = np.where(f0 > 0, 70.0, 0.0)
        return pitch, pitch.analyse(level, f0, 0.01, 0.55)

    def test_splits_at_pauses(self):
        self.assertEqual(len(self.ends(120)[1]), 2)

    def test_rise_and_fall(self):
        for final, rises in ((165, True), (110, False)):
            pitch, parts = self.ends(final)
            _, _, middle, tail, low = parts[0]
            rising = pitch.semitones(tail, low) > 1 and pitch.semitones(tail, middle) > -2
            self.assertEqual(rising, rises)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "needs numpy")
class Replace(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np, self.tool, self.rate = np, load("audiobook-recording", "replace_passage"), 8000
        tone = lambda s, amp: (np.sin(np.arange(int(s * 8000)) * 0.3) * amp).astype("<i2")[:, None]
        gap = np.zeros((4000, 1), "<i2")
        self.old = np.concatenate([tone(1, 9000), gap, tone(1, 9000), gap, tone(1, 9000)])
        self.tone = tone

    def test_only_the_passage_changes(self):
        a, b = 10000, 22000
        out = self.tool.replace(self.old, self.tone(0.8, 3000), a, b, self.rate)
        self.assertEqual(len(out), len(self.old))
        self.assertTrue((out[:a] == self.old[:a]).all() and (out[b:] == self.old[b:]).all())
        self.assertAlmostEqual(self.tool.loudness(out[a:b]), self.tool.loudness(self.old[a:b]), delta=1)

    def test_too_long_is_refused(self):
        with self.assertRaises(SystemExit):
            self.tool.replace(self.old, self.tone(3, 3000), 10000, 22000, self.rate)


def tool(skill, name):
    return str(ROOT / "skills" / skill / "scripts" / f"{name}.py")


@unittest.skipUnless(importlib.util.find_spec("scipy"), "needs numpy and scipy")
class Formats(unittest.TestCase):
    """The same sound in every format that a studio program exports."""
    KINDS = ((1, 16), (1, 24), (1, 32), (3, 32))

    def setUp(self):
        import numpy as np
        self.np, self.wav = np, load("audiobook-recording", "wav")
        self.replace = load("audiobook-recording", "replace_passage")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        gap = np.zeros((4000, 2))
        tone = lambda s, amp: np.repeat((np.sin(np.arange(int(s * 8000)) * 0.3) * amp)[:, None], 2, 1)
        self.old = np.concatenate([tone(1, 9000.3), gap, tone(1, 9000.3), gap, tone(1, 9000.3)])
        self.new = tone(0.8, 3000)

    def write(self, name, x, kind, bits, extra=b""):
        form = self.wav.Layout(kind, x.shape[1], 8000, bits, 0, 0)
        data = self.replace.encode(x, form)
        pathlib.Path(self.tmp.name, name).write_bytes(self.wav.header(form, len(data)) + data + extra)

    def run_tool(self, skill, name, *args):
        r = subprocess.run([sys.executable, tool(skill, name), *args], cwd=self.tmp.name, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_replace_keeps_format_and_everything_outside(self):
        marker = b"cue \x04\x00\x00\x00\x00\x00\x00\x00"
        for kind, bits in self.KINDS:
            for kind2, bits2 in self.KINDS:
                name = f"{kind}-{bits}-{kind2}-{bits2}.wav"
                self.write("t.wav", self.old, kind, bits, marker)
                self.write("s.wav", self.new, kind2, bits2)
                args = ("t.wav", "s.wav", "--start", "1.2", "--end", "2.8", "--out", name)
                code, text = self.run_tool("audiobook-recording", "replace_passage", *args)
                self.assertEqual(code, 0, text)
                a, b = (pathlib.Path(self.tmp.name, n).read_bytes() for n in ("t.wav", name))
                form, frame = self.wav.layout(os.path.join(self.tmp.name, name)), 2 * bits // 8
                self.assertEqual((form.kind, form.bits), (kind, bits))
                i, j = form.start + 9600 * frame, form.start + 22400 * frame
                self.assertTrue(a[:i] == b[:i] and a[j:] == b[j:] and a != b and b.endswith(marker))
        self.assertEqual(self.run_tool("audiobook-recording", "replace_passage", *args)[0], 1)

    def test_nothing_gets_lost_in_24_bit_and_float(self):
        for kind, bits in self.KINDS:
            form = self.wav.Layout(kind, 2, 8000, bits, 0, 0)
            back = self.replace.decode(self.replace.encode(self.old, form), form)
            self.assertLess(self.np.abs(back - self.old).max(), 0.51 if bits == 16 else 0.003)

    def test_join_and_checks(self):
        script = {"paragraphs": [{"id": str(n), "text": "He left. " * 9, "pause_after": 1} for n in range(5)]}
        pathlib.Path(self.tmp.name, "s.json").write_text(json.dumps(script), encoding="utf-8")
        files = [f"{n}.wav" for n in range(5)]
        for kind, bits in self.KINDS:
            for name in files:
                self.write(name, self.old, kind, bits)
            out = f"out-{kind}-{bits}.wav"
            args = ("s.json", "--audio", ".", "--out", out, "--timeline", out + ".csv")
            code, text = self.run_tool("audiobook-recording", "join_paragraphs", *args)
            self.assertEqual(code, 0, text)
            form = self.wav.layout(os.path.join(self.tmp.name, out))
            self.assertEqual(form.size // (2 * bits // 8), 2400 + 5 * 32000 + 4 * 8000)
            self.assertIn("exists already", self.run_tool("audiobook-recording", "join_paragraphs", *args)[1])
            self.assertEqual(self.run_tool("audiobook-recording", "join_paragraphs", *args, "--overwrite")[0], 0)
            code, text = self.run_tool("audiobook-voice-check", "check_balance", *files, "--script", "s.json")
            self.assertIn("5 files checked, 0 findings", text)
            self.assertIn("5 files checked", self.run_tool("audiobook-voice-check", "check_audio", *files)[1])
        args = ("s.json", "--audio", ".", "--out", "3.wav", "--overwrite")
        self.assertIn("not a recording", self.run_tool("audiobook-recording", "join_paragraphs", *args)[1])

    def test_other_files_are_refused(self):
        self.write("8.wav", self.old, 1, 16)
        data = pathlib.Path(self.tmp.name, "8.wav").read_bytes()
        for bad in (b"no sound", data[:36], data.replace(b"\x10\x00data", b"\x08\x00data", 1)):
            pathlib.Path(self.tmp.name, "bad.wav").write_bytes(bad)
            with self.assertRaises(ValueError):
                self.wav.layout(os.path.join(self.tmp.name, "bad.wav"))
            self.assertIn("1 not readable", self.run_tool("audiobook-voice-check", "check_audio", "bad.wav")[1])


class Overwrite(unittest.TestCase):
    """No script replaces a file that is already there, unless it is told to."""

    def test_results_stay(self):
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "s.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            pathlib.Path(tmp, "s.txt").write_text(SOURCE, encoding="utf-8")
            pathlib.Path(tmp, "v.json").write_text('{"narration": "calm", "voice_id": "v", "model": "m", '
                                                   '"price": {"per_chars": 50, "credits": 1}}', encoding="utf-8")
            kept = pathlib.Path(tmp, "kept.txt")

            def run(skill, name, *args):
                return subprocess.run([sys.executable, tool(skill, name), *args], cwd=tmp, capture_output=True, text=True)
            for command in (("audiobook-recording", "build_jobs", "s.json", "--config", "v.json", "--out", "kept.txt"),
                            ("audiobook-text-preparation", "clean_text", "s.txt", "--out", "c.txt", "--report", "kept.txt")):
                kept.write_text("old", encoding="utf-8")
                r = run(*command)
                self.assertEqual((r.returncode, kept.read_text(encoding="utf-8")), (1, "old"), r.stderr)
                self.assertFalse(pathlib.Path(tmp, "c.txt").exists())
                r = run(*command, "--overwrite")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertNotEqual(kept.read_text(encoding="utf-8"), "old")

            # a finished job file, used again
            again = ("audiobook-recording", "build_jobs", "s.json", "--config", "v.json", "--previous", "j.json", "--reuse",
                     "r.csv", "--out", "j2.json", "--overwrite")
            self.assertEqual(run(*again[:5], "--out", "j.json").returncode, 0)
            self.assertIn("no approved take", run(*again).stdout)
            path = pathlib.Path(tmp, "j.json")
            path.write_text(json.dumps([{**j, "take": "1.wav"} for j in json.loads(path.read_text(encoding="utf-8"))]),
                            encoding="utf-8")
            self.assertIn("\n0 jobs", run(*again).stdout)
            self.assertIn("1.wav", pathlib.Path(tmp, "r.csv").read_text(encoding="utf-8"))
            pathlib.Path(tmp, "v.json").write_text('{"narration": "calm"}', encoding="utf-8")
            self.assertIn("needs voice_id and model", run(*again).stderr)


def page(n, *lines):
    return "\n".join(["   THE LAST JUG", "", *lines, "", f"      {n}"])


class Clean(unittest.TestCase):
    tool = load("audiobook-text-preparation", "clean_text")

    def test_pages_become_paragraphs(self):
        raw = "\f".join([page(1, "CHAPTER I", "", "The old ferry-", "man waited by the well-", "known river and"),
                         page(2, "looked at the jug.", "", "Nobody came."),
                         page(3, "CHAPTER III", "", "The well-known river rose.")])
        paras, info = self.tool.clean(raw)
        self.assertEqual(paras, ["CHAPTER I", "The old ferryman waited by the well-known river and looked at the jug.",
                                 "Nobody came.", "CHAPTER III", "The well-known river rose."])
        self.assertEqual([k for k, _, _ in info["removed"]].count("page number"), 3)
        self.assertEqual([k for k, _, _ in info["removed"]].count("running head"), 3)
        found, notes = self.tool.headings(paras, info["heads"])
        self.assertEqual([i for i, _ in found], [1, 4])
        self.assertEqual(len(notes), 1)

    def test_indent_decides_at_a_page_break(self):
        raw = "\f".join(["  He saw the\nold jug.\n  She asked the", "  Yes.\n  No.\nand more", "Potter for it.\nHe laughed.\n  Then he left.",
                         "  A new day came\nand went\nlike\nthe last."])
        paras, info = self.tool.clean(raw)
        self.assertEqual(paras, ["He saw the old jug.", "She asked the", "Yes.", "No. and more Potter for it. He laughed.",
                                 "Then he left.",
                                 "A new day came and went like the last."])
        self.assertEqual(info["notes"], [])

    def test_doubtful_lines_are_kept(self):
        paras, info = self.tool.clean("It was\n\n1832\n\nPre- and\npostwar, single-\nor double\n\nRoses\nAre\nRed\n")
        self.assertEqual(paras, ["It was", "1832", "Pre- and postwar, single- or double", "Roses\nAre\nRed"])
        self.assertIn("1832", info["notes"][0])
        self.assertEqual(info["verse"], [4])

    def test_epub_in_reading_order_without_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "b.epub")
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("META-INF/container.xml", '<c xmlns="u"><rootfile full-path="O/b.opf"/></c>')
                z.writestr("O/b.opf", '<p xmlns="u"><item id="a" href="a%20b.xhtml"/><item id="z" href="z.xhtml"/>'
                                      '<itemref idref="z"/><itemref idref="a"/></p>')
                z.writestr("O/z.xhtml", "<html><head><title>No</title></head><body><h1>The Well</h1><p>He came<span "
                                        'class="footnote">An <span>old</span> custom.</span> at\nnight.</p></body></html>')
                z.writestr("O/a b.xhtml", "<body><p>He &amp; she<br/>left.</p></body>")
            raw, notes = self.tool.read_epub(path)
        paras, info = self.tool.clean(raw)
        self.assertEqual(paras, ["The Well", "He came at night.", "He & she left."])
        self.assertEqual(notes, [("note", "z.xhtml", "An old custom.")])
        self.assertEqual(info["heads"], {1})


class Readings(unittest.TestCase):
    tool = load("audiobook-text-preparation", "find_readings")

    def test_finds_what_a_voice_misreads(self):
        found = self.tool.find("Dr. Hale met Louis XIV in 1832, z. B. on the 3rd at 10:30. He paid $5 & left it. At 5 % he sat.")
        self.assertEqual(list(found), ["Dr.", "XIV", "1832", "z. B.", "3rd", "10:30", "$5", "&", "5 %"])

    def test_plain_text_gives_nothing(self):
        self.assertEqual(self.tool.find(SOURCE), {})

    def test_filled_rows_survive(self):
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "t.txt").write_text("Dr. Hale, 1832.", encoding="utf-8")
            pathlib.Path(tmp, "r.csv").write_text("written;spoken;note\nDr.;Doctor;x\n", encoding="utf-8")
            subprocess.run([sys.executable, self.tool.__file__, "t.txt", "--out", "r.csv"], cwd=tmp, check=True,
                           capture_output=True)
            text = pathlib.Path(tmp, "r.csv").read_text(encoding="utf-8")
        self.assertIn("Dr.;Doctor;x", text)
        self.assertEqual(text.count("Dr.;"), 1)
        self.assertIn("1832;;", text)


class Again(unittest.TestCase):
    cfg = {"narration": "calm", "voice_id": "v1", "model": "m1", "settings": {"stability": 0.5}, "price": {"per_chars": 50, "credits": 1}}

    def rebuild(self, script, old, take="take-1.wav", **changed):
        reused = []
        for j in old:
            j["take"] = take
        return jobs.build(script, {**self.cfg, **changed}, {}, jobs.recorded(old), reused, 1 + max(j["job"] for j in old)), reused

    def test_nothing_changed_costs_nothing(self):
        old = jobs.build(EXAMPLE, self.cfg, {})
        old[0]["pieces"][0]["text"] += " by hand"
        new, reused = self.rebuild(EXAMPLE, old)
        self.assertEqual(new, [])
        self.assertEqual(len(reused), sum(len(j["pieces"]) for j in old))

    def test_only_the_changed_piece_is_recorded(self):
        old, s = jobs.build(EXAMPLE, self.cfg, {}), copy.deepcopy(EXAMPLE)
        s["paragraphs"][4]["parts"][0]["text"] = "Then he knew."
        new, _ = self.rebuild(s, old)
        self.assertEqual([[x["text"] for x in j["pieces"]] for j in new], [["Then he knew."]])
        self.assertEqual(new[0]["job"], len(old) + 1)

    def test_a_take_is_used_once(self):
        def script(n):
            return {"paragraphs": [paragraph(("narration", None, "He left."))] * n}
        new, reused = self.rebuild(script(2), jobs.build(script(1), self.cfg, {}))
        self.assertEqual((len(new), len(reused)), (1, 1))

    def test_another_voice_is_recorded_again(self):
        for changed in ({"voice_id": "v2"}, {"model": "m2"}, {"settings": {"stability": 0.6}}):
            new, reused = self.rebuild(EXAMPLE, jobs.build(EXAMPLE, self.cfg, {}), **changed)
            self.assertEqual(reused, [], changed)
            self.assertTrue(new)

    def test_only_an_approved_take_is_reused(self):
        self.assertEqual(self.rebuild(EXAMPLE, jobs.build(EXAMPLE, self.cfg, {}), take="")[1], [])
        reused = self.rebuild(EXAMPLE, jobs.build(EXAMPLE, self.cfg, {}), take="take-2.wav")[1]
        self.assertEqual({r["old_take"] for r in reused}, {"take-2.wav"})

    def test_old_job_files_are_not_trusted_silently(self):
        old = jobs.build(EXAMPLE, self.cfg, {})
        for j in old:
            for key in ("voice_id", "model", "settings", "take"):
                del j[key]
        self.assertEqual(jobs.recorded(old), {})
        self.assertEqual(len(jobs.explain(old, self.cfg)), 1)
        self.assertTrue(jobs.recorded(jobs.trusted(old, self.cfg)))

    def test_numbers_inside_numbers_stay(self):
        self.assertEqual(jobs.speak("3 or 3,5 at 10:30, then 3.", {"3": "three", "30": "x"}),
                         "three or 3,5 at 10:30, then three.")


class Balance(unittest.TestCase):
    def test_level_and_pace(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy missing")
        tool = load("audiobook-voice-check", "check_balance")
        rate = 8000
        tone = 0.1 * np.sin(2 * np.pi * 200 * np.arange(4 * rate) / rate)
        rest = np.zeros(2 * rate)
        plain = tool.measure(tone, rate)
        paused = tool.measure(np.concatenate([tone[:2 * rate], rest, tone[2 * rate:]]), rate)
        self.assertAlmostEqual(plain[0], paused[0], delta=0.1)
        self.assertAlmostEqual(plain[1], paused[1], delta=0.1)
        rows = [(str(i), *plain, 60) for i in range(5)]
        rows += [("loud", *tool.measure(tone * 1.5, rate), 60), ("fast", *plain, 80), ("empty", *tool.measure(rest, rate), 60)]
        self.assertEqual([(n, k) for n, k, _ in tool.compare(rows, 2, 12)[2]],
                         [("loud", "louder"), ("fast", "faster"), ("empty", "silent")])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg missing")
class Master(unittest.TestCase):
    def test_level_length_and_damage(self):
        tool = ROOT / "skills/audiobook-mix-and-package/scripts/check_master.py"
        with tempfile.TemporaryDirectory() as tmp:
            for name, volume, seconds in (("good.wav", "-15dB", 5), ("loud.mp3", "0dB", 5), ("short.wav", "-15dB", 3)):
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"aevalsrc=sin(2*PI*1000*t):d={seconds}",
                                "-af", f"volume={volume}", os.path.join(tmp, name)], check=True)
            pathlib.Path(tmp, "broken.mp3").write_bytes(b"no audio")

            def run(name):
                r = subprocess.run([sys.executable, tool, name, "--master", "good.wav"], cwd=tmp, capture_output=True,
                                   text=True)
                return r.returncode, r.stdout
            self.assertEqual(run("good.wav")[0], 0, run("good.wav")[1])
            code, text = run("loud.mp3")
            self.assertEqual(code, 1)
            self.assertIn("true peak", text.split("PROBLEM", 1)[1])
            self.assertIn("the master has", run("short.wav")[1])
            self.assertEqual(run("broken.mp3")[0], 1)


@unittest.skipUnless(importlib.util.find_spec("parselmouth"), "praat-parselmouth missing")
class Names(unittest.TestCase):
    """A made-up voice says a name of two or three syllables, with a neighbour sound close by."""

    @classmethod
    def setUpClass(cls):
        import numpy as np
        cls.np = np
        cls.tool = load("audiobook-voice-check", "check_names")

    def vowel(self, seconds, level, pitch, formants):
        np = self.np
        t = np.arange(int(seconds * 22050)) / 22050
        wave = sum(np.sin(2 * np.pi * pitch * k * t) * sum(np.exp(-((pitch * k - f) / 150) ** 2) for f in formants)
                   for k in range(1, 40))
        edge = np.minimum(1, np.minimum(t, t[::-1]) / 0.01)
        return wave * edge * 10 ** (level / 20) * 0.1

    def word(self, *syllables):
        np = self.np
        gap = np.zeros(int(0.05 * 22050))
        sounds = [(500, 1500), (350, 2300), (700, 1200)]
        parts = [gap, gap, self.vowel(0.1, -3, 120, (450, 900)), gap]
        for (seconds, level, pitch), f in zip(syllables, sounds):
            parts += [self.vowel(seconds, level, pitch, f), gap]
        return np.concatenate([*parts, gap, gap]) + np.random.default_rng(1).normal(0, 1e-5, sum(map(len, parts)) + 2 * len(gap))

    def run_tool(self, words, stress, retakes=()):
        import wave
        with tempfile.TemporaryDirectory() as tmp:
            rows = ["name;file;start_s;end_s;retake"]
            for i, w in enumerate(words):
                with wave.open(os.path.join(tmp, f"{i}.wav"), "wb") as f:
                    f.setparams((1, 2, 22050, 0, "NONE", ""))
                    f.writeframes((self.np.clip(w, -1, 1) * 32767).astype("<i2").tobytes())
                shift = (i % 3 - 1) * 0.04
                rows.append(f"Tamira;{i}.wav;{0.25 + shift:.2f};{len(w) / 22050 - 0.15 + shift:.2f};{'yes' if i in retakes else ''}")
            pathlib.Path(tmp, "places.csv").write_text("\n".join(rows), encoding="utf-8")
            pathlib.Path(tmp, "names.csv").write_text(f"written;spoken;note;stress\nTamira;Tamira;;{stress}\nOlen;Olen;;\n", encoding="utf-8")
            r = subprocess.run([sys.executable, self.tool.__file__, "--places", "places.csv", "--names", "names.csv",
                                "--audio", "."], cwd=tmp, capture_output=True, text=True)
            self.assertEqual(r.stderr, "")
            return r.returncode, r.stdout

    def test_one_wrong_stress_is_found(self):
        good = [self.word((0.09, -2, 140), (0.15 + n / 100, -1, 160), (0.09, -3, 130)) for n in range(4)]
        self.assertEqual(self.run_tool(good, "2/3")[0], 0, self.run_tool(good, "2/3")[1])
        bad = self.word((0.15, 0, 160), (0.05, -13, 140), (0.09, -3, 130))
        code, text = self.run_tool([*good, bad], "2/3")
        self.assertEqual(code, 1, text)
        marked = [x for x in text.splitlines() if "CHECK" in x]
        self.assertEqual([x.split()[0] for x in marked], ["4.wav"], text)
        self.assertIn("No stress given, not checked: Olen", text)

    def test_retakes_are_no_yardstick(self):
        good = [self.word((0.09, -2, 140), (0.15, -1, 160)) for _ in range(3)]
        bad = [self.word((0.15, 0, 160), (0.05, -13, 140)) for _ in range(4)]
        _, text = self.run_tool([*good, *bad], "2/2", retakes=range(3, 7))
        self.assertEqual([x.split()[0] for x in text.splitlines() if "CHECK" in x],
                         ["3.wav", "4.wav", "5.wav", "6.wav"], text)

    def test_too_few_to_compare(self):
        code, text = self.run_tool([self.word((0.09, -2, 140), (0.15, -1, 160))] * 2, "2/2")
        self.assertEqual(code, 1)
        self.assertIn("fewer than 3", text)

    def test_names_are_located_through_the_script(self):
        heard = [("then", 0, 1), ("tameera", 1, 2), ("spoke", 2, 3), ("to", 3, 4), ("tamira", 4, 5)]
        self.assertEqual(self.tool.locate("Then Tamira spoke to Tamira.", heard, ["Tamira"]),
                         [("Tamira", 1, 2), ("Tamira", 4, 5)])
        self.assertEqual(self.tool.locate("Then Tamira spoke.", [("then", 0, 1), ("spoke", 2, 3)], ["Tamira"]),
                         [("Tamira", None, None)])


class Skills(unittest.TestCase):
    def test_frontmatter(self):
        for path in (ROOT / "skills").glob("*/SKILL.md"):
            head = path.read_text(encoding="utf-8").split("---")[1]
            self.assertIn(f"name: {path.parent.name}\n", head)
            description = re.search(r"description: (.+)", head)[1]
            self.assertLessEqual(len(description), 1024, path)
            self.assertNotIn(": ", description, path)

    def test_mentioned_files_exist(self):
        for path in (ROOT / "skills").glob("*/SKILL.md"):
            for name in re.findall(r"(?:scripts|references)/[\w-]+\.(?:py|md)", path.read_text(encoding="utf-8")):
                self.assertTrue((path.parent / name).exists(), f"{path}: {name}")


def feeling(kind, text, strength="", speaker=None, **more):
    return {"type": kind, "speaker": speaker, "text": text,
            "feeling": {"suggested": "heartrending", "why": "she begs for him", "strength": strength, **more}}


def told(text):
    return {"type": "narration", "text": text}


class ReleaseOnMerge(unittest.TestCase):
    """The script that publishes a merged version, with a stand-in for gh."""

    version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]

    def publish(self, *tags, notes=None):
        folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        shutil.copytree(ROOT / ".claude-plugin", folder / ".claude-plugin")
        shutil.copytree(ROOT / ".github", folder / ".github")
        if notes is not None:
            (folder / f".github/releases/{self.version}.md").write_text(notes, encoding="utf-8")
        gh = folder / "gh"
        gh.write_text('#!/bin/sh\nif [ "$1" = api ]; then cat "$RUNNER_TEMP/tags"; else printf "%s\\n" "$@" > "$RUNNER_TEMP/call"; fi\n')
        gh.chmod(0o755)
        (folder / "tags").write_text("".join(f"{t}\n" for t in tags))
        env = {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}", "RUNNER_TEMP": str(folder),
               "GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": "abc"}
        run = subprocess.run(["bash", ".github/scripts/release.sh"], cwd=folder, env=env, capture_output=True, text=True)
        call = folder / "call"
        text = folder / "notes.md"
        return run, call.read_text().splitlines() if call.exists() else None, text.read_text(encoding="utf-8") if text.exists() else None

    def test_a_new_version_is_published_with_its_notes(self):
        run, call, notes = self.publish("v1.0.0", f"v{self.version}0")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(call[:3], ["release", "create", f"v{self.version}"])
        self.assertIn("abc", call)
        self.assertTrue(call[call.index("--title") + 1].startswith(self.version))
        self.assertFalse(notes.startswith(("#", "\n")))

    def test_a_published_version_stays_untouched(self):
        run, call, _ = self.publish(f"v{self.version}")
        self.assertEqual((run.returncode, call), (0, None))

    def test_notes_without_a_title_stop_it(self):
        run, call, _ = self.publish(notes="No title\n\nText\n")
        self.assertEqual((run.returncode, call), (1, None))
        self.assertIn("first line", run.stderr)


class MovingPassages(unittest.TestCase):
    CFG = {"narration": "calm"}

    def texts(self, *parts, **cfg):
        script = {"paragraphs": [{"id": "1", "parts": list(parts)}]}
        return [j["text"] for j in jobs.build(script, {**self.CFG, **cfg}, {"Ina": "Éna"})]

    def test_passage_is_one_breath_with_its_sentences(self):
        made = self.texts(told("The gate fell shut. Ina wept and called:"),
                          feeling("speech", "“O my child!”", "heartrending", "Ina", direction="crying"),
                          told("No one answered. Night came."))
        self.assertEqual(made, ["[calm] The gate fell shut.\n\nNight came.",
                                "[calm] Éna wept and called: [crying] “O my child!” [calm] No one answered."])

    def test_directions_by_strength_and_teller(self):
        self.assertEqual(self.texts(feeling("speech", "“O night!”", "moving")),
                         ["[soft, slow, tender, moved, sorrowful] “O night!”"])
        self.assertEqual(self.texts(feeling("verse", "O night,", "moving"), feeling("verse", "O star.", "heartrending"),
                                    feelings={"moving": "tender", "heartrending": "broken"}),
                         ["[tender] O night, [broken] O star."])
        self.assertEqual(self.texts(feeling("speech", "“O night,", "moving"), feeling("speech", "O star.”", "moving"),
                                    feelings={"moving": "tender"}), ["[tender] “O night, O star.”"])

    def test_the_narrator_stays_calm(self):
        # marked in an older script, with or without a choice
        for chosen in ("heartrending", ""):
            wept = feeling("narration", "She wept bitterly.", chosen)
            self.assertEqual(self.texts(wept, feeling("speech", "“O night!”", "moving"), feelings={"moving": "tender"}),
                             ["[calm] She wept bitterly. [tender] “O night!”"])
            self.assertEqual(jobs.undecided({"paragraphs": [{"id": "1", "parts": [wept]}]}), [])
        s = copy.deepcopy(EXAMPLE)
        part = next(x for p in s["paragraphs"] for x in p["parts"] if x["type"] == "narration")
        part["feeling"] = {"suggested": "moving", "why": "she weeps", "strength": "moving"}
        self.assertIn("the narrator stays calm", " ".join(reading.check(s, SOURCE)[0]))

    def test_calm_choice_changes_nothing(self):
        plain = {"type": "speech", "speaker": None, "text": "“O night!”"}
        self.assertEqual(self.texts(feeling("speech", "“O night!”", "calm"), told("she said.")),
                         self.texts(plain, told("she said.")))

    def test_tag_stays_with_its_own_speech(self):
        made = self.texts({"type": "speech", "speaker": None, "text": "“Go,”"}, told("he said."),
                          feeling("speech", "“O father!”", "moving"), feelings={"moving": "tender"})
        self.assertEqual(made, ["[calm] “Go,” he said.", "[tender] “O father!”"])

    def test_two_passages(self):
        cfg = {"feelings": {"moving": "tender"}}
        one, two = (feeling("speech", x, "moving") for x in ("“O night,”", "“take me!”"))
        self.assertEqual(self.texts(one, told("she sang,"), two, **cfg), ["[tender] “O night,” [calm] she sang, [tender] “take me!”"])
        self.assertEqual(self.texts(one, told("she sang. She waited."), two, **cfg),
                         ["[tender] “O night,” [calm] she sang.", "[calm] She waited. [tender] “take me!”"])

    def test_nothing_is_planned_before_the_choice(self):
        def run(script, *options):
            with tempfile.TemporaryDirectory() as tmp:
                pathlib.Path(tmp, "s.json").write_text(json.dumps(script), encoding="utf-8")
                pathlib.Path(tmp, "v.json").write_text(json.dumps(self.CFG), encoding="utf-8")
                r = subprocess.run([sys.executable, tool("audiobook-recording", "build_jobs"), "s.json", "--config", "v.json",
                                    *options], cwd=tmp, capture_output=True, text=True)
                made = pathlib.Path(tmp, "jobs.json")
                return r, json.loads(made.read_text(encoding="utf-8")) if made.exists() else None
        passage = feeling("speech", "“O my child!”", speaker="Ina")
        script = {"paragraphs": [{"id": "1", "parts": [told("She called:"), passage, told("Silence.")]},
                                 {"id": "2", "parts": [told("Day broke.")]}]}
        r, made = run(script)
        self.assertEqual((r.returncode, made), (1, None))
        self.assertIn("not searched", r.stderr)
        script["feelings_checked"] = True
        r, made = run(script)
        self.assertEqual((r.returncode, made), (1, None))
        self.assertIn("1: heartrending suggested, not decided", r.stdout)
        r, made = run(script, "--both", "1", "2")
        self.assertEqual([j["strength"] for j in made], ["moving", "heartrending"], r.stderr)
        self.assertIn("close to tears] “O my child!” [calm] Silence.", made[1]["text"])
        self.assertIn("none of these", run(script, "--both", "2")[0].stderr)
        passage["feeling"]["strength"] = "moving"
        self.assertEqual(len(run(script)[1]), 2)

    def test_reading_script(self):
        s = copy.deepcopy(EXAMPLE)
        del s["feelings_checked"]
        self.assertIn("not searched", reading.check(s, SOURCE)[0][0])
        s["feelings_checked"] = True
        part = next(x for p in s["paragraphs"] for x in p["parts"] if x["type"] == "speech")
        part["feeling"] = {"suggested": "moving", "why": "he understands", "strength": ""}
        errors, notes = reading.check(s, SOURCE)
        self.assertEqual((errors, len(notes)), ([], 1))
        self.assertIn("Suggested: moving, because he understands. Chosen: open.", reading.markdown(s))
        part["feeling"] = {"suggested": "loud", "strength": "loud"}
        self.assertEqual(len(reading.check(s, SOURCE)[0]), 2)
        for p in s["paragraphs"]:
            p["parts"][0].update(type="speech", feeling={"suggested": "moving", "why": "x", "strength": "moving"})
        self.assertIn("nothing does", reading.check(s, SOURCE)[1][0])


class Rhythms(unittest.TestCase):
    def test_every_pattern_fills_its_bar(self):
        text = (ROOT / "skills/oriental-music/references/rhythms.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| ([^|]+) \| `([DTStk_-]+)` \|", text, re.M)
        self.assertEqual(len(rows), 15)
        for name, pattern in rows:
            self.assertEqual(len(pattern), 8 if "2/4" in name else 16, name)
        for name, pattern in re.findall(r"^\| ([^|]+) \| `([DT· ]+)` \|", text, re.M):
            self.assertEqual(len(pattern.split()), 8, name)

    def test_regional_patterns_fill_their_metre(self):
        text = (ROOT / "skills/oriental-music/references/countries.md").read_text(encoding="utf-8")
        lengths = [len(pattern) for pattern in re.findall(r"`([DTKGtk_-]{8,})`", text)]
        # Nubian, Jurjina 10/8, Khaleeji twice, Chaabi with its counter layer, Karsilama 9/8
        self.assertEqual(lengths, [16, 20, 8, 8, 24, 24, 18])

    def test_maqam_table_is_complete(self):
        text = (ROOT / "skills/oriental-music/references/maqam.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| (?!Maqam|---)([^|]+) \| ([^|]+) \| ([^|]+) \|$", text, re.M)
        self.assertEqual(len(rows), 38)
        scales = [re.match(r"(?:[A-G][b#½]? ?){7,8}(?=,|\(|$| |\|)", notes) for _, notes, _ in rows]
        self.assertGreaterEqual(sum(map(bool, scales)), 31)


if __name__ == "__main__":
    unittest.main()
