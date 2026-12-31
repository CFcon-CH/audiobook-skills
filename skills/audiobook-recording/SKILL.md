---
name: audiobook-recording
description: Turns a story with reading notes into text-to-speech recordings that sound like one person reading aloud. Covers choosing a voice, pronunciation of names, delivery directions, grouping text into jobs, price approval, retakes and joining the pieces with the right pauses. Use it whenever someone records an audiobook, story, chapter or long narration with ElevenLabs or another TTS model, or complains about mispronounced names, wrong stress, speech and "he said" sounding like separate takes, a voice that changes between paragraphs, or credits wasted on retakes.
---

# Recording an audiobook with a voice model

The input is a reading script as described in `audiobook-reading-direction`. If there is none, make one first. Recording without it is the most expensive way to find out what the text means.

The examples use ElevenLabs Eleven v4, where most of this was learned. The method applies to other models, but the exact spelling tricks do not. Read `references/model-behaviour.md` before you write directions or respell names.

## Workflow

### 1. Voice

Record the same two or three sentences with three to five voices. Include calm narration, one line of dialogue and one name. Let the user choose by ear. Don't clone a real person's voice without that person's consent.

### 2. Names and loan words

Collect every name, title and loan word. Decide the stressed syllable from the original language, then keep the decision in one CSV:

```csv
written;spoken;note
Harun;Harún;stress on the second syllable
Wesir;Wesír;stress on the second syllable
```

`written` is the form in the script and `spoken` is what the model gets to see. The story text itself never changes, so a better spelling later means editing one line. Record all names in short sentences as one cheap test and have the user approve it.

### 3. Directions

A direction is a short list of attitudes for the model, such as `calm, warm, storytelling`. Derive it from the reading notes. Keep the narrator's base direction the same through the whole book and deviate only where a note calls for it. Put this in a config file:

```json
{
  "narration": "calm, warm, storytelling",
  "verse": "calm, slow, lyrical",
  "speakers": {"Ghost": "calm, low, serious, storytelling"},
  "paragraphs": {"30": "slow, calm, low, soft, storytelling"},
  "max_chars": 1700,
  "price": {"per_chars": 50, "credits": 0.23}
}
```

`paragraphs` overrides the narrator for single paragraphs. Look up the current price of your provider. The one above is only an example.

### 4. Build the jobs

```bash
python scripts/build_jobs.py story.json --config voice.json --names names.csv --out jobs.json
```

The script groups pieces with the same direction inside a section into one job, because one long take sounds more even than many short ones. It keeps speech and a following tag ("...", he cried) in one piece. Recorded separately, the tag starts afresh and the seam is audible.

Before you send anything, go through `jobs.json` and compare it with the notes. For stressed words and traps in `watch`, adjust the `text` of the piece by hand where the model needs help.

### 5. Price and approval

Tell the user the price, a ceiling that includes retakes (add about 15 to 20 percent) and what the sample alone costs. Wait for a clear yes. Approval for a sample does not cover the rest. Check whether the account tops itself up automatically below some balance, and say so if this job would trigger it.

### 6. Sample first, then the rest

Record the sample chosen in the reading notes. After approval, record section by section, and keep every original file with its job number.

### 7. Cut, check, join

1. Cut each take at the pauses between its pieces. Word timestamps from a speech recogniser help to find them. Cut in the silence, never inside a word.
2. Join the pieces of each paragraph into one WAV named `<id>.wav`. Use about 0.5 s between a tag and the speech after it, about 0.45 s before narration that continues the sentence and about 0.8 s between sentences.
3. Match the loudness of the takes to each other.
4. Run `audiobook-voice-check` before the user hears anything.
5. Join the paragraphs:

```bash
python scripts/join_paragraphs.py story.json --audio paragraphs/ --out voice.wav --timeline timeline.csv
```

### 8. Corrections

- Send the user only the affected place: a few seconds before and after the change.
- Re-record the whole sentence. Single words copied from another take were heard as cut together.
- Give the model the sentence before as context, then cut it off.
- Add every accepted correction to `watch` in the reading script. **A new recording of a paragraph loses all earlier corrections in it**, so check each one again before delivery.
- Keep old versions. Give replacements a new version number.

## Done when

The user has approved the voice alone, without music. Mixing before that means doing the mix again after every correction. Continue with `audiobook-mix-and-package`.
