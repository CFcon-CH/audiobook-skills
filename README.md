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

## Limits

- The advice was tested in German with ElevenLabs Eleven v4 and one listener. The method should carry over. The spelling tricks and numbers may not.
- The scripts find known faults. They can't tell whether a reading is good. A person has to listen.
- Make sure that you may record and share the text and the music, and say that the voice is AI-generated.

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

Apache-2.0, see [LICENSE](LICENSE). Not affiliated with or endorsed by Anthropic or ElevenLabs.
