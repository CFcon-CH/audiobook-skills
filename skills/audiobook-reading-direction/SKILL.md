---
name: audiobook-reading-direction
description: Works out how a text should be read aloud before any voice records it. Reads the whole story for meaning, reads the punctuation to find who speaks each line and where the voice pauses, rises or rests, links each passage to what came before and what it sets up, then writes a reading note per paragraph (mood, pace, pauses, the word that carries the sense). Use it whenever someone wants to narrate, voice or record a story, book, chapter or script with text-to-speech or a human reader, says a TTS reading sounds flat, monotone, glued together or wrongly stressed, mixes up who is speaking, or asks where to put emphasis, even if they never say "reading direction".
---

# Reading direction for audiobooks

A voice model reads sentences. A good narrator reads a story: they know on page one which detail matters on page thirty. This skill closes that gap. You read the complete text first, understand it, and write down for each paragraph how it should be read and why.

If the text comes from a PDF, an EPUB or a scan, clean it with `audiobook-text-preparation` first.

Do this before the first recording. Fixing the reading paragraph by paragraph afterwards costs more and never becomes consistent.

## Workflow

### 1. Settle the ground rules

Find out, or decide and say so:

- **Is the wording fixed?** For an existing work, leave every word alone. Spelling, punctuation and numerals may change only if the user agrees. For the user's own text, see `references/writing-for-the-ear.md`.
- **One narrator or a cast?** Default to one narrator who hints at the characters. It is easier to keep consistent, and it sounds like being read to.
- **Which language and which names** need a pronunciation decision?
- **May the user record and share this text?** Ask about rights when the work may still be in copyright.

### 2. Read the whole text for meaning

Read to the end before you write a single note. Then answer these questions in a few sentences each, because every later choice follows from them:

- What is the story about underneath the plot (ingratitude, homesickness, a debt)?
- Where are the turning points, and which paragraph is the real high point?
- Which small details are planted early and matter later? The narrator has to place them lightly but clearly.
- Which phrases return? They should sound alike each time, so the listener recognises them.
- How many levels of telling are there (narrator, a character telling a story, a character inside that story)? Each change of level needs an audible break.
- What does each character want, and how do they change?

### 3. Let the punctuation show who speaks

The marks are the author's own reading direction. Quotation marks show where a character begins and ends, a colon announces, a comma after a speech carries on, a semicolon balances two thoughts. Read `references/punctuation.md` before this step, above all for older books, stories inside stories and digitised texts with missing marks.

Go through every quotation and name its speaker. Mark the ones the text leaves open, because a listener cannot see a new line or a quotation mark. For those, plan a short pause and a clear change of attitude.

Split each paragraph into parts: narration, speech, verse. Words between two halves of a speech ("said the king") belong to the narrator, not to the character. If a mark is missing, settle the speaker in `parts` and `speaker` and leave the text alone until the user agrees to a change.

### 4. Write one note per paragraph

| Field | What goes in |
| --- | --- |
| `pace` | "calm", "slow", "slightly quicker, then firm". Name a change if there is one. |
| `stress` | The word that carries the sense, inside its phrase: `only *once* more`. Often empty. |
| `sense` | What happens here, what it refers back to or prepares, and what the listener should understand or feel. One to three sentences. |
| `watch` | Known traps: a name, an unannounced speaker, an earlier correction. |

**Link every passage in both directions** before you write its note:

- **Backward:** What does this line answer, repeat or contradict? What does the listener already know? A reply takes its weight from the words before it. If someone says "until the rain comes" to a man who has just complained that it never does, "comes" has to land.
- **Forward:** What does this line prepare? Date stones thrown aside in paragraph 2 are nothing, unless they start the whole story in paragraph 3. Then they need to be light but clear.

Put the link into `sense` in plain words ("answers his complaint from paragraph 6", "returns in the last line"). Voice models see only the text of one job, so a link that isn't written down is lost. When you change a paragraph, check the ones it links to as well.

How to find the stressed word: ask which question the sentence answers, given the sentences before it. "He reached the cup to his **daughter**" answers "to whom?", since the cup is already known. New information and contrast carry the stress, known information does not. If two readings are possible, the context decides, not the grammar.

Write notes that describe the scene, not only an emotion. "He asks for his life and does not cry" gives a reader more than "sad".

Read `references/reading-craft.md` before you write the notes. It covers sentence melody, pauses, tension, characters and the mistakes listeners noticed.

### 5. Check the notes

Save the result as a reading script (format below) and run:

```bash
python scripts/check_reading.py story.json --source original.txt --markdown story-notes.md
```

Run the scripts from the folder that holds the project, and call them by their full path. They only read and write inside that folder, so that a wrong path or paragraph id can't touch anything else.

It confirms that the wording, the punctuation and the case still match the source, that parts add up to their paragraph, that every paragraph has a note and that every stress phrase really occurs in the text. It also writes a readable version for the user.

**Changes that the user wants**, such as one style of quotation marks or a corrected misprint, have to be approved one by one and not waved through. Let the script list them:

```bash
python scripts/check_reading.py story.json --source original.txt --changes changes.csv
```

Each row shows one change with the words before it. Go through the list with the user and write `yes` under `approved`. Until then the check fails. An approval holds for its one place only. For a change that runs through the whole book, add a row with `*` as the paragraph, for example `*;;;“;»;yes`. Such rows cover punctuation and case, never words. Run the check again after every edit: what is new is added to the list, what you decided stays.

The parts are compared with their paragraph just as strictly, because the voice reads the parts.

Then check by eye:

- Is most of the text calm? If half the paragraphs are "tense" or "moving", nothing is.
- Do more than about half the paragraphs have a stressed word? Then remove the weaker ones.
- Does each peak have a quiet stretch before and after it?

### 6. Show it, then test a sample

Give the user the overview from step 2, the character hints and a few typical notes. Have a sample of two to four minutes recorded before the whole text. Choose one that holds calm narration, a dialogue and a difficult name.

The user's ear decides. When they correct something, work out the rule behind it, apply it to the rest of the text and add it to `watch`, so that a later re-recording doesn't lose it.

## Reading script format

UTF-8 JSON. The other audiobook skills in this collection read the same file. `examples/` in the repository holds a complete one.

```json
{
  "title": "The Well at the Edge of Town",
  "language": "en",
  "overview": "What the story is about, turning points, returning phrases.",
  "characters": {"Mara": "Tired, dry humour. Firm once she has the key."},
  "paragraphs": [
    {
      "id": "12",
      "section": "2",
      "level": "main",
      "text": "\"Where is it?\" asked Mara. The old man looked at the well.",
      "parts": [
        {"type": "speech", "speaker": "Mara", "text": "\"Where is it?\""},
        {"type": "narration", "text": "asked Mara. The old man looked at the well."}
      ],
      "reading": {
        "pace": "calm, slower at the end",
        "stress": ["looked at the *well*"],
        "sense": "He answers without speaking. Leave the listener a moment to notice.",
        "watch": []
      },
      "pause_after": 1.8
    }
  ]
}
```

`section` groups paragraphs that are recorded together. `type` is `title`, `narration`, `speech` or `verse`. `pause_after` is in seconds.

## Next step

`audiobook-recording` turns the reading script into recording jobs.
