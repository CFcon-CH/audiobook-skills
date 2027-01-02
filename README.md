# Audiobook skills

[![Quality gate status](https://sonarcloud.io/api/project_badges/measure?project=CFcon-CH_audiobook-skills&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=CFcon-CH_audiobook-skills)

**Audiobooks that sound read, not generated.**

<p align="center"><img src="docs/assets/water-carrier-cover.jpg" width="520" alt="A water carrier with a red jug stands at a sealed well in the moonlight, an old woman sits beside it"></p>

<p align="center"><b><a href="https://cfcon-ch.github.io/audiobook-skills/">🌐 Website & sample</a></b></p>

🎧 **Listen**, made the way these skills describe it:
[German · *Der Wasserträger und der versiegelte Brunnen*](https://cfcon-ch.github.io/audiobook-skills/#listen), 1:14 from an original story. The narrator stays calm. From 1:00 the voice in the jug speaks, *heartrending*.
One AI voice reads everything, the narrator and the characters. The music was composed for the story and played with sampled instruments. The picture is AI-generated.

A voice model can pronounce every word and still miss the story. It stresses the wrong word, lifts its voice where a sentence should come to rest, and reads an answer as if it had never heard the question. Five skills teach an AI agent to do what a good narrator does before opening their mouth: read to the last page, understand, and only then speak. Three more keep a long production together, from the first approved price to the last check before release. A ninth knows how oriental music is built, for stories that need it and for music of its own.

They grew out of several hours of German audiobook and one very attentive listener. They work with [Claude Code](https://code.claude.com) and other agents that read `SKILL.md` files.

## What you need to bring

The skills are instructions and scripts. They bring no voice, no music and no credits.

| | What you need | Good to know |
| --- | --- | --- |
| **An agent** | [Claude Code](https://code.claude.com), or another agent that reads `SKILL.md` files and can run Python | See [Install](#install) |
| **A text** | Your own story, or a book that you may use | |
| **A voice** | One of the two ways below | Not needed to prepare a text or to plan music |
| **Tools** | Python 3.9 or newer and `ffmpeg`, for some checks a few packages | See [Requirements](#requirements) |
| **Music, if you want any** | Your own recordings, or instruments and a music program | The skills plan and check, they don't play |

**The voice, two ways:**

1. **An online service.** For example [ElevenLabs](https://elevenlabs.io/docs/overview/capabilities/text-to-speech/eleven-v4) itself, or a platform that offers its model Eleven v4, such as [Higgsfield](https://higgsfield.ai/text-to-speech). You need an account there, and usually credits.
2. **A model on your own computer.** For example [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS), which is open under Apache-2.0 and speaks ten languages, English and German among them. You install it yourself, a good graphics card helps, and no credits are needed.

**What is tested:** only Eleven v4, in German. Other models can use the same reading notes and jobs, but we haven't tested these skills with them. Expect to find your own spelling tricks, and try one page first. Directions in square brackets are made for Eleven v4. Qwen3-TTS takes them separately, and not in every variant, see [`audiobook-recording`](skills/audiobook-recording/SKILL.md).

**Who sends the text to the voice?** Not the scripts. They write a file with the finished jobs and the price, `jobs.json`. Once you have agreed to the price, your agent sends the jobs, if you gave it access to the service or the model. Otherwise you paste them in yourself and save the recordings.

**Before you publish,** read the terms of your voice. ElevenLabs, for example, allows [commercial use only for what was made on a paid plan](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform). Some models that you can download are for non-commercial use only. Looked up on 2 January 2027.

## The nine skills

| | Skill | Its part |
| --- | --- | --- |
| 1 | [`audiobook-text-preparation`](skills/audiobook-text-preparation/SKILL.md) | **Prepare.** Frees the book from page numbers, footnotes and broken lines, and settles how numbers and abbreviations are spoken. |
| 2 | [`audiobook-reading-direction`](skills/audiobook-reading-direction/SKILL.md) | **Understand.** Reads the whole story and writes a note for every paragraph: what it means, how it moves, where it breathes. |
| 3 | [`audiobook-recording`](skills/audiobook-recording/SKILL.md) | **Record.** Turns those notes into jobs for a voice model, with names, directions and a price you approve first. |
| 4 | [`audiobook-voice-check`](skills/audiobook-voice-check/SKILL.md) | **Listen.** Searches the recording for the faults that voice models really make. |
| 5 | [`audiobook-mix-and-package`](skills/audiobook-mix-and-package/SKILL.md) | **Finish.** Settles music beneath the voice and binds it all into an audiobook with chapters and cover. |
| 6 | [`audiobook-production-manager`](skills/audiobook-production-manager/SKILL.md) | **Keep track.** A logbook of takes, approvals, costs and open points, so that the next session or the next agent goes on exactly where the last one stopped. |
| 7 | [`audiobook-continuity-check`](skills/audiobook-continuity-check/SKILL.md) | **Stay the same.** Compares the volumes of a series: names, voices, characters, the sound of the narrator, musical motifs. |
| 8 | [`audiobook-release-check`](skills/audiobook-release-check/SKILL.md) | **Let go.** Proves that the book is complete, that rights and metadata are in order and that the files meet the rules of the platform. |
| 9 | [`oriental-music`](skills/oriental-music/SKILL.md) | **Compose.** Plans and checks oriental instrumental music: rhythms, maqam, tension and climax, the styles of different countries, and whole albums without a gap. |

Each works alone. The first delivers clean text. The next four pass one file along, the reading script. The production manager, the continuity check and the release check read the files of the others and add what one chapter alone can't show. The music skill stands on its own.

## What they set right

| What you hear | What the skills do about it | Who decides |
| --- | --- | --- |
| **The wrong word is stressed** | Ask of each sentence what the listener knows already and what is new, and mark at most one word that carries it. Doubtful places come as one short file to listen to. | The agent's reading, then your ear |
| **A loan word is mispronounced** | List every word that nobody has settled yet, look the difficult ones up in a dictionary before the recording, and note the source. | Script lists them, the agent looks them up, you decide where dictionaries differ |
| **You correct the same thing twice** | Keep a correction book for all stories: wrong, right, why, and the take you accepted. Every new text and every recording is held against it. | You correct once, script finds the places, your ear decides |
| **You can't tell who is speaking** | Read the punctuation. Quotation marks separate character and narrator, down to two words in the middle of a speech. | The agent's reading, script points out marks that don't pair up |
| **A name is stressed wrongly, just once** | Compare every occurrence of the name with all the others: length, level and pitch of the stressed syllable. A retake has to pass the same comparison. | Script points it out, your ear decides |
| **The same name sounds different in the next book** | Keep the recordings of each name that you accepted. Every new one is measured against them before you hear it, and doubtful places come as one short file to listen to. | You accept the yardstick, script points out places to hear, your ear decides |
| **Sentences end in the wrong place** | Say how each kind of sentence should close, and avoid the spellings that make a voice climb. A script points out endings that rise. | Script gives hints, your ear decides |
| **A lament leaves you cold** | Find the passages that should move the listener, suggest how strongly, and change the direction only for those words. | The skill suggests, you choose each strength |
| **Lines have lost their context** | Link every passage both ways: back to what it answers, and forward to what it prepares. | The agent's reading, then your ear |
| **A sentence suddenly sounds tinny** | Measure it. The frequencies above about 8 kHz are missing. Then search everything else for the same fault. | Script finds it |
| **"..., he cried" sounds glued on** | Keep speech and the words that follow it in one breath and one take. | Script builds the jobs |
| **Clicks, dropouts, words nobody wrote** | Scan the sound and compare the recording with the text. | Script lists them, your ear confirms |
| **It reads out page numbers and footnotes** | Clean the book first. Every removal is listed, and the letters are compared with the source. | Script cleans, you decide about start, end and notes |
| **"1832" or "Dr." is read wrongly** | List every number and abbreviation once and settle its spoken form. The book's text stays as it is. | Script lists them, you decide |
| **One paragraph is louder or faster** | Compare each paragraph with all the others, without the pauses. | Script points it out, your ear decides |
| **The finished file is louder than the master** | Measure loudness and true peak after encoding, in the file the listener gets. | Script measures |
| **A small text change costs everything again** | Compare with the jobs already recorded. Only new and changed pieces get a job and a price. | Script builds the jobs |
| **One bad sentence costs a whole chapter** | Look for a clean older take, otherwise record only that sentence. It goes into its old place, the length stays, and music and chapters don't move. | Script swaps it and proves the rest is untouched |

One example shows why measuring matters. The listener noticed a single tinny sentence. The search that followed found eight more, in recordings that had seemed finished. All nine were replaced, sentence by sentence.

And one shows why precision pays. In that production, 59 places across five finished pieces, about 226 minutes in all, were corrected for about 43 credits. That is an example, not a price list.

## They read the punctuation

Punctuation is the author's own reading direction. The skills turn every mark into something you can hear:

- **Quotation marks** show who speaks. In *“I will wait,” said the ferryman, “but only until dark.”* the middle belongs to the narrator, and the ferryman then finishes his own sentence.
- **A colon before a speech** announces it, so the voice may start afresh. **A comma after it** carries on, so "he said" follows without a break.
- **Commas and semicolons** are the joints of a long sentence. They show where to breathe and which part finally closes.
- **Speech inside speech, stories inside stories, verse** each get their own level, with a pause where the level changes.
- **Two speeches side by side, no name given:** the speaker is worked out from the content and made audible.
- **Missing marks,** common in digitised old books, are found and settled in the notes. Your text only changes if you agree.

The rules and examples are in [`punctuation.md`](skills/audiobook-reading-direction/references/punctuation.md).

## They hold a long production together

One chapter fits into one session. A book doesn't, and a series even less.

- **Nobody has to remember.** Every take, every approval in the user's own words and every price limit goes into a logbook that only grows. `status` names the next step, `check` finds files that were moved or changed.
- **A change reaches everything it touches.** Replace one sentence, and voice, mix, master and package of that chapter count as outdated until they are made again.
- **No old take by mistake.** A recording is used again only if text, voice, model, settings and direction are the same and the take was approved.
- **Nothing is overwritten by accident.** If a result exists already, the scripts stop.
- **Volume 4 against volume 1.** The narrator's own first volume is the yardstick, not a table of limits.
- **Rights before decibels.** The release check asks who owns the text, the voice, the music and the cover, and whether the platform accepts an AI voice at all. Its platform rules carry a date and a link to the official page.

## They know when calm is not enough

A good narrator stays calm for an hour and then, for one sentence, breaks your heart.

- **They look for it.** Before anything is recorded, the reading skill finds the laments, pleas, prayers and words of comfort by reading the story, not by searching for words.
- **You choose.** For each passage it suggests a strength and says why: *moving* or *heartrending*. You decide, and you can hear both first.
- **No recording without it.** As long as one passage is open, no job is built.
- **The character weeps, the narrator doesn't.** Only words that a character says or sings get the feeling. The narrator stays calm, even in "then she wept". The direction changes right before the words it is for, and the whole passage is spoken in one breath.

## They know how oriental music is built

A scale and a drum loop don't make oriental music. The music skill grew out of an album of ten pieces, and from what a listener heard in it:

- **Drums that carry.** Skeletons and filled variants of maqsum, baladi, saidi, malfuf, ayoub and more, and the measured accents of a Howara dabke.
- **Melodies that sit on the beat.** Short phrases, long notes on the strong strokes, and far less repetition.
- **Maqam instead of chords.** Real quarter tones, one shared melody that every player ornaments, and a resting note that moves.
- **Every maqam, with its notes.** All 43 names in the index of MaqamWorld, with their ajnas, the degree where they modulate, and the tuning in cents where a source gives it.
- **A climax that is earned.** A curve of tension before the first note, one highest point late in the piece, and breaks after which something new always happens.
- **Egypt isn't Turkey.** Rhythms, scales, instruments and forms for Egypt, the Levant, Iraq, the Gulf, Yemen, the Maghreb, Turkey and Iran, and a full plan for an Egyptian stage piece.
- **Transitions that don't stumble.** How to get from fast to slow without slowing down under running drums.
- **Honest marks.** The rules are marked: from a source, measured, from our own work, or not checked yet.

Under a narrator, the calm rules of the mixing skill come first. The patterns are in [`rhythms.md`](skills/oriental-music/references/rhythms.md), the scales in [`maqam.md`](skills/oriental-music/references/maqam.md), the countries in [`countries.md`](skills/oriental-music/references/countries.md).

## What they leave to you

- **The voice.** You bring your own, from an online service or a model on your computer, see [What you need to bring](#what-you-need-to-bring). The scripts send nothing there and spend no credits.
- **The sound of the music.** They plan and check music, but they bring no instruments or samples, and they don't control a DAW or mastering software. For the mix they give starting values for level and loudness.
- **The last word.** No script knows whether a reading is moving. Very short faults, under about half a second, and endings that merely stay level can also slip through.
- **The rights.** The release check asks for proof, but it can't judge it, and it is no legal advice. Make sure that you may use the text and the music, and say that the voice is AI-generated when you share the result.

The experience with voices comes from German recordings with ElevenLabs Eleven v4. The method should travel well. Spelling tricks and numbers may need a new ear in other languages and with other models.

## Install

In Claude Code:

```text
/plugin marketplace add CFcon-CH/audiobook-skills
/plugin install audiobook-skills@cfcon-audiobook
```

For any other agent, copy the folders you need from `skills/` into its skills folder.

Then ask, for example: *"Here is my story. Work out how it should be read and prepare the recording."* Or: *"Plan a dabke of five minutes, and start with eight bars of drums."* Or: *"I need four minutes of Egyptian music for a stage. Draw the curve of tension first."*

## Requirements

- Python 3.9 or newer. Seven of the scripts need nothing else.
- `check_audio.py` and `check_balance.py`: `pip install numpy scipy`
- `replace_passage.py`: `pip install numpy`
- `check_pitch.py`, `check_names.py` and `keep_names.py`: `pip install numpy praat-parselmouth`
- `corrections.py`: nothing to add and find, `pip install numpy praat-parselmouth faster-whisper` to cut out places with `listen`
- `check_words.py`: `pip install faster-whisper`, unless you bring your own transcripts. `check_names.py` needs it too, unless you give the times of the names
- `check_continuity.py`: `pip install numpy scipy praat-parselmouth` and the skill `audiobook-voice-check` beside it, unless you compare without recordings
- `make_m4b.py`, `check_master.py` and `check_release.py`: `ffmpeg`
- For PDFs: `pdftotext`, part of Poppler
- A voice: an account with a text-to-speech service, or a model on your own computer

The scripts only read and write inside the folder you start them from. Start them in your project folder. A result that exists already is never replaced, unless you add `--overwrite`.

## Try it

`examples/` holds a very short story with its notes:

```bash
python skills/audiobook-reading-direction/scripts/check_reading.py examples/the-last-jug.json --source examples/the-last-jug.txt
python skills/audiobook-recording/scripts/build_jobs.py examples/the-last-jug.json --config examples/voice.json --names examples/names.csv
```

## Tests

```bash
pip install -r tests/requirements.txt
python -m unittest discover -s tests
```

They need `ffmpeg` and cover every line and every branch of the scripts. Each change on GitHub runs them and has the code checked by SonarQube.

## Inspired by

Before version 1.1.0 we looked at how others solve the work around the reading. Three open projects gave us ideas for the additions. The text and code here are our own.

- [diy-audiobook](https://github.com/mickyyang-1407/diy-audiobook) by Micky Yang measures pace, voice levels and the encoded file, and records again only the lines that changed.
- [toni-the-bookmaker](https://github.com/kirhgoff/toni-the-bookmaker) prepares scanned books with great care before a voice reads them.
- [Long-Form-Content-Plugin](https://github.com/danielrosehill/Long-Form-Content-Plugin) by Daniel Rosehill looks for digits, symbols and acronyms in a script before it is recorded.

## License

Apache-2.0, see [LICENSE](LICENSE). The sample and its picture in `docs/assets` are not part of that licence, all rights reserved. Not affiliated with or endorsed by Anthropic, ElevenLabs or any other provider named here.
