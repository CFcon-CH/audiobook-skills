"""Runs the scripts as a user does: with files, options and mistakes."""
import contextlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from unittest import mock

import numpy as np

import test_scripts
from test_scripts import EXAMPLE, ROOT, SOURCE, load, tool

RATE = 44100
NOISE = np.random.default_rng(1)
SCRIPTS = sorted(p for p in (ROOT / "skills").glob("*/scripts/*.py") if "argparse" in p.read_text(encoding="utf-8"))


class Folder(unittest.TestCase):
    """A project folder that is thrown away after the test."""

    def setUp(self):
        home = os.getcwd()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, home)
        os.chdir(tmp.name)

    def write(self, name, content):
        path = pathlib.Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")

    def sound(self, name, x, rate=RATE, kind=1, bits=16):
        """Samples between -1 and 1 as a WAV."""
        wav, rp = load("audiobook-recording", "wav"), load("audiobook-recording", "replace_passage")
        form = wav.Layout(kind, 1, rate, bits, 0, 0)
        data = rp.encode(np.asarray(x)[:, None] * 2 ** 15, form)
        self.write(name, wav.header(form, len(data)) + data)

    def run_main(self, module, *args):
        """Exit code and everything the script says."""
        text = io.StringIO()
        with mock.patch.object(sys, "argv", [module.__file__, *map(str, args)]), \
                contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            try:
                code = module.main()
            except SystemExit as e:
                code = e.code
                if isinstance(code, str):
                    print(code)
                    code = 1
        return code or 0, text.getvalue()

    def check(self, module, *args, code=0, says=()):
        got, text = self.run_main(module, *args)
        self.assertEqual(got, code, text)
        for part in [says] if isinstance(says, str) else says:
            self.assertIn(part, text)
        return text


def tone(seconds, pitch=170.0, level=0.2, rate=RATE):
    """A voice-like sound with overtones. pitch may be a pair: from, to."""
    n = int(seconds * rate)
    f = np.linspace(*pitch, n) if isinstance(pitch, tuple) else np.full(n, pitch)
    phase = 2 * np.pi * np.cumsum(f) / rate
    return level * sum(np.sin(k * phase) / k for k in range(1, 8)) / 2


def gap(seconds, rate=RATE):
    return np.zeros(int(seconds * rate))


