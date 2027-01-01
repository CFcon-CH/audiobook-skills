import json
import os
import pathlib

from test_command_lines import Folder
from test_scripts import load


class Production(Folder):
    tool = load("audiobook-production-manager", "production")

    def setUp(self):
        super().setUp()
        self.texts = {"1": "He came.", "2": "He left."}
        self.script()
        self.write("j.json", [{"job": n, "text": "x", "credits": 4, "take": ""} for n in (1, 2)])
        self.write("log.txt", "")

    def script(self):
        self.write("s.json", {"title": "The Well", "paragraphs": [{"id": i, "text": t} for i, t in self.texts.items()]})

    def do(self, *args, code=0, says=()):
        return self.check(self.tool, *args, code=code, says=says)

    def take(self, part, name, *more, **expected):
        self.write(name, f"sound of {name}")
        return self.do("take", part, name, *more, **expected)

    def next(self, says):
        self.do("status", says=f"- **a:** {says}")

    def start(self):
        self.do("chapter", "a", "s.json")
        self.do("order", "a", "j.json", "--limit", 10, "--words", "yes")

    def paragraphs(self):
        self.start()
        for n in (1, 2):
            self.take(f"a/job-{n}", f"j{n}.wav", "--cost", 4)
            self.take(f"a/{n}", f"{n}.wav")

    def finish(self):
        self.paragraphs()
        self.do("approve", "a/all", "--words", "good")
        for stage in self.tool.STAGES:
            self.take(f"a/{stage}", f"{stage}.wav")
            self.do("approve", f"a/{stage}", "--words", "good")

    def test_a_chapter_from_the_first_step_to_the_last(self):
        self.do("chapter", "a", "s.json")
        self.next("2 paragraphs have no valid recording (1, 2): build the jobs")
        self.do("order", "a", "j.json", "--limit", 10, "--words", "yes")
        self.next("record job-1, job-2")
        self.take("a/job-1", "j1.wav", "--cost", 4)
        self.take("a/job-2", "j2.wav", "--cost", 4)
        self.next("2 paragraphs have no valid recording (1, 2): cut and join")
        self.take("a/1", "1.wav")
        self.take("a/2", "2.wav")
        self.next("get a verdict on job-1, job-2, 1, 2")
        self.do("approve", "a/all", "--words", "both are fine")
        self.assertEqual([j["take"] for j in json.loads(pathlib.Path("j.json").read_text())], ["j1.wav", "j2.wav"])
        for stage in self.tool.STAGES:
            self.next(f"make the {stage}")
            self.take(f"a/{stage}", f"{stage}.wav")
            self.next(f"get a verdict on {stage}")
            self.do("approve", f"a/{stage}", "--words", "good")
        self.next("nothing, this chapter is finished")
        self.do("check", says="0 problems")
        self.do("status", says=["| 2 of 2 | 2 of 2 | done | done | done | done | 8 / 10 |", "both are fine"])

    def test_a_replaced_sentence_makes_everything_after_it_outdated(self):
        self.finish()
        self.take("a/2", "2b.wav")
        self.do("approve", "a/2", "--words", "better")
        self.do("status", says=["| outdated | outdated | outdated | outdated |", "make the voice again"])
        self.take("a/voice", "voice2.wav")
        self.assertNotIn("- mix: ", self.do("status"))
        self.do("status", says="| to judge | outdated | outdated | outdated |")
        # the user wants the old sentence after all
        self.do("reject", "a/2", "--words", "no, the old one")
        self.do("status", says="| done | done | done | done |")

    def test_changed_text_is_open_again(self):
        self.finish()
        self.texts["2"] = "He left at once."
        self.script()
        self.next("1 paragraphs have no valid recording (2)")
        self.do("check", code=1, says="a/2: the text changed after the approval")
        self.do("approve", "a/2", "--words", "ok", code=1, says="from an older text")
        self.texts["2"] = "He  left."
        self.script()
        self.next("nothing")

    def test_a_take_is_never_lost(self):
        self.paragraphs()
        self.take("a/1", "1b.wav")
        self.do("take", "a/1", "1b.wav", code=1, says="already")
        self.write("1.wav", "something else")
        self.do("take", "a/1", "1.wav", code=1, says="was take 1 of a/1 and now holds something else")
        self.do("approve", "a/1", 1, "--words", "ok", code=1, says="is gone or was changed")
        self.do("check", code=1, says="a/1, take 1: 1.wav is gone or was changed\n")
        self.do("approve", "a/1", "--words", "ok")
        os.remove("1b.wav")
        self.do("check", code=1, says="and it was approved")
        self.do("take", "a/1", "nothing.wav", code=1, says="does not exist")

    def test_money(self):
        self.do("chapter", "a", "s.json")
        self.do("order", "a", "j.json", "--limit", 7, "--words", "yes", code=1, says="cost 8, the limit is 7")
        self.do("order", "a", "j.json", "--limit", 8, code=2)
        self.do("order", "a", "j.json", "--limit", 8, "--words", "yes")
        self.do("order", "a", "j.json", "--limit", 8, "--words", "yes", code=1, says="Already ordered: job-1, job-2")
        self.assertNotIn("WARNING", self.take("a/job-1", "j1.wav", "--cost", 5))
        self.take("a/job-2", "j2.wav", "--cost", 5, says="WARNING: a has cost 10, approved were 8")

    def test_a_rejected_job_is_recorded_again(self):
        self.paragraphs()
        self.do("approve", "a/job-1", "--words", "ok")
        self.do("reject", "a/job-1", "--words", "no", "--meaning", "only the first sentence")
        self.assertEqual(json.loads(pathlib.Path("j.json").read_text())[0]["take"], "")
        self.next("record job-1")

    def test_a_changed_job_file_is_noticed(self):
        self.start()
        for content in ([{"job": 1, "text": "y"}], "broken"):
            self.write("j.json", content)
            self.do("check", code=1, says="j.json is gone or was changed after the order")

    def test_notes_and_decisions(self):
        self.start()
        self.do("note", "a/1", "tinny")
        self.do("note", "*", "which cover?", "--waits")
        self.do("note", "b", "x", code=1, says="No chapter b. Known are: a")
        self.do("close", 1, "recorded again")
        self.do("close", 1, "twice", code=1, says="no open point 1")
        self.do("note", "a", "third")
        self.do("decide", "No music", "--words", "leave it out")
        text = self.do("status", says=["2. *: which cover? (waits for the user)", "3. a: third", 'No music ("leave it out")'])
        self.assertNotIn("tinny", text)

    def test_handover_file(self):
        self.start()
        for _ in range(2):
            self.do("status", "--out", "H.md")
        self.assertTrue(pathlib.Path("H.md").read_text(encoding="utf-8").startswith("# Production handover"))
        self.do("status", "--out", "s.json", code=1, says="holds something else")

    def test_a_crash_costs_one_line_only(self):
        self.start()
        with open("production.jsonl", "a", encoding="utf-8") as f:
            f.write('{"do": "note", "numb')
        self.do("check", code=1, says="line 3 of the logbook can't be read")
        self.do("note", "a", "after the crash")
        self.do("status", says=["1. a: after the crash", "line 3 of the logbook"])

    def test_mistakes(self):
        self.do("status", code=1, says="Begin with the command chapter")
        self.do("chapter", "a/b", "s.json", code=1, says="may hold letters")
        self.write("bad.json", {"paragraphs": [{"id": "mix", "text": "x"}]})
        self.do("chapter", "a", "bad.json", code=1, says="mean something else here: mix")
        self.start()
        self.do("chapter", "a", "s.json", code=1, says="already")
        self.do("take", "a/9", "s.json", code=1, says="has no part '9'")
        self.do("approve", "a/1", "--words", "ok", code=1, says="has 0 takes")
        self.do("approve", "a/all", "--words", "ok", code=1, says="There is none")
        os.remove("s.json")
        self.do("status", code=1, says="script of a can't be read")


class Long(Folder):
    def test_long_lists_are_shortened(self):
        tool = load("audiobook-production-manager", "production")
        self.write("s.json", {"paragraphs": [{"id": n, "text": "x"} for n in range(20)]})
        self.check(tool, "chapter", "a", "s.json")
        self.check(tool, "status", says="and 8 more")
