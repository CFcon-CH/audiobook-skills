import copy
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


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
        errors = " ".join(reading.check(s)[0])
        for text in ("stress phrase", "do not add up", "without a speaker"):
            self.assertIn(text, errors)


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
            helper = text[text.index("def safe_path"):].split("\n\n\n")[0]
            scope = {"os": os, "sys": sys}
            exec(helper, scope)
            safe = scope["safe_path"]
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


if __name__ == "__main__":
    unittest.main()
