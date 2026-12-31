# Audiobook skills

Four skills that help an AI agent make audiobooks that sound read by a person, not generated. They work with [Claude Code](https://code.claude.com) and other agents that read `SKILL.md` files.

They come from producing several hours of German audiobook with one listener who corrected every wrong stress, pause and click. The main lesson: **the agent has to understand the story before the voice model speaks.** Once every paragraph had a note on its meaning, mood and pace, the same voice sounded clearly better.

## Skills

| Skill | What it does |
| --- | --- |
| `audiobook-reading-direction` | Reads the whole text for meaning, settles who speaks, and writes a note per paragraph: mood, pace, pauses, the word that carries the sense. |
| `audiobook-recording` | Turns the notes into text-to-speech jobs: voice, names, directions, price approval, retakes, joining. |
| `audiobook-voice-check` | Finds tinny sentences, clicks, clipping, dropouts and words that differ from the script. |
| `audiobook-mix-and-package` | Puts music under the voice, masters, and builds an M4B with chapters and cover. |

Each one works alone. Together they share one file, the reading script.

## What they can do

- **Understand the text:** The agent reads the whole story first, finds the turning points and settles who speaks. Then it notes pace, stress, meaning and pauses for each paragraph. A script checks that the wording stays unchanged.
- **Prepare the recording:** Choice of voice, pronunciation of names, delivery directions, a price before every recording and rules for retakes. A tag such as "..., he cried" stays joined to the speech before it.
- **Check the voice:** Finds tinny sentences, possible clicks, clipping, dropouts and words that differ from the script.
- **Mix and package:** Starting values for music under a voice and for mastering, plus a finished audiobook file with chapters and cover.

## What they can't do

- **Speak:** You need your own account with a voice provider. The skills send nothing there and spend no credits.
- **Make music:** They don't compose, and they don't control a DAW or mastering software.
- **Judge beauty:** Whether a reading is moving or stressed correctly is for a person to hear. Faults shorter than about half a second can also slip through.
- **Guarantee results everywhere:** The experience comes from German recordings with ElevenLabs Eleven v4, corrected by one listener. Tricks and values may differ for other languages and models.
- **Clear rights:** Check for yourself that you may use the text and the music, and say that the voice is AI-generated when you share the result.

## Install

In Claude Code:

```text
/plugin marketplace add CFcon-CH/audiobook-skills
/plugin install audiobook-skills@cfcon-audiobook
```

For any other agent, copy the folders you need from `skills/` into its skills folder.

Then ask, for example: *"Here is my story. Work out how it should be read and prepare the recording."*

## Requirements

- Python 3.9 or newer. Three of the scripts need nothing else.
- `check_audio.py`: `pip install numpy scipy`
- `check_words.py`: `pip install faster-whisper`, unless you bring your own transcripts
- `make_m4b.py`: `ffmpeg`
- An account with a text-to-speech provider. The skills don't call any provider themselves and never spend credits.

## Try it

`examples/` holds a very short story with its notes:

```bash
python skills/audiobook-reading-direction/scripts/check_reading.py examples/der-letzte-krug.json --source examples/der-letzte-krug.txt
python skills/audiobook-recording/scripts/build_jobs.py examples/der-letzte-krug.json --config examples/voice.json --names examples/names.csv
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

Apache-2.0, see [LICENSE](LICENSE). Not affiliated with or endorsed by Anthropic or ElevenLabs.
