---
name: audiobook-recording
description: Turns a story with reading notes into text-to-speech recordings that sound like one person reading aloud. Covers choosing a voice, pronunciation of names, delivery directions, grouping text into jobs, price approval, replacing single sentences without recording everything again, and joining the pieces with the right pauses. Use it whenever someone records an audiobook, story, chapter or long narration with ElevenLabs or another TTS model, or complains about mispronounced names, wrong stress, speech and "he said" sounding like separate takes, a voice that changes between paragraphs, or wants to fix one sentence without spending credits on the whole chapter.
---

# Recording an audiobook with a voice model

If the production has more than one chapter or session, keep its logbook with `audiobook-production-manager` from the start: every price, take and approval. Before a new volume of a series, compare its lists with the earlier ones, see `audiobook-continuity-check`.

The input is a reading script as described in `audiobook-reading-direction`. If there is none, make one first. Recording without it is the most expensive way to find out what the text means.

The examples use ElevenLabs Eleven v4, where most of this was learned. The method applies to other models, but the exact spelling tricks do not. Read `references/model-behaviour.md` before you write directions or respell names.

**First find out what the user has.** An account with an online service, a model on their own computer, or nothing yet? Ask, don't assume. The scripts here never contact a service. They write the jobs, and you send them with the tool, API or local model that the user gave you access to, after the price is approved. Without such access, hand the user the text of each job to paste in, and ask for the recordings back with the job number in the name, for example `job-003_take-1.wav`.

## Workflow

### 1. Voice

Record the same two or three sentences with three to five voices. Include calm narration, one line of dialogue and one name. Let the user choose by ear. Don't clone a real person's voice without that person's consent.

### 2. Names and loan words

Collect every name, title and loan word. Decide the stressed syllable from the original language, then keep the decision in one CSV:

```csv
written;spoken;note
Harun;Harún;stress on the second syllable
Idris;Idrís;stress on the second syllable
```

`written` is the form in the script and `spoken` is what the model gets to see. The story text itself never changes, so a better spelling later means editing one line. Record all names in short sentences as one cheap test and have the user approve it.

An approved test does not make every later sentence right. The same spelling can come out with a different stress in one place of the book. Add a column `stress` (`2/2` is the second of two syllables), and `audiobook-voice-check` compares every occurrence of a name with all the others. `build_jobs.py` ignores the column.

Ordinary loan words belong in this list as well, not only names. A listener stopped at a plant name that nobody had thought of checking. `audiobook-text-preparation` lists the candidates (step 5 there). Look them up in a pronouncing dictionary and note the source in a column `source`.

Keep one names list for all books of a series, and keep the accepted recordings of each name as well. `audiobook-voice-check` files them per narrator and measures every later recording against them (section 5 there).

Numbers and abbreviations work the same way. `audiobook-text-preparation` lists them in a second CSV, and `--names` takes both: `--names names.csv readings.csv`.

### 3. Directions

A direction is a short list of attitudes for the model, such as `calm, warm, storytelling`. Derive it from the reading notes. Keep the narrator's base direction the same through the whole book and deviate only where a note calls for it. Put this in a config file:

```json
{
  "voice_id": "the id of the voice at your provider",
  "model": "the name of the model",
  "settings": {"stability": 0.5},
  "narration": "calm, warm, storytelling",
  "verse": "calm, slow, lyrical",
  "speakers": {"Ghost": "calm, low, serious, storytelling"},
  "paragraphs": {"30": "slow, calm, low, soft, storytelling"},
  "max_chars": 1700,
  "price": {"per_chars": 50, "credits": 0.23}
}
```

