import copy
import shutil
import subprocess
import unittest

from test_command_lines import Folder, gap, tone
from test_scripts import load


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg missing")
class Release(Folder):
    tool = load("audiobook-release-check", "check_release")
    make = load("audiobook-mix-and-package", "make_m4b")

    def setUp(self):
        super().setUp()
        import numpy as np
        self.picture("cover.jpg", 3000, 3000)
        self.sound("m.wav", np.concatenate([gap(1), tone(7, level=0.3)]))
        for n in (1, 2):
            self.write(f"{n}.json", {"paragraphs": [{"id": "1", "text": "a"}, {"id": "2", "text": "b"}]})
            self.write(f"{n}.csv", "id;start_s;length_s\n1;0;3\n2;4;3.5\n")
            self.mp3(f"{n}.mp3")
        self.write("c.csv", "start_s;title\n0;One\n4;Two\n")
        self.check(self.make, "m.wav", "--chapters", "c.csv", "--title", "The Well", "--author", "Ann", "--cover", "cover.jpg",
                   "--out", "b.m4b")
        self.write("proof.txt", "x")
        entry = {"owner": "Ann", "licence": "own work", "proof": "proof.txt", "publishing": True}
        self.book = {
            "title": "The Well", "author": "Ann", "narrator": "N", "language": "en", "ai_voice": False, "book": "b.m4b",
            "cover": "cover.jpg", "platforms": ["acx", "google", "spotify", "kobo", "voices"],
            "chapters": [{"title": t, "file": f"{n}.mp3", "script": f"{n}.json", "timeline": f"{n}.csv"}
                         for n, t in ((1, "One"), (2, "Two"))],
            "rights": [{"for": "music", "licence": "none used"}]
                      + [{"for": x, "what": x, **entry} for x in ("text", "voice", "cover")]}

    def picture(self, name, w, h):
        ffmpeg("-f", "lavfi", "-i", f"color=red:s={w}x{h}", "-frames:v", 1, name)

    def mp3(self, name, *options, title="The Well", source="m.wav", rate="256k"):
        ffmpeg("-i", source, "-i", "cover.jpg", "-map", "0:a", "-map", "1:v", "-c:v", "copy", "-b:a", rate, "-metadata",
               f"album={title}", "-metadata", "artist=Ann", *(options or ("-ac", 2)), name)

    def release(self, code=0, says=(), **changes):
        self.write("r.json", {**self.book, **changes})
        return self.check(self.tool, "r.json", code=code, says=says)

    def test_everything_is_right(self):
        text = self.release(says=["Text complete: ok", "Rights: ok", "To do by hand", "0 problems", "looked up on"])
        self.assertNotIn("Synthesized voice", text)

    def test_ai_voice(self):
        self.release(code=1, ai_voice=True, says=[
            "ai_notice is missing", "AI voice: Narration must be by a human", "unchanged package", 'Choose "Synthesized voice"'])

    def test_missing_text(self):
        self.write("1.csv", "id;start_s;length_s\n1;0;3\n9;4;30\n")
        self.write("2.csv", "id;start_s;length_s\n2;0;3\n1;4;3\n")
        chapters = [*self.book["chapters"], {"title": "Three"}]
        self.release(code=1, chapters=chapters, says=[
            "paragraphs missing: 2. Not in the script: 9", "The end is missing", "Two: The order differs", "Three: no script"])
        self.write("2.csv", "id;start_s;length_s\n")
        self.release(code=1, says="paragraphs missing: 1, 2")

    def test_chapter_marks(self):
        self.write("c.csv", "start_s;title\n0;One\n7;Three\n")
        self.check(self.make, "m.wav", "--chapters", "c.csv", "--title", "Well", "--out", "wrong.m4b")
        self.release(code=1, book="wrong.m4b", says=[
            "has the chapters ['One', 'Three']", "'Three' lasts only 1.0 s", "the tag title is 'Well'", "the tag artist is ''",
            "wrong.m4b: no cover inside"])
        self.write("late.txt", ";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=3000\nEND=8000\ntitle=One\n")
        ffmpeg("-i", "m.wav", "-i", "late.txt", "-map_metadata", 1, "-c:a", "flac", "late.mka")
        self.release(code=1, book="late.mka", says="begins at 3.0 s")
        self.write("broken.m4b", "no sound")
        self.release(code=1, book="broken.m4b", says=["broken.m4b can't be read\n", "broken.m4b can't be read, or holds no sound"])
        del self.book["book"]
        self.release(says="0 problems")

    def test_facts_and_rights(self):
        rights = [{"for": "text", "what": "W", "owner": "A", "licence": "L", "proof": "gone.txt", "until": "2020-01-01"},
                  {"for": "voice", "what": "V", "proof": "https://x", "publishing": True, "credit": "By V"}]
        book = {k: v for k, v in self.book.items() if k not in ("language", "ai_voice")}
        self.book = book
        self.release(code=1, rights=rights, credits="by nobody", says=[
            "language is not given", "ai_voice is not given", "no entry for the music. If there is none", "no entry for the cover\n",
            "text, W: the proof gone.txt does not exist", "text, W: nobody has confirmed", "text, W: the licence ended on 2020-01-01",
            "voice, V: owner is missing", 'asks for the credit "By V"'])

    def test_private_copy(self):
        for r in self.book["rights"]:
            r.pop("publishing", None)
        text = self.release(platforms=[], says="0 problems")
        self.assertNotIn("by hand", text)

    def test_cover(self):
        rule = {"formats": ["jpg"], "min": 100, "max": 300, "recommended": 200, "square": True, "max_mb": 0.0001}
        self.picture("small.png", 400, 50)
        found = " ".join(self.tool.check_cover("small.png", rule))
        for part in ("allowed are jpg", "at least 100 and at most 300", "recommended are 200", "not square", "MB"):
            self.assertIn(part, found)
        self.assertEqual(self.tool.check_cover(None, rule), ["no cover given"])
        self.assertIn("can't be read", self.tool.check_cover("m.wav", rule)[0])

    def test_sound_rules(self):
        self.sound("loud.wav", tone(8, level=0.9))
        self.mp3("1.mp3", "-ar", 48000, "-ac", 1, source="loud.wav", rate="64k")
        self.release(code=1, says=[
            "1.mp3: 64 kbit/s, at least 192", "1.mp3: 64 kbit/s, at least 128", "48000 Hz, expected are 44100", "RMS -", "peak -",
            "the quietest half second", "mono and stereo files are mixed"])
        rules = self.tool.read_json(self.tool.RULES)
        strict = copy.deepcopy(rules["platforms"]["kobo"])
        strict.update(max_mb=0.01, max_mb_total=0.02, max_minutes=0.1)
        found = " ".join(self.tool.check_platform(self.book, strict))
        for part in ("MB, at most 0.01", "minutes, at most 0.1", "all files together"):
            self.assertIn(part, found)
        wav = {"chapters": [{"title": "One", "file": "m.wav"}], "cover": "cover.jpg"}
        self.assertIn("m.wav: allowed are mp3", self.tool.check_platform(wav, rules["platforms"]["kobo"]))
        self.assertEqual(self.tool.check_platform(wav, rules["platforms"]["google"]), [])
        self.assertIn("one file per chapter is needed", self.tool.check_platform({**wav, "chapters": []}, strict)[-1])

    def test_levels(self):
        import numpy as np
        loud = np.full(44100 * 3, 0.5)
        self.sound("steps.wav", np.concatenate([loud, loud[:22050] * 0.001, loud[:11025] * 0]), rate=44100)
        rms, peak, quiet = self.tool.levels("steps.wav", 44100)
        self.assertAlmostEqual(rms, 20 * np.log10(0.5) + 10 * np.log10(3 / 3.75), places=1)
        self.assertAlmostEqual(peak, -6.02, places=1)
        self.assertAlmostEqual(quiet, -66, delta=0.5)

    def test_rules(self):
        self.release(code=2, platforms=["nowhere"], says="no rules for nowhere. Known are: acx")
        rules = self.tool.read_json(self.tool.RULES)
        for rule in rules["platforms"].values():
            self.assertTrue(rule["sources"] and rule["ai_note"])
            self.assertTrue(all(x.startswith("https://") for x in rule["sources"]))
        self.write("old.json", {**rules, "checked": "2020-01-01"})
        self.write("r.json", self.book)
        self.check(self.tool, "r.json", "--rules", "old.json", says="That is too long")