class Everywhere(Folder):
    def test_every_script_explains_itself(self):
        for path in SCRIPTS:
            r = subprocess.run([sys.executable, path, "--help"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_paths_outside_are_refused(self):
        for path in SCRIPTS:
            module = load(path.parent.parent.name, path.stem)
            self.assertEqual(module.safe_path("a.wav"), os.path.join(os.path.realpath("."), "a.wav"))
            with self.assertRaises(SystemExit, msg=path):
                module.safe_path("../a.wav")


class ReadingScript(Folder):
    tool = load("audiobook-reading-direction", "check_reading")

    def test_all_faults_at_once(self):
        part = {"type": "narration", "text": "He said: »Go."}
        good = {"pace": "calm", "sense": "x", "stress": ["*Go*"]}
        self.write("s.json", {"feelings_checked": True, "paragraphs": [
            {"id": "1", "text": "He said: »Go.", "parts": [part], "reading": good},
            {"id": "1", "text": "Go.", "parts": [], "reading": {"pace": "calm", "stress": ["Go"]}},
            {"id": "2", "text": "Go.", "parts": [{"type": "song", "text": "Go."}], "reading": good}]})
        self.check(self.tool, "s.json", code=1, says=[
            "used twice", "don't come out even", "no parts", "unknown part type", "no 'sense'", "no *word* marked",
            "Keep the strongest ones", "wording not compared"])
        self.write("empty.json", {})
        self.check(self.tool, "empty.json", code=1, says="no paragraphs")

    def test_notes(self):
        self.write("s.json", EXAMPLE)
        self.write("s.txt", SOURCE)
        for _ in range(2):
            self.check(self.tool, "s.json", "--source", "s.txt", "--markdown", "n.md", says="0 errors")
        text = pathlib.Path("n.md").read_text(encoding="utf-8")
        for p in EXAMPLE["paragraphs"]:
            self.assertIn(p["reading"]["sense"], text)
        small = {"paragraphs": [{"id": "1", "text": "Go.", "parts": [{"type": "narration", "text": "Go."}],
                                 "reading": {"pace": "calm", "sense": "x", "watch": ["the o"]}}]}
        self.assertIn("Watch: the o", self.tool.markdown(small))

    def test_wrong_lists(self):
        self.write("s.json", EXAMPLE)
        self.write("s.txt", SOURCE)
        self.check(self.tool, "s.json", "--changes", "c.csv", code=2, says="needs --source")
        self.write("c.csv", "a;b\n1;2\n")
        self.check(self.tool, "s.json", "--source", "s.txt", "--changes", "c.csv", code=1, says="is not a list")

    def test_space_between_parts_is_no_change(self):
        p = {"id": "1", "text": "»Go«, he said .", "parts": [{"text": "»Go«"}, {"text": ", he said!"}]}
        found = self.tool.compare({"paragraphs": [p]})
        self.assertEqual([c[3:] for c in found], [("said .", "said!")])


class Recording(Folder):
    build = load("audiobook-recording", "build_jobs")
    join = load("audiobook-recording", "join_paragraphs")
    replace = load("audiobook-recording", "replace_passage")

    def test_jobs(self):
        self.write("s.json", {"feelings_checked": True, "paragraphs": [
            {"id": "1", "parts": [{"type": "verse", "text": "Ina sang of 3 roses."}]},
            {"id": "2", "parts": [{"type": "narration", "text": "Ina left."}]},
            {"id": "3", "parts": [{"type": "speech", "speaker": "Ina", "text": "»Well.«"}]}]})
        self.write("v.json", {"narration": "calm", "verse": "lyrical", "max_chars": 12})
        self.write("n.csv", "written;spoken;note\nIna;Éna;x\n;;\n")
        self.check(self.build, "s.json", "--config", "v.json", "--names", "n.csv", "--out", "j.json",
                   says=["no direction for Ina", "above the limit", "3 jobs"])
        made = json.loads(pathlib.Path("j.json").read_text(encoding="utf-8"))
        self.assertEqual(made[0]["text"], "[lyrical] Éna sang of 3 roses.")
        self.write("j.json", [{**job, "take": "1.wav"} for job in made])
        config = {"narration": "calm", "verse": "lyrical", "voice_id": "v", "model": "m"}
        self.write("v.json", config)
        options = ("s.json", "--config", "v.json", "--names", "n.csv", "--previous", "j.json")
        self.check(self.build, *options, code=2, says="belong together")
        self.check(self.build, *options, "--reuse", "r.csv", "--out", "j.json", code=2, says="would overwrite")
        self.check(self.build, *options, "--reuse", "r.csv", "--out", "k.json", says="another voice, model or settings")
        for job in made:
            for key in ("voice_id", "model", "settings", "take"):
                del job[key]
        self.write("j.json", made)
        self.check(self.build, *options, "--reuse", "r2.csv", "--out", "k2.json", says=["don't say with which", "3 jobs"])
        self.check(self.build, *options, "--reuse", "r3.csv", "--out", "k3.json", "--trust-old", says="0 jobs")

    def test_join_refuses(self):
        self.write("s.json", {"paragraphs": [{"id": "1", "text": "a"}, {"id": "2", "text": "b"}]})
        options = ("s.json", "--audio", ".", "--out", "o.wav")
        self.sound("1.wav", tone(0.1))
        self.check(self.join, *options, code=1, says="Missing recordings")
        self.write("2.wav", "no sound")
        self.check(self.join, *options, code=1, says="is not a WAV file")
        self.sound("2.wav", tone(0.1), bits=24)
        self.check(self.join, *options, code=1, says="different format")
        self.assertFalse(os.path.exists("o.wav"))
        self.sound("2.wav", tone(0.1))
        self.check(self.join, *options, says="2 paragraphs")

    def test_replace_refuses(self):
        self.sound("t.wav", np.concatenate([tone(1), gap(1), tone(1), gap(1), tone(1)]))
        self.sound("s.wav", tone(0.9))
        place = ("--start", 1.5, "--end", 3.5)
        self.check(self.replace, "t.wav", "s.wav", *place, "--out", "t.wav", "--overwrite", code=1, says="new name")
        self.check(self.replace, "t.wav", "s.wav", "--start", 1.5, "--end", 9, "--out", "o.wav", code=1, says="inside the track")
        self.check(self.replace, "t.wav", "s.wav", "--start", 2.5, "--end", 3.5, "--out", "o.wav", code=1, says="start point")
        self.sound("slow.wav", tone(0.9), rate=22050)
        self.check(self.replace, "t.wav", "slow.wav", *place, "--out", "o.wav", code=1, says="Sample rate")
        self.write("bad.wav", "no sound")
        self.check(self.replace, "t.wav", "bad.wav", *place, "--out", "o.wav", code=1, says="is not a WAV file")
        self.sound("silent.wav", gap(0.5))
        self.check(self.replace, "t.wav", "silent.wav", *place, "--out", "o.wav", code=1, says="is silent")
        with mock.patch.object(self.replace, "encode", lambda x, form: b""):
            self.check(self.replace, "t.wav", "s.wav", *place, "--out", "broken.wav", code=1, says="Check failed")
        self.check(self.replace, "t.wav", "s.wav", *place, "--out", "o.wav", "--keep-level", says="length unchanged")
        self.assertEqual(self.replace.loudness(np.zeros((10, 1))), float("-inf"))

    def test_studio_header(self):
        wav = load("audiobook-recording", "wav")
        form = wav.Layout(wav.FLOAT, 2, 48000, 32, 0, 0)
        # the long form of the format block, as most studio programs write it for 24 bit and float
        block = b"\xfe\xff" + wav.header(form, 8)[22:36] + b"\x16\x00\x20\x00\x03\x00\x00\x00\x03\x00" + bytes(14)
        self.write("x.wav", b"RIFF\x00\x00\x00\x00WAVEfmt \x28\x00\x00\x00" + block + b"data\x08\x00\x00\x00" + bytes(8))
        self.assertEqual(wav.layout("x.wav")[:4], form[:4])
        with self.assertRaises(ValueError):
            wav.header(form, 2 ** 32)


class Preparation(Folder):
    clean = load("audiobook-text-preparation", "clean_text")
    find = load("audiobook-text-preparation", "find_readings")

    def test_gutenberg_text_with_every_kind_of_note(self):
        self.write("b.txt", "Notice\n*** START OF THE BOOK ***\nCHAPTER 1\n\nHe came.\n\nRoses are\nRed and\nWhite\n\nCHAPTER three\n\n"
                            "xi\n\nHe left.\n*** END OF THE BOOK ***\nLicence")
        self.check(self.clean, "b.txt", "--out", "o.txt", "--report", "r.md", says="2 chapters found")
        report = pathlib.Path("r.md").read_text(encoding="utf-8")
        for part in ("Project Gutenberg notice", "line breaks kept", "CHAPTER three"):
            self.assertIn(part, report)
        self.check(self.clean, "b.txt", "--out", "part.txt", "--from", 2, "--to", 2, says="1 of 6")
        self.assertEqual(pathlib.Path("part.txt").read_text(encoding="utf-8"), "He came.\n")

    def test_line_without_indent_goes_on_after_a_page_break(self):
        raw = "\f".join(["  He saw it\nand went on\nto the well.", "Then he sat\ndown there.\n  She came\nas well."])
        paras, info = self.clean.clean(raw)
        self.assertEqual(len(paras), 2)
        self.assertIn("joined across a page break", info["notes"][0])

    def test_epub(self):
        with zipfile.ZipFile("b.epub", "w") as z:
            z.writestr("META-INF/container.xml", '<c xmlns="u"><rootfile full-path="b.opf"/></c>')
            z.writestr("b.opf", '<p xmlns="u"><item id="a" href="a.xhtml"/><itemref idref="a"/></p>')
            z.writestr("a.xhtml", '<body><h1></h1><p>He<img/> came.</p><div class="footnote">Old<div/> note.</div></body>')
        self.check(self.clean, "b.epub", "--out", "o.txt", says="1 removals")
        self.assertEqual(pathlib.Path("o.txt").read_text(encoding="utf-8"), "He came.\n")

    def test_mistakes(self):
        self.write("b.txt", "He came.")
        self.check(self.clean, "b.txt", "--out", "b.txt", code=2, says="three different files")
        self.check(self.clean, "b.txt", "--out", "o.txt", "--from", 5, code=2, says="between 1 and 1")
        self.write("b.pdf", b"%PDF-1.4")
        self.check(self.clean, "b.pdf", "--out", "o.txt", code=2, says="this is a PDF")
        self.write("old.txt", "Käse".encode("cp1252"))
        self.check(self.clean, "old.txt", "--out", "o.txt", code=2, says="--encoding cp1252")
        self.check(self.clean, "old.txt", "--out", "o.txt", "--encoding", "cp1252")
        with mock.patch.object(self.clean, "join_lines", lambda *a: "x"):
            self.check(self.clean, "b.txt", "--out", "lost.txt", code=1, says="Nothing was written")
        self.assertFalse(os.path.exists("lost.txt"))

    def test_chapter_numbers(self):
        self.assertEqual([self.clean.number(x) for x in ("12", "XIV", "three")], [12, 14, None])

    def test_readings(self):
        self.write("t.txt", "He left it. At 5 he came, at 5 she left.")
        self.check(self.find, "t.txt", "--out", "r.csv", says="1 new")
        self.assertIn("2x", pathlib.Path("r.csv").read_text(encoding="utf-8"))
        self.assertEqual(list(self.find.find("Is it he? Yes. No. 7 left.")), ["No.", "7"])
        self.check(self.find, "t.txt", "--out", "t.txt", code=2, says="different file")
        self.write("x.csv", "a;b\n")
        self.check(self.find, "t.txt", "--out", "x.csv", code=2, says="is not a list")


    def test_words_that_nobody_has_settled(self):
        finder = load("audiobook-text-preparation", "find_words")
        self.write("new.txt", "The salve of aloe smelled. Marek drank a café with Tamira. The end, the don't, the aloe.")
        self.write("old.json", {"paragraphs": [{"text": "The end of a salve."}]})
        self.write("names.csv", "written;spoken;note\nMarek;Marék;\nTamira;;\n")
        options = ("new.txt", "--names", "names.csv", "--known", "old.json", "--out", "w.csv")
        self.check(finder, *options, says="7 different words that nobody has settled, 2 with a hint")
        rows = pathlib.Path("w.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual([r.split(";")[0] for r in rows[1:]], ["aloe", "café", "smelled", "drank", "with", "Tamira", "don't"])
        self.assertIn("aloe;2;two vowels at the end;", rows[1])
        self.check(finder, *options, code=1, says="exists already")


class Word:
    def __init__(self, word, start, end):
        self.word, self.start, self.end = word, start, end


class Recogniser:
    """Stands in for faster-whisper and hears what lies beside the recording."""

    def __init__(self, *_, **__):
        pass

    def transcribe(self, path, **_):
        with open(path + ".heard", encoding="utf-8") as f:
            return [types.SimpleNamespace(words=[Word(*w) for w in json.load(f)])], None


WHISPER = mock.patch.dict(sys.modules, faster_whisper=types.SimpleNamespace(WhisperModel=Recogniser))
NO_WHISPER = mock.patch.dict(sys.modules, faster_whisper=None)


class VoiceCheck(Folder):
    words = load("audiobook-voice-check", "check_words")
    audio = load("audiobook-voice-check", "check_audio")
    balance = load("audiobook-voice-check", "check_balance")
    pitch = load("audiobook-voice-check", "check_pitch")
    names = load("audiobook-voice-check", "check_names")
    keep = load("audiobook-voice-check", "keep_names")
    corrections = load("audiobook-voice-check", "corrections")

    def test_wording(self):
        self.write("s.json", {"paragraphs": [{"id": "1", "text": "He came."}, {"id": "2", "text": "He left."}]})
        self.write("t/1.txt", "He came um.")
        self.check(self.words, "s.json", "--transcripts", "t", code=1, says=["word 3", "heard 'um'", "file missing: 2"])
        self.write("t/2.wav", b"")
        self.write("t/1.wav", b"")
        self.write("t/1.wav.heard", [["He", 0, 1], ["came.", 1, 2]])
        self.write("t/2.wav.heard", [["He", 0, 1], ["left,", 1, 2], ["yes", 2, 3]])
        with WHISPER:
            self.check(self.words, "s.json", "--audio", "t", code=1, says=["2  2.0 s", "1 differences"])
            self.write("t/2.wav.heard", [["He", 0, 1], ["left,", 1, 2]])
            self.check(self.words, "s.json", "--audio", "t", says="0 differences")
        with NO_WHISPER:
            self.check(self.words, "s.json", "--audio", "t", code=1, says="Install faster-whisper")
        self.check(self.words, "s.json", code=2, says="either --audio or --transcripts")

    def test_faults_in_the_sound(self):
        from scipy.signal import butter, sosfiltfilt
        voice = NOISE.normal(0, 0.05, 3 * RATE)
        dull = sosfiltfilt(butter(12, 7900, fs=RATE, output="sos"), voice)
        self.sound("good.wav", voice)
        self.check(self.audio, "good.wav", says="0 findings")
        self.sound("dull.wav", np.concatenate([voice, dull, voice]))
        self.check(self.audio, "dull.wav", code=1, says="muffled")
        click = tone(2, level=0.05)
        click[RATE:RATE + 4] = (0.9, -0.9, 0.9, -0.9)
        self.sound("click.wav", click + NOISE.normal(0, 0.06, len(click)) * (np.arange(len(click)) < RATE))
        self.check(self.audio, "click.wav", code=1, says="click: possible")
        self.sound("loud.wav", np.clip(tone(1, level=3), -1, 1))
        self.check(self.audio, "loud.wav", code=1, says="clipping")
        self.sound("cut.wav", np.concatenate([tone(1.0013), gap(0.1), np.ones(300) * 0.1, tone(1)]))
        self.check(self.audio, "cut.wav", code=1, says="dropout")
        self.sound("pause.wav", np.concatenate([tone(1), gap(4), tone(1)]))
        self.check(self.audio, "pause.wav", code=1, says="long pause: 4.0 s")
        self.sound("empty.wav", [])
        self.sound("short.wav", tone(0.01))
        self.sound("low.wav", tone(1, rate=16000), rate=16000)
        self.check(self.audio, "empty.wav", "short.wav", "low.wav", code=1, says=["empty.wav: empty", "16000 Hz is too low"])

    def test_level(self):
        self.write("s.json", {"paragraphs": [{"id": "1", "text": "He came."}]})
        self.sound("1.wav", tone(2))
        self.sound("2.wav", tone(2))
        self.sound("3.wav", tone(2, level=0.5))
        self.write("4.wav", "no sound")
        self.sound("5.wav", [])
        self.check(self.balance, "1.wav", "2.wav", "3.wav", "4.wav", "5.wav", "--script", "s.json", code=1,
                   says=["4.wav: cannot be read", "no paragraph 2", "fewer than 5", "3  louder", "5  silent"])
        self.check(self.balance, "1.wav", "2.wav", says="pace not checked")

    def test_pitch(self):
        self.write("s.json", {"paragraphs": [{"id": "1", "text": "Who came?"}, {"id": "2", "text": "He."}]})
        rest = np.concatenate([gap(0.7), tone(0.1), gap(0.7)])
        self.sound("1.wav", np.concatenate([tone(2), tone(0.4, (150.0, 200.0)), rest, tone(3)]))
        self.sound("2.wav", np.concatenate([tone(3), gap(0.7), tone(1, 260.0)]))
        self.check(self.pitch, "1.wav", "2.wav", "--script", "s.json",
                   says=["rising end", "paragraph holds a question", "pitch jump: 260 Hz"])
        text = self.check(self.pitch, "1.wav")
        self.assertNotIn("question", text)
        self.sound("3.wav", NOISE.normal(0, 1e-4, RATE))
        self.check(self.pitch, "3.wav", code=1, says="No voiced speech")
        self.assertEqual(self.pitch.stretches(np.full(9, np.nan), 0.01, 0.5), [])

    def test_names_through_the_recogniser(self):
        beat = np.concatenate([gap(0.2), tone(0.12, 140.0, 0.1), gap(0.05), tone(0.2, 165.0, 0.2), gap(0.2)])
        flat = np.concatenate([gap(0.2), tone(0.3, 140.0, 0.1), gap(0.27)])
        for n in range(1, 5):
            self.sound(f"a/{n}.wav", beat)
            self.write(f"a/{n}.wav.heard", [["Marek", 0.2, 0.57]])
        self.write("a/5.wav", b"")
        self.write("a/5.wav.heard", [])
        self.write("s.json", {"paragraphs": [{"id": str(n), "text": "Marek."} for n in range(1, 7)]
                              + [{"id": "7", "text": "Nobody."}]})
        self.write("n.csv", "written;spoken;stress\nMarek;Marék;2/2\nTamira;Tamíra;2/3\n;;\n")
        options = ("--names", "n.csv", "--audio", "a")
        with WHISPER:
            self.check(self.names, "s.json", *options, "--save", "p.csv", code=1,
                       says=["5.wav  not found", "6.wav  not found", "Marek, stress on syllable 2 of 2, 6 times", "0 stand out"])
            self.check(self.names, "s.json", *options, "--save", "p.csv", code=1, says="exists already")
        with NO_WHISPER:
            self.check(self.names, "s.json", *options, code=1, says="Install faster-whisper")
        self.check(self.names, *options, code=2, says="either the reading script or --places")
        # a name whose syllables run into each other
        self.sound("a/8.wav", flat)
        self.write("p2.csv", "name;file;start_s;end_s;retake\nMarek;8.wav;0.2;0.5;\n")
        self.check(self.names, "--places", "p2.csv", *options, code=1, says="can't be told apart")
        self.write("p3.csv", "name;file;start_s;end_s;retake\n" + "".join(
            f"Marek;1.wav;0.2;0.57;{x}\n" for x in ("", "", "", "")) + "Marek;8.wav;0.2;0.5;\n")
        self.check(self.names, "--places", "p3.csv", *options, code=mock.ANY, says="5 times")

    def name_files(self):
        """Marek, rightly stressed in three pitches, and once with the weight on the first syllable"""
        voice = test_scripts.Names()
        voice.np = np
        for file, *syllables in (("old/1", (0.1, -2, 140), (0.18, -1, 142)), ("old/2", (0.1, -2, 140), (0.19, -1, 145)),
                                 ("old/3", (0.1, -2, 140), (0.2, -1, 148)), ("new/good", (0.1, -2, 140), (0.19, -1, 143)),
                                 ("new/wrong", (0.16, 0, 160), (0.05, -13, 140))):
            self.sound(file + ".wav", voice.word(*syllables), rate=22050)
        self.sound("new/flat.wav", np.concatenate([gap(0.3), tone(0.37, 140.0, 0.1), gap(0.3)]))
        self.write("n.csv", "written;spoken;stress\nMarek;Marék;2/2\n")
        self.write("old.csv", "name;file;start_s;end_s\n" + "".join(f"Marek;{n}.wav;0.25;0.6\n" for n in (1, 2, 3)))
        self.write("new.csv", "name;file;start_s;end_s\nMarek;good.wav;0.25;0.6\nMarek;wrong.wav;0.25;0.6\n")

    def test_names_against_the_yardstick(self):
        self.name_files()
        accept = ("--audio", "old", "--yardstick", "y", "--words", "yes", "--level", "confirmed")
        new = ("--places", "new.csv", "--names", "n.csv", "--audio", "new", "--yardstick", "y")
        self.write("one.csv", "name;file;start_s;end_s\nMarek;1.wav;0.25;0.6\nMarek;2.wav;;\n")
        self.check(self.keep, "one.csv", *accept, says=["2.wav  no time given", "1 kept, 1 in y"])
        self.check(self.names, *new, code=1, says=["fewer than 3 usable", "compared with itself"])
        self.check(self.keep, "old.csv", *accept, "--first", says=["1.wav at 0.25 s  is kept already", "2 kept, 3 in y"])
        rows = pathlib.Path("y/yardstick.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual([r.split(";")[1] for r in rows[1:]], ["marek-01.wav", "marek-02.wav", "marek-03.wav"])
        self.assertIn(";0.25;0.60;confirmed;yes;2.wav at 0.25 s", rows[2])
        text = self.check(self.names, *new, "--listen", "l.wav", code=1, says=["1 stand out, 0 only by ear", "l.wav: 1 places", "Play the marked places"])
        self.assertNotIn("never judged the best example", text)
        self.assertEqual([x.split()[0] for x in text.splitlines() if "CHECK" in x], ["wrong.wav"])
        self.assertNotIn("marek-0", text)
        self.assertGreater(os.path.getsize("l.wav"), 2 * RATE)
        self.check(self.names, *new, "--listen", "l.wav", code=1, says="exists already")

    def test_yardstick_that_cannot_judge(self):
        self.name_files()
        self.write("y/yardstick.csv", "name;file;start_s;end_s\n" + "Marek;wrong.wav;0.25;0.6\n" * 3 + "Marek;flat.wav;0.3;0.67\n")
        for n in ("wrong", "flat"):
            shutil.copy(f"new/{n}.wav", f"y/{n}.wav")
        new = ("--names", "n.csv", "--audio", "new", "--yardstick", "y")
        self.check(self.names, "--places", "new.csv", *new, code=1, says=["usually too short", "0 stand out, 2 only by ear"])
        # a name that has no yardstick yet, in recordings with different sample rates
        self.write("n.csv", "written;spoken;stress\nTamas;Tamás;2/2\n")
        self.sound("new/low.wav", tone(1, 140.0, 0.1, rate=16000), rate=16000)
        self.names.listening_file("l.wav", [("Tamas", "good.wav", 0.3, 0.67, False), ("Tamas", "low.wav", 0.3, 0.6, False)], "new", [], "y")
        self.assertGreater(os.path.getsize("l.wav"), 2 * RATE)

    def test_yardstick_stays_small_and_whole(self):
        self.name_files()
        self.write("many.csv", "name;file;start_s;end_s\n" + "".join(f"Marek;1.wav;{0.2 + n / 100};0.6\n" for n in range(13)))
        accept = ("--audio", "old", "--yardstick", "y", "--words", "yes", "--level", "accepted")
        self.check(self.keep, "many.csv", *accept, says=["left out, 12 are enough", "12 kept, 12 in y"])
        # what the user judged by itself takes the place of the last one that is only accepted
        sure = (*accept[:-1], "confirmed")
        self.check(self.keep, "old.csv", *sure, says=["1.wav at 0.25 s  is confirmed now", "2 kept, 12 in y"])
        self.assertFalse(os.path.exists("y/marek-12.wav"))
        self.check(self.keep, "many.csv", *sure, says=["at 0.20 s  is confirmed now", "left out"])
        os.remove("y/yardstick.csv")
        self.check(self.keep, "many.csv", *accept, code=1, says="but not in its list")

    def test_the_user_has_the_last_word(self):
        self.name_files()
        options = ("--audio", "old", "--yardstick", "y", "--words", "yes", "--level")
        new = ("--places", "new.csv", "--names", "n.csv", "--audio", "new", "--yardstick", "y")
        self.check(self.keep, "old.csv", *options, "accepted", "--first", code=2, says="judged the name itself")
        self.check(self.keep, "old.csv", *options, "accepted", says="3 kept")
        self.check(self.names, *new, code=1, says=["1 stand out", "never judged the best example"])
        # the marked place was right after all
        self.write("right.csv", "name;file;start_s;end_s\nMarek;wrong.wav;0.25;0.6\n")
        self.check(self.keep, "right.csv", "--audio", "new", *options[2:], "confirmed", "--first", says="1 kept, 4 in y")
        self.check(self.names, *new, says="0 stand out")
        # and now the best example turns out to be wrong
        self.check(self.keep, "--wrong", "Marek", "--yardstick", "y", says=["wrong.wav at 0.25 s  taken out", "0 left"])
        self.assertEqual(os.listdir("y"), ["yardstick.csv"])
        self.check(self.keep, "--wrong", "Marek", "--yardstick", "y", code=1, says="not in this yardstick")
        self.check(self.keep, "--yardstick", "y", code=2, says="or --wrong")

    def test_correction_book(self):
        say = ("--wrong", "a-LO", "--right", "AL-o-e", "--why", "three syllables", "--words", "2027-01-01: that is wrong")
        add = lambda kind, written, *more, **how: self.check(self.corrections, "add", "--kind", kind, "--written", written, *say, *more, **how)
        self.sound("ok.wav", tone(3))
        add("word", "aloe", "--take", "no.wav", code=1, says="does not exist")
        add("word", "aloe", "--take", "ok.wav", "--start", 2, "--end", 1, code=1, says="--start and --end")
        add("word", "aloe", "--take", "ok.wav", "--start", 0.5, "--end", 2, "--fix", "an accent", says="C1 added")
        add("stress", "shared *one* coat", says="C2 added")
        add("rule", "the narrator", says="C3 added")
        self.write("s.json", {"language": "en", "paragraphs": [
            {"id": "1", "text": "Aloe here, aloe there, and the aloes. The narrator.", "reading": {"watch": ["C1: AL-o-e"]}},
            {"id": "2", "text": "They shared one coat. Nobody shared one coats.", "reading": {"unsure": ["*Nobody* shared"]}},
            {"id": "3", "text": "Aloe."}, {"id": "4", "text": "He had no aloetic one."}]})
        text = self.check(self.corrections, "find", "s.json", code=1, says=[
            "1  C1  aloes: AL-o-e\n", "2  C2  shared one coat: AL-o-e  NOT IN watch", "What helped: an accent",
            "C3  rule  the narrator", "5 places for 3 corrections, 1 not noted"])
        self.assertNotIn("aloetic", text)
        self.write("a/1.wav", b"")
        self.sound("a/1.wav", tone(9))
        self.write("a/1.wav.heard", [["Aloe", 0.5, 1], ["here,", 1, 2], ["aloe", 5, 6], ["there", 6, 7]])
        self.sound("a/2.wav", tone(9, rate=22050), rate=22050)
        self.write("a/2.wav.heard", [[w, n, n + 1] for n, w in enumerate("They shared one coat. Nobody shared one coats.".split())])
        options = ("listen", "s.json", "--audio", "a", "--out", "l.wav")
        with WHISPER:
            self.check(self.corrections, *options, code=1, says=[
                "0:00  1 at 0.5 s  C1: AL-o-e  (accepted: 0:03)", "1 at 5.0 s", "1  not found in the recording",
                "2 at 1.0 s  C2", "2 at 4.0 s  unsure: *Nobody* shared", "3  file missing", "2 places missing"])
            self.assertGreater(os.path.getsize("l.wav"), 20 * RATE)
            self.check(self.corrections, *options, code=1, says="exists already")
            self.write("none.json", {"paragraphs": [{"id": "1", "text": "Nothing."}]})
            self.check(self.corrections, "listen", "none.json", "--audio", "a", "--out", "n.wav", says="0 places missing")
            self.assertFalse(os.path.exists("n.wav"))
        with NO_WHISPER:
            self.check(self.corrections, *options, code=1, says="Install faster-whisper")
        self.write("other.csv", "a;b\n")
        self.check(self.corrections, "find", "s.json", "--book", "other.csv", code=1, says="not a correction book")
        self.check(self.corrections, "find", "none.json", "--book", "new.csv", says="0 places for 0 corrections")

    def test_syllables_without_voice(self):
        level, voice = np.zeros(20), np.zeros(20)
        self.assertIsNone(self.names.dips(level, voice > 0, 2))
        self.assertEqual(self.names.syllables(level, voice, [0, 10, 20]), [])
        voice[:10] = 150
        self.assertEqual(self.names.syllables(level, voice, [0, 10, 20]), [])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg missing")
class Package(Folder):
    make = load("audiobook-mix-and-package", "make_m4b")
    master = load("audiobook-mix-and-package", "check_master")

    def setUp(self):
        super().setUp()
        self.sound("m.wav", tone(4, level=0.15))
        self.write("c.csv", "start_s;title\n0,5;One = 1\n2;Two\n")

    def test_audiobook(self):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", "c.jpg"], check=True)
        options = ("m.wav", "--chapters", "c.csv", "--title", "The Well")
        self.check(self.make, *options, "--author", "A", "--narrator", "N", "--cover", "c.jpg", "--out", "a.m4b",
                   says=["first chapter moved", "2 chapters"])
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_chapters", "-of", "json", "a.m4b"],
                                         capture_output=True, check=True).stdout)
        self.assertEqual([c["tags"]["title"] for c in info["chapters"]], ["One = 1", "Two"])
        self.assertEqual((info["format"]["tags"]["artist"], info["format"]["tags"]["composer"]), ("A", "N"))
        self.check(self.make, *options, "--out", "a.m4b", code=1, says="exists already")
        self.check(self.make, *options, "--out", "m.wav", "--overwrite", code=2, says="different file")
        self.check(self.make, *options, "--out", "b.m4b", "--bitrate", "-y", code=2)
        self.check(self.make, *options, "--out", "b.m4b", "--bitrate", "much", code=2, says="192k")
        self.write("c.csv", "start_s;title\n0;One\n")
        self.check(self.make, *options, "--out", "b.m4b", says="1 chapters")
        self.check(self.master, "b.m4b", "--target", -18, "--tolerance", 30, says="1 chapters")

    def test_wrong_chapters(self):
        for rows, says in (("", "is empty"), ("3;a\n1;b\n", "must rise"), ("9;a\n", "must rise")):
            self.write("c.csv", "start_s;title\n" + rows)
            self.check(self.make, "m.wav", "--chapters", "c.csv", "--title", "T", "--out", "a.m4b", code=1, says=says)

    def test_result_is_checked(self):
        real = self.make.probe
        with mock.patch.object(self.make, "probe", lambda *a: {**real(*a), "chapters": []}):
            self.check(self.make, "m.wav", "--chapters", "c.csv", "--title", "T", "--out", "a.m4b", code=1, says="Check failed")

    def test_files_with_problems(self):
        subprocess.run(["ffmpeg", "-v", "error", "-i", "m.wav", "-c:a", "aac", "-f", "mp4", "plain.m4b"], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", "p.png"], check=True)
        self.check(self.master, "plain.m4b", "p.png", "--tolerance", 30, code=1, says=["no chapters", "no audio in this file"])
        with self.assertRaises(ValueError):
            self.master.parse("Summary: nothing")
        with mock.patch.object(self.master, "probe", lambda path: {}):
            self.write("bad.mp3", "no sound")
            self.check(self.master, "bad.mp3", code=1, says="cannot be read to the end")


if __name__ == "__main__":
    unittest.main()
