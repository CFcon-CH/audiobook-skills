---
name: audiobook-reading-direction
description: Works out how a text should be read aloud before any voice records it. Reads the whole story for meaning, reads the punctuation to find who speaks each line and where the voice pauses, rises or rests, links each passage to what came before and what it sets up, then writes a reading note per paragraph (mood, pace, pauses, the word that carries the sense). Finds laments, pleas, prayers and words of comfort on its own, suggests how strongly each should move the listener and lets the user choose. Use it whenever someone wants to narrate, voice or record a story, book, chapter or script with text-to-speech or a human reader, says a TTS reading sounds flat, monotone, without feeling, glued together or wrongly stressed, mixes up who is speaking, or asks where to put emphasis, even if they never say "reading direction".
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
- **Which language and which names** need a pronunciation decision? Loan words and other difficult words count too. `audiobook-text-preparation` finds them in step 5. Look them up before the recording, then set `"words_checked": true` at the top of the script.
- **What has the user corrected before?** If there is a correction book from earlier stories, read all of it now, the reasons above all. See "Use what the user has corrected before" in step 4.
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
| `unsure` | A phrase written like `stress`, if you can't decide or doubt that the voice will do it. It gets played to the user. |
| `sense` | What happens here, what it refers back to or prepares, and what the listener should understand or feel. One to three sentences. |
| `watch` | Known traps: a name, an unannounced speaker, an earlier correction. |

**Link every passage in both directions** before you write its note:

- **Backward:** What does this line answer, repeat or contradict? What does the listener already know? A reply takes its weight from the words before it. If someone says "until the rain comes" to a man who has just complained that it never does, "comes" has to land.
- **Forward:** What does this line prepare? Date stones thrown aside in paragraph 2 are nothing, unless they start the whole story in paragraph 3. Then they need to be light but clear.

Put the link into `sense` in plain words ("answers his complaint from paragraph 6", "returns in the last line"). Voice models see only the text of one job, so a link that isn't written down is lost. When you change a paragraph, check the ones it links to as well.

How to find the stressed word: ask which question the sentence answers, given the sentences before it. "He reached the cup to his **daughter**" answers "to whom?", since the cup is already known. New information and contrast carry the stress, known information does not. If two readings are possible, the context decides, not the grammar.

**Ask this of every sentence, before the recording,** not only of those that look difficult: what does the listener know already, and what is new, asked for or set against something else? The new part carries the weight. Write a note where a voice would probably put it elsewhere. Places of these kinds had to be corrected after listening. The sentences are invented:

| Sentence | A voice tends to say | The sense asks for | Because |
| --- | --- | --- | --- |
| The four brothers shared one coat. | one **coat** | ***one*** coat | That there was only one is the point. A number that means something is no article. |
| Her brother went deaf in the war. She was born deaf. | born **deaf** | ***born*** deaf | Deafness is known. How it came is new. The contrast can also be unspoken, when everyone would assume the other thing. |
| He rose earlier than the baker. | **earlier** than the baker | earlier than the ***baker*** | The comparison tells how early that was. |
| She handed the cup to her daughter. | the **cup** | to her ***daughter*** | The cup was there before. |

If you can't decide, or if the whole meaning hangs on one word, put the phrase under `unsure`. After the recording, `audiobook-voice-check` cuts these places into one short file, so that the user hears a minute and not the whole chapter.

**Use what the user has corrected before.** `audiobook-voice-check` keeps a correction book for all stories: what was wrong, what is right and why. When the notes are written, hold the script against it, with the script `corrections.py` of that skill:

```bash
python corrections.py find story.json --book corrections.csv
```

It lists every place where a correction applies and fails until each one is noted under `watch` with its number, for example `C4: the contrast is *one*`. For a word, one note in the whole script is enough, because its spelling is settled once in the names list. If a correction doesn't fit a place, write that: `C4: not here, the coat is what counts`. It can only find the same words. So read the reasons as well and look for sentences of the same kind. A corrected "*one* coat" also speaks for "*one* bed".

**Divide long sentences into steps.** Where a new step begins without a mark, note it in `watch`, with a stroke at each place: `steps: She took the lamp from the wall | and went down to the river | and called his name`. Only in long sentences, and not before every "and". The text itself stays as the author wrote it.

