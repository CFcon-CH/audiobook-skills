---
name: audiobook-continuity-check
description: Keeps a series of audiobooks consistent from the first volume to the last. Compares volumes for names that are spelled or stressed differently, changed voices, models, settings and directions, characters that are described in another way, a narrator who sounds higher, brighter, faster or flatter than before, and musical motifs in the wrong key, tempo or place. Use it before a new volume, part or season is recorded and again before it is mixed, when a voice model or provider changes, when someone says that a narrator or character "sounds different from last time", or whenever two or more recordings belong to one series.
---

# Keeping a series consistent

Listeners hear volume 4 months after volume 1, and still notice when a name has moved its stress or the narrator has become another person. Within one book `audiobook-voice-check` finds such faults. This skill looks across books.

## 1. Describe the series

One file lists the volumes in the order in which they appear. Paths start at the folder of the project.

```json
{
  "volumes": [
    {"name": "Volume 1", "script": "v1/story.json", "config": "v1/voice.json", "names": ["v1/names.csv"],
     "audio": "v1/paragraphs", "music": "v1/music.csv", "narrator": "Narrator A"},
    {"name": "Volume 2", "script": "v2/story.json", "config": "v2/voice.json", "names": ["v2/names.csv"]}
  ],
  "motifs": {
    "The well": {"meaning": "the promise nobody spoke aloud", "key": "D hijaz", "bpm": 72, "instrument": "oud"}
  },
  "accepted": []
}
```

Only `name` and `script` are needed. `script`, `config` and `names` are the files of the other skills. `audio` is the folder with one `<id>.wav` per paragraph, without music. If several narrators share the series, name them in `narrator`. Each is then compared with their own earlier volumes only.

`music` is a list of where the motifs are used, one row each. Keep it while you compose, because nobody can reconstruct it later:

```csv
motif;start_s;key;bpm;instrument
The well;312.4;D hijaz;72;oud
```

## 2. Compare before you record

```bash
python scripts/check_continuity.py series.json --no-sound
```

Run the script from the folder that holds the project, and call it by its full path. It only reads inside that folder and changes nothing.

| Part | What it reports |
| --- | --- |
| Names | another spoken form for the same narrator, another stress, a known name that the new list has forgotten |
| Voice, directions, characters | another voice, model, setting or base direction, and characters whose direction or description changed |
| Motifs | a motif that is not in the list, has another key, tempo or instrument, or is never used |

This is the cheapest moment. A wrong line in a names list costs nothing now and a whole volume later. Best of all, start a new volume with copies of the lists of the last one.

The lists show whether a name is meant to be spoken the same way. Whether it really is, only the sound tells. For that, measure each new volume against the accepted recordings of its names: `check_names.py --yardstick` in `audiobook-voice-check`, section 5.

A character may change. If a boy has grown up by volume 3, that belongs into the story and into `accepted`, not into a correction.

## 3. Measure after you record

```bash
python scripts/check_continuity.py series.json
```

It needs `audiobook-voice-check` beside this skill, and `pip install numpy scipy praat-parselmouth`. It measures every paragraph in which only the narrator speaks: level, pace, pitch, how far the melody moves, and brightness. The first volume of each narrator is the yardstick. A later one is reported when its middle value lies outside the range in which eight of ten paragraphs of that first volume lie.

So the limits come from the narrator and not from a table. We tried it on five finished stories. Four had the same voice: of twelve values that were compared with the first story, one missed its range, by a tenth of a semitone. The fifth had another voice, and pitch, melody, brightness and level all stood out. That is encouraging and no proof. It was one model and two voices, with 22 paragraphs each, and the pace was not part of it.

What a finding can mean:

- **All values have moved:** probably another voice, model or setting. Look at the second part of the report first.
- **Only level or brightness:** usually another export, filter or master. Compare recordings from the same step of the work.
- **Only pace or melody:** the story may ask for it. A sad volume is slower. Read the notes, then listen.

It can't tell whether two voices feel like the same person. Play the user ten seconds from the first and ten seconds from the new volume, one right after the other, with the same kind of scene and the same name in both. Their ear decides.

## 4. Accept or correct

Go through the list with the user. Correct what is a mistake, in the lists first and then in the recording, as `audiobook-recording` describes. Copy the lines that are meant to be different word for word into `accepted` in the series file, so that the next run shows only what is new.

If a provider retires a voice model, don't change in the middle of a volume. Record the same two paragraphs with the old and the new one, run the check on them, and let the user hear both.

## Done when

The report shows no differences, or only accepted ones, and the user has heard the comparison of first and new volume.