**With another model, look up first how it takes directions.** `text` in a job begins with the direction in square brackets, as Eleven v4 reads it. A model that doesn't know this form may read the brackets aloud. Then send `direction` on its own and build the text from `pieces`. In a moving passage the direction changes in the middle of a piece, so send each stretch separately there, or ask the user whether one direction for the whole passage is good enough. Qwen3-TTS, for example, has a separate field `instruct`, and according to its documentation only the 1.7B variants CustomVoice and VoiceDesign follow it. We haven't tested these skills with it. For a local model leave `price` out of the config, because it costs no credits.

`voice_id`, `model` and `settings` are written into every job, because a sentence recorded with another voice is another recording. Use the names and values of your provider. `paragraphs` overrides the narrator for single paragraphs. Look up the current price of your provider. The one above is only an example.

**Moving passages** bring their own directions. The reading script marks them under `feeling`, and the user has chosen a strength for each. `moving` and `heartrending` have starting values in the script. Replace them with `"feelings": {"moving": "...", "heartrending": "..."}`. They hold for speech and verse only. The narrator keeps the usual direction, without `sad`, `hushed`, `moved` or `slow`, and if an older script marks a narrated sentence, it is read calmly. A single passage can have its own words in `feeling.direction`, for example `crying, heartbroken, trembling voice` for speech under tears or `slow, tender, loving, deeply moved, warm` for comfort. `references/model-behaviour.md` says what was tried.

### 4. Build the jobs

```bash
python scripts/build_jobs.py story.json --config voice.json --names names.csv --out jobs.json
```

Run the scripts from the folder that holds the project, and call them by their full path. They only read and write inside that folder, so that a wrong path or paragraph id can't touch anything else.

The script groups pieces with the same direction inside a section into one job, because one long take sounds more even than many short ones. It keeps speech and a following tag ("...", he cried) in one piece. Recorded separately, the tag starts afresh and the seam is audible.

**It stops if the moving passages are not settled.** Without `feelings_checked` in the reading script, or with a passage that nobody has decided, there are no jobs. Go back to step 5 of `audiobook-reading-direction` and ask the user. If they want to hear the difference first, this plans only the passages of the named paragraphs, each in both strengths:

```bash
python scripts/build_jobs.py story.json --config voice.json --names names.csv --both 12 31 --out sample-jobs.json
```

Put the old reading, `moving` and `heartrending` one after the other into one file per passage, with a few seconds of what comes before. An approved take of the sample can be used again with `--previous`.

Each moving passage gets a job of its own, together with the narrated sentence before and after it. Those keep the narrator's usual direction, and it changes right before the words of the character. Record such a job in one go and cut only in its outer pauses, from about 0.4 s. Keep a whole song or poem in one job. Up to about 1,100 characters went well.

Before you send anything, go through `jobs.json` and compare it with the notes. For stressed words and traps in `watch`, adjust the `text` of the piece by hand where the model needs help. For the `steps` of a long sentence, put a comma where a stroke stands and none is written. Do that only here in the job, never in the reading script, because readers get that text. If the correction book of `audiobook-voice-check` has an entry for the place, start with what helped there (`fix`).

**After the user has approved a take**, write its file name into `take` of that job, for example `"take": "job-003_take-2.wav"`. That is how the next step knows which version counts. A job without it counts as not recorded.

**After a change to text, names or directions**, don't record everything again. Give the script all job files that were already recorded:

```bash
python scripts/build_jobs.py story.json --config voice.json --names names.csv --previous jobs.json --reuse reuse.csv --out jobs-2.json
```

`jobs-2.json` then holds only the pieces that are new or changed, and the price covers only those. The job numbers continue. `reuse.csv` says which old take, by its file name, belongs to which paragraph. A take is used again only if text, speaker, direction, voice, model and settings are all the same. The script says which old jobs it left out and why. Next time, name both files after `--previous`. If every piece of a paragraph can be reused, keep its finished WAV, because that one also holds the sentences you replaced later. The script compares what it wrote itself, so changes you made by hand in a job file don't cause a new recording, but they are not carried over into new pieces either. List a job file only if it was really recorded.