Write notes that describe the scene, not only an emotion. "He asks for his life and does not cry" gives a reader more than "sad".

Read `references/reading-craft.md` before you write the notes. It covers sentence melody, pauses, tension, characters and the mistakes listeners noticed.

### 5. Find the passages that should move the listener

This step is not optional. A lament read in the calm base tone leaves the listener outside. Nothing is recorded before the text was searched for such passages and the user has decided each one.

**Find them by reading, not by searching for words.** You know the story by now. Look for:

- **Invocations:** "O you ...", "light of my eyes", a prayer, words to someone dead or to fate
- **Laments, pleas and fear of death** in direct speech
- **Verse that mourns** and love songs
- **Words of comfort** and counsel given out of love

**Only the character is moved, never the narrator.** The feeling belongs to what a character really says, prays, recites or sings. The narrator tells everything in the usual calm voice, also "then she wept bitterly", and also right before, between and after the words of the character. A narrator who sounds miserable takes away the effect of the speech. A listener told us so after hearing both. The same holds when a character tells a long story in the first person: the report stays calm, and only what is spoken or sung inside it is marked.

Reports, descriptions, quarrels, mockery and teachings without suffering don't belong here, even if they hold an "O".

**Suggest a strength for each.** Look at what is said, not at how loud it is:

| Strength | For | Effect |
| --- | --- | --- |
| `moving` | Comfort, wise counsel, tenderness | Soft and touched, the voice stays close to its usual pitch |
| `heartrending` | Lament, fear of death, grief, also quiet grief, mourning verse, love songs | Close to tears, the voice rises |

**Mark them in the script.** Give each passage a part of its own. It is always `speech` or `verse`. If a speech holds a calm report and one cry, split it, so that only the cry is marked:

```json
{"type": "speech", "speaker": "Mara", "text": "\"O my child, do not leave me!\"",
 "feeling": {"suggested": "heartrending", "why": "she begs him to live, and knows that he can't", "strength": ""}}
```

Then set `"feelings_checked": true` at the top of the script, also if you found none. The flag says that someone looked.

**Ask the user.** Show every passage with its place, your suggestion and the reason, and let them choose `moving`, `heartrending` or `calm`. One answer may cover a whole group ("all laments heartrending"), but don't fill in `strength` without an answer. If they are unsure, record two or three of the passages in both strengths, one after the other, each with a few seconds of what comes before (`--both` in `audiobook-recording`). That costs little and settles the question by ear.

Everything around these passages stays calm. That is what makes them work.

### 6. Check the notes

Save the result as a reading script (format below) and run:

```bash
python scripts/check_reading.py story.json --source original.txt --markdown story-notes.md
```

Run the scripts from the folder that holds the project, and call them by their full path. They only read and write inside that folder, so that a wrong path or paragraph id can't touch anything else.

It confirms that the wording, the punctuation and the case still match the source, that parts add up to their paragraph, that every paragraph has a note, that the moving passages were looked for and decided, and that every phrase under `stress` and `unsure` really occurs in the text. It also reminds you if nobody has looked up the loan words. It also writes a readable version for the user.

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

### 7. Show it, then test a sample

Give the user the overview from step 2, the character hints and a few typical notes. Have a sample of two to four minutes recorded before the whole text. Choose one that holds calm narration, a dialogue and a difficult name.

The user's ear decides. When they correct something, work out the rule behind it, apply it to the rest of the text and add it to `watch`, so that a later re-recording doesn't lose it. Write it into the correction book too, so that the next story starts with it.

## Reading script format

UTF-8 JSON. The other audiobook skills in this collection read the same file. `examples/` in the repository holds a complete one.

```json
{
  "title": "The Well at the Edge of Town",
  "language": "en",
  "overview": "What the story is about, turning points, returning phrases.",
  "feelings_checked": true,
  "words_checked": true,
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
        "unsure": [],
        "sense": "He answers without speaking. Leave the listener a moment to notice.",
        "watch": []
      },
      "pause_after": 1.8
    }
  ]
}
```

`section` groups paragraphs that are recorded together. `type` is `title`, `narration`, `speech` or `verse`. `pause_after` is in seconds. A part that should move the listener also has `feeling`, see step 5.

## Next step

`audiobook-recording` turns the reading script into recording jobs.
