from unittest import mock

import numpy as np

from test_command_lines import Folder, gap, tone
from test_scripts import load


class Continuity(Folder):
    tool = load("audiobook-continuity-check", "check_continuity")

    def volume(self, n, text="Ina met Marek.", names="Ina;Éna;1/2\nMarek;Marék;2/2\n", characters=None, **config):
        self.write(f"{n}/s.json", {"characters": characters or {}, "paragraphs": [{"id": "1", "text": text}]})
        self.write(f"{n}/n.csv", "written;spoken;stress\n" + names)
        self.write(f"{n}/v.json", {"voice_id": "v", "narration": "calm", **config})
        return {"name": f"V{n}", "script": f"{n}/s.json", "names": [f"{n}/n.csv"], "config": f"{n}/v.json"}

    def compare(self, *volumes, code=0, says=(), options=("--no-sound",), **more):
        self.write("series.json", {"volumes": volumes, **more})
        return self.check(self.tool, "series.json", *options, code=code, says=says)

    def test_same_volumes(self):
        self.compare(self.volume(1), self.volume(2), says="2 volumes compared, 0 differences")

    def test_names(self):
        second = self.volume(2, names="Ina;Ina;2/2\n")
        self.compare(self.volume(1), second, code=1, says=[
            "V2: Ina is written 'Ina' for the voice, in V1 'Éna'", "V2: Ina has the stress 2/2, in V1 1/2",
            "V2: Marek occurs in the text but not in the names list, V1 has it", "Names: 3 differences"])
        # another narrator may need another spelling, but not another stress
        text = self.compare(self.volume(1), {**second, "narrator": "B"}, code=1, says="has the stress 2/2")
        self.assertNotIn("is written", text)

    def test_voice_and_characters(self):
        first = self.volume(1, characters={"Ina": "dry"}, speakers={"Ina": "firm"}, settings={"a": 1})
        second = self.volume(2, characters={"Ina": "warm"}, speakers={"Ina": "soft"}, settings={"a": 2})
        line = "V2: the direction of Ina is 'soft', in V1 'firm'"
        self.compare(first, second, code=1, says=['V2: settings is {"a": 2}, in V1 {"a": 1}', line, "description of Ina", "3 differences"])
        self.compare(first, second, code=1, accepted=[line], says=["2 differences, 1 accepted"])

    def test_motifs(self):
        self.write("m.csv", "motif;start_s;key;bpm\nWell;3;D;80\nWell;5;D;72\nDoor;9;;\n")
        known = {"Well": {"key": "D", "bpm": 72}, "Gate": {}}
        self.compare({**self.volume(1), "music": "m.csv"}, motifs=known, code=1, says=[
            "Well at 3 s has bpm 80, the series 72", "'Door' at 9 s is not in the list", "'Gate' is never used", "3 differences"])

    def sounding(self, n, pitch, count=12, level=0.2):
        story = [{"id": str(i), "text": "He came home late. " * 5} for i in range(count)]
        story.append({"id": "x", "text": "No.", "parts": [{"type": "speech", "text": "No."}]})
        self.write(f"{n}/s.json", {"paragraphs": [*story, {"id": "gone", "text": "x"}]})
        for i in range(count):
            at = pitch + i % 4
            self.sound(f"{n}/a/{i}.wav", tone(2, (at, at * 1.2), level), rate=44100)
        return {"name": f"V{n}", "script": f"{n}/s.json", "audio": f"{n}/a"}

    def test_sound(self):
        volumes = [self.sounding(1, 170.0), self.sounding(2, 171.0), self.sounding(3, 240.0), self.sounding(4, 170.0, 3),
                   self.volume(5)]
        for v in volumes:
            v["narrator"] = "A"
        text = self.compare(*volumes, options=(), code=1, says=[
            "V1, A, 12 paragraphs", "V3: pitch in semitones above 100 Hz is", "fewer than 10 can be measured"])
        self.assertNotIn("V2: pitch", text)

    def test_what_cannot_be_measured(self):
        self.sound("short.wav", tone(1))
        self.sound("noise.wav", np.random.default_rng(1).normal(0, 0.1, 2 * 44100))
        self.sound("silent.wav", gap(1))
        for name in ("short.wav", "noise.wav", "silent.wav"):
            self.assertIsNone(self.tool.measure(name, 100), name)
        with mock.patch.object(self.tool.os.path, "isdir", lambda path: False), self.assertRaises(SystemExit):
            self.tool.sibling("sound")
        with mock.patch.object(self.tool.sys, "path", []):
            self.tool.sibling("sound")