Job files made before version 1.4 don't say which voice they were recorded with. The script doesn't guess: it plans those pieces again and tells you. If you know that voice, model and settings are the ones in the config and that the takes were approved, add `--trust-old`.

**Nothing is overwritten by accident.** If a result exists already, the script stops and leaves it alone. Choose a new name, such as `jobs-2.json`. `--overwrite` is for results that nobody needs any more, never for a recorded job file or an approved track.

### 5. Price and approval

Tell the user the price, a ceiling that includes retakes (add about 15 to 20 percent) and what the sample alone costs. Wait for a clear yes. Approval for a sample does not cover the rest. Check whether the account tops itself up automatically below some balance, and say so if this job would trigger it.

### 6. Sample first, then the rest

Record the sample chosen in the reading notes. After approval, record section by section, and keep every original file with its job number.

### 7. Cut, check, join

1. Cut each take at the pauses between its pieces. Word timestamps from a speech recogniser help to find them. Cut in the silence, never inside a word.
2. Join the pieces of each paragraph into one WAV named `<id>.wav`. Use about 0.5 s between a tag and the speech after it, about 0.45 s before narration that continues the sentence and about 0.8 s between sentences. Keep the pauses after sentences even, mostly 0.6 to 1.0 s, with about 0.6 s at a semicolon. Lengthen the short ones inside a take as well, in the silence.
3. Match the loudness of the takes to each other.
4. Run `audiobook-voice-check` before the user hears anything.
5. Join the paragraphs:

```bash
python scripts/join_paragraphs.py story.json --audio paragraphs/ --out voice.wav --timeline timeline.csv
```

### 8. Corrections: replace the sentence, not the chapter

Recording a whole paragraph again costs more and risks everything in it that was already right. Replace only what is wrong:

1. **Look in the archive first.** An older take of the same sentence may be clean, and it costs nothing. Use it only as a whole sentence, from the same voice, and check that it contains all later corrections.
2. **Otherwise record one whole sentence again.** Never single words: patched words were heard as cut together. Speech and its tag count as one sentence. Give the model the sentence before as context, then cut it off.
3. **Collect** several corrections with the same direction into one job, separated by blank lines. Name the price first.
4. **Put it in its place:**

   ```bash
   python scripts/replace_passage.py voice.wav sentence.wav --start 312.40 --end 316.95 --out voice_v2.wav
   ```

   Start and end lie in the pauses around the old sentence. Both files may be WAV with 16, 24 or 32 bit or 32-bit float, as studio programs export them. The result keeps the format of the track, and only the bytes of the passage are exchanged, so nothing else is converted. The script matches the loudness, keeps the total length and confirms that everything outside is identical. So music, chapter marks and all other places stay where they are. If the new sentence is too long for its slot, include more of the pause or record it again.
5. **Check the place** with `audiobook-voice-check` and send the user only those few seconds, old and new.

   **For a moving passage**, never bend pitch or stress of an existing take, and don't put it together from several takes. Our listener heard that at once: it sounded operated on, and the flow was broken. Record the whole passage again with the sentences around it.

   If the sentence holds a name, measure it first against the accepted occurrences of that name (section 5 there: length, level and pitch of the stressed syllable). A longer vowel alone is not enough: two retakes with a longer vowel than the faulty one were still rejected by ear.
6. **Mix, master and package again** once, after the last correction, not after each one.

Add every accepted correction to `watch` in the reading script, and to the correction book with its reason, the user's words and the accepted take (`audiobook-voice-check`, section 6). **A new recording loses all earlier corrections in it**, so check each one again before delivery. Keep old versions and give replacements a new version number.

For scale: in one production, 59 places in five finished pieces, about 226 minutes in total, were replaced for about 43 credits, where one of those pieces alone had cost several times as much to record. Your price depends on your provider.

## Done when

The user has approved the voice alone, without music. Mixing before that means doing the mix again after every correction. Continue with `audiobook-mix-and-package`.
