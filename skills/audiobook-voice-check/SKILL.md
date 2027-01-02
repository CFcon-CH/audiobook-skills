---
name: audiobook-voice-check
description: Checks recorded narration for the faults that voice models really make before anyone has to listen to all of it - missing, added or wrong words, single sentences that sound tinny or far away, endings that rise where they should fall, passages at the wrong pitch, clicks, clipping, dropouts and earlier corrections lost in a retake, and names whose stress differs from one occurrence to the next or from the recordings of that name the user has already accepted, also across several books. Keeps a book of the user's corrections and checks every new story and recording against it. Use it after every TTS recording of an audiobook, story or long narration, before mixing or delivery, and whenever a listener reports a click, a dull or "blechern" sentence, a sudden change in sound, a name stressed wrongly in one place, or a word that is not in the text.
---

# Checking a narration

Five check scripts do the listening that machines are good at, and a correction book remembers what people have heard. What remains is a short list of places for a human ear. A clean report means that none of the known faults was found. It does not mean the reading is good, so never tell the user that a recording "sounds good" because of it.

The sound, level and pitch checks read WAV with 16, 24 or 32 bit and 32-bit float. Install once: `pip install numpy scipy`, plus `pip install praat-parselmouth` for the pitch and name checks and `pip install faster-whisper` for the word check and for finding the names.

## 1. Sound

```bash
python scripts/check_audio.py paragraphs/*.wav
```

Run the scripts from the folder that holds the project, and call them by their full path. They only read and write inside that folder, so that a wrong path or paragraph id can't touch anything else.

| Finding | Meaning | What to do |
| --- | --- | --- |
| `muffled` | High frequencies are cut off hard at about 8 kHz. The sentence sounds tinny, flat or further away. | Record it again with a short lead-in sentence. Equalising was tried and rejected by the listener. |
| `click` | A possible click: a hard spike that stops at once, often between "ch" and t or d. The three strongest per file are listed, some are ordinary consonants. | Listen to it. If it bothers, soften it over about 3 ms, only above 1.5 kHz, or record again. |
| `clipping` | The level hits the maximum. | Go back to the original take and lower the level. |
| `dropout` | Digital silence in the middle of speech. | Check the cut. |
| `long pause` | More than 3 s of silence inside a paragraph. | Often intended. Compare with the notes. |

Run the check on single paragraphs or takes. In a long file with music, single bad sentences disappear.

`muffled` compares the band just below 8 kHz with the band just above it, in windows of 0.6 s. Faults shorter than about half a second can slip through. The default limit of 30 dB fitted recordings at 44.1 kHz. If a whole file is flagged, its sample rate or format probably has no content above 8 kHz at all, and the test says nothing about single sentences.

### One tinny sentence is never the only one

When a listener reports a sentence like this, don't just fix that sentence. In one production a listener heard a single "tinny" line. Measuring it showed the cut at 8 kHz, and a search for the same fault found eight more in the finished recordings that nobody had reported yet.

1. **Measure the reported sentence.** Run `check_audio.py` on its paragraph and confirm the cause. If `muffled` stays silent, try `--muffled-db 20` and compare with a good sentence nearby. It may be a different fault.
2. **Search everything.** Run the same check over all recordings of the project, including parts that were already approved.
3. **Replace every hit**, only that sentence, with a lead-in. `audiobook-recording` describes how in step 8. Name the price first.
4. **Measure again.** A retake can have the same fault. Replace the old take only when the new one is clean.
5. **Rebuild** each mix, master and package that contains a replaced sentence, and give the user the list of places.

The same order works for every fault that can be measured: understand one case, then look for its siblings.

## 2. Wording

```bash
python scripts/check_words.py story.json --audio paragraphs/ --language de
```

It transcribes every `<id>.wav` and lists each difference from the script with its time. Many of them are errors of the recogniser: names, old words, compound words. Judge each one:

1. Is it a name or an old form? Probably a false alarm. Listen once, then ignore it.
2. Is a short word added or missing ("um", "yes", "not")? Take it seriously. Voice models do add words.
3. Unclear? Transcribe a tight excerpt of the place again with a larger model.

Use `--transcripts folder/` if you already have transcripts as `<id>.txt`.

Numbers and abbreviations often differ only in spelling ("1832" against "eighteen thirty-two"). Compare them with the readings list from `audiobook-text-preparation`.

## 3. Pitch and sentence endings

```bash
python scripts/check_pitch.py paragraphs/*.wav --script story.json
```

It splits each recording at its pauses and gives two kinds of hints:

- `rising end`: the voice climbs in its last third of a second and does not come down. Right for a yes or no question, wrong for a statement. Lines that end in a colon are the usual culprits.
- `pitch jump`: a passage sits more than four semitones away from the narrator's usual pitch, for example a stern king who suddenly sounds like another person.

Expect many hints that are fine, because questions rise and characters may sound different. Compare each one with the text and the reading notes, then listen. An ending that stays level instead of rising is not found, so also listen to the last sentence of each paragraph. Run the script on one narrator at a time.

## 4. Level and pace

```bash
python scripts/check_balance.py paragraphs/*.wav --script story.json
```

It compares every paragraph with the median of all: `louder` and `quieter` from 2 dB, `faster` and `slower` from 12 percent. Pauses are left out. In 94 paragraphs of two finished stories nothing went beyond these limits, so a hit is worth a listen. Run it on one narrator at a time.

- **Level:** usually a different take. Correct the volume of the whole paragraph, never inside a sentence. A whispered scene may be quieter on purpose.
- **Pace:** compare with `pace` in the reading notes. A slow farewell is right, a hurried paragraph in a calm scene is not. A paragraph that is far too fast or slow may also have lost or repeated words, so look at the word check. If the pace is wrong, record it again and don't stretch the audio.

Only whole paragraphs are measured. A single loud word is not found.

## 5. Names, every time they occur

A voice model can say a name rightly eight times and wrongly the ninth. Checking the first appearance doesn't find that. The other occurrences are the best yardstick there is: same name, same voice, already heard and accepted.

```bash
python scripts/check_names.py story.json --names names.csv --audio paragraphs/ --language en --save places.csv
```

The names list from `audiobook-recording` needs one more column, `stress`: the stressed syllable and the number of syllables.

```csv
written;spoken;note;stress
Marek;Marék;stress on the second syllable;2/2
Tamira;Tamíra;stress on the second syllable;2/3
```

The script finds each name through the text, lays all its occurrences over each other and measures the stressed syllable:

| Value | Meaning | Marked `CHECK` |
| --- | --- | --- |
| ms | how long the stressed syllable stays strong, within 10 dB of the loudest moment of the name | below 60 percent of the others |
| dB | its level against the strongest other syllable | 5 dB weaker than in the others |
| semitones | its pitch against the other syllables | 4 semitones lower than in the others |

"The others" is the median of all other occurrences. Every value is printed, also where nothing is marked, so read the list and don't only count the marks.

**These limits are reference points, not proven borders.** They come from one name in one production, with nine occurrences and two retakes. The occurrence that the listener had reported was strong for 20 ms where the others had 110 to 205, and it was about 8 dB weaker. It was found, and none of the other eight was marked.

**It does not find everything.** The listener also rejected two retakes of that sentence. The first was marked. The second was not: length and level were like the others, only the voice did not rise on the stressed syllable. A later retake was accepted by ear, and it was not marked either: strong for 155 ms, the stressed syllable about 3 dB stronger than the other one and slightly higher. A low pitch alone proves nothing either, because the voice falls at the end of a sentence even when the stress is right. So a mark means "listen here", and no mark means "no known fault", never "correct".

- Listen to every marked place next to two unmarked ones.
- `can't be told apart` and `not found` mean that this place was not measured. Listen to it.
- A name with fewer than three recordings to compare with can't be judged. Listen to each.
- If all occurrences are wrong in the same way, nothing stands out. So still listen to the first one.
- Names inside a compound or with an ending ("Marek's") may be missed. Compare the number of places with the text.
- Without speech recognition, give the times yourself: `--places places.csv` instead of the story, with the columns `name;file;start_s;end_s;retake`. About 0.05 s of error is fine.

### Before you deliver a retake

Measure every retaken sentence that holds a name before the user hears it. Put the retake into the same folder, add a line for it to `places.csv` with `yes` under `retake`, delete the line of the faulty place and run:

```bash
python scripts/check_names.py --places places.csv --names names.csv --audio paragraphs/
```

A retake is compared with the accepted recordings and never counts as a yardstick itself. If it is marked, don't deliver it as corrected. Listen to it, or play it to the user as a doubtful take. If it isn't, compare its three values with the accepted ones by eye, then listen: does the voice lift or lean on the right syllable? If you can't listen, tell the user that the stress is measured but not heard.

### One yardstick for every book

Inside one book the occurrences can only be compared with each other. If all of them are wrong in the same way, or if the next volume says the name differently, nothing stands out. So keep the recordings of each name that the user has accepted, and measure everything new against them before anyone listens.

**Keep what was accepted.** Save the places with `--save`, delete every line that was not accepted, or that stood out and that the user has not heard yet, and file the rest:

```bash
python scripts/keep_names.py accepted.csv --audio paragraphs/ --yardstick yardstick/narrator-1 --level confirmed --words "2027-01-01: that is how it should sound"
```

It cuts each name out with a little room around it and writes `yardstick.csv` in that folder. The original recordings aren't touched.

- **One folder per narrator.** The recordings of one voice are no measure for another.
- **Only the user accepts.** `confirmed` means that they judged the name itself, `accepted` that they approved the recording without mentioning the name. Keep their own words. Never file something because it measured well.
- **Three recordings at least, twelve at most.** One is not enough, because the end of a sentence or a call changes pitch and length a lot. Take them from different books and different places in the sentence.
- **Put the best example first** with `--first`. It is the one that is played for comparison, so it has to be `confirmed`.
- **The majority is no proof.** The reading that occurs most often may only stand in as the best example. Play it to the user before anything is judged against it. In our production the usual reading of one name was wrong, and the place that stood out was the right one.
- **Titles and loan words too,** not only the names of people.

**Measure a new recording against it:**

```bash
python scripts/check_names.py story.json --names names.csv --audio paragraphs/ --language en --yardstick yardstick/narrator-1 --save places.csv --listen names.wav
```

`names.wav` holds each marked place in its sentence, a short pause, and then the best example. That is what the user gets to hear, not a table. The voice rises at the beginning of a sentence and falls after "said", so compare with an example from a similar place in the sentence whenever there is one.

Recordings from other books and sentences differ more than those within one chapter. So one value alone is no mark here, two have to agree. And if the voice rises by 2 semitones or more on the right syllable, the stress can be heard, and nothing is marked. We set both rules on our own recordings: 268 places of 33 names from finished audiobooks, each measured against the other kept recordings of its name. With one value alone, 76 would have been marked. With both rules it was 8. The stress error and the rejected retake from above are still marked, the second rejected retake still isn't. Nobody outside this production has confirmed the limits.

**A mark means "play this to the user", never "record it again".** A stricter version of this measurement marked 9 of 619 places in five audiobooks that were already accepted. The user listened to all nine, and the name was wrong in none of them. In one, the best example was. So expect false alarms, and don't spend anything on a mark alone.

**What the user says goes back into the yardstick:**

- **The marked place is right:** file it with `--level confirmed`, even if it was filed as `accepted` before. From then on, a place that is no weaker than this one isn't marked any more. This rule was set with the same nine places, so it is not proven on others. The known stress error is still found.
- **The place is wrong:** record the passage again, as described below.
- **The best example is wrong:** take it out, together with every recording of that name that nobody has confirmed by itself. Then file a right one with `--first`, and play all occurrences of the name to the user again.

```bash
python scripts/keep_names.py --wrong Marek --yardstick yardstick/narrator-1
```

- With fewer than three usable recordings in the yardstick, the script says so and compares the book with itself, as above.
- If the stressed syllable of a name is usually strong for less than 40 ms, its length says nothing. The script leaves that name to the ear.
- A vowel that is a little too long is not found. Neither is a fault that the whole yardstick shares.
- Pitch belongs to the melody of the sentence. In one place that a listener confirmed as right, the voice fell by 3 semitones on the stressed syllable. So pitch is a hint at most, never a reason to call a name wrong.
- A passage full of feeling shifts the pitch. Listen before you call it a fault.

**If the user finds a name wrong, record the whole passage again,** from pause to pause, and never cut the name alone into the old sentence. We tried that, and the listener heard the cut. Name the price first, measure the retake against the yardstick, and file it once the user has accepted it.

## 6. Earlier corrections

Go through `watch` in the reading script for each new or changed paragraph and check every item. A retake silently loses what was corrected before, and the listener notices.

### The correction book

`watch` belongs to one story. What the user has taught you about words and stress holds for the next one too. So keep every correction in one book for all stories, as soon as the user has accepted it:

```bash
python scripts/corrections.py add --book corrections.csv --kind stress --written "shared *one* coat" \
  --wrong "weight on coat" --right "weight on one" --why "that there was only one is the point" \
  --words "2027-01-02: it has to be ONE coat" --fix "a sentence with the contrast before it, cut off" \
  --take takes/job-021_take-2.wav --start 3.1 --end 6.4
```

- **`--kind word`** for the pronunciation of a word. It is found everywhere, also with a short ending. **`stress`** for the weight inside a phrase: keep the phrase short, so that it is found again. **`rule`** for the whole reading, such as "the narrator stays calm".
- **`--why` is the most useful part.** A phrase hardly ever comes back word for word, its reason does.
- **Only what the user said.** Keep their own words, with the date. Don't enter what you merely suspect, and wait with the entry until they have accepted the new take.
- **`--take`** is the accepted recording of the sentence. It is played for comparison later. Names have their own yardstick, see section 5.

**Before a new story is recorded,** `corrections.py find story.json` lists the places where an entry applies, see step 4 of `audiobook-reading-direction`.

**After every recording, and before the user hears anything,** cut out the places that need an ear:

```bash
python scripts/corrections.py listen story.json --book corrections.csv --audio paragraphs/ --language en --out to-hear.wav
```

The file holds each place of a correction in its sentence, followed by the accepted recording if there is one, and each phrase that the reading notes call `unsure`. The script prints the time of every place and what to listen for. If you can't listen yourself, give the file to the user with that list, and say that nobody has heard it yet.

**No script decides whether the stress is right.** Length, level and pitch show it only in part, and a phrase can be stressed rightly in more than one way. So this only makes sure that no known place is forgotten, and that the user hears a minute instead of an hour. A place that is `not found` has to be looked for by hand.

## 7. Moving passages

Laments, pleas, prayers and words of comfort are marked under `feeling` in the reading script, with the strength the user chose. Whether such a passage moves anyone can't be measured. So check what can go wrong, and leave the rest to the ear.

- **Wording first.** A voice close to tears blurs endings and small words. Compare each of these passages with the text, also if the rest of the chapter was clean.
- **Expect hints that are intended.** In our recordings a heartrending passage was about 2 semitones higher than the calm reading, in one case more than 5. So `pitch jump` is no fault there. A moving passage may be about 1.5 dB quieter.
- **No difference at all is a finding too.** If a heartrending passage has the same pitch and sound as the sentences around it, the direction probably didn't take effect. Record it again.
- **Check the narrator.** The sentences before, between and after the words of the character have to sound as calm as the rest of the book, also where they tell of tears. If the narrator joins in the lament, record the passage again with the usual direction there.
- **Match the level** to the surroundings before the passage goes into its place.
- **Let the user compare.** If there is an earlier reading, put old and new one after the other into one file, with a few seconds of what comes before. Say that you have measured and not heard it.

## 8. By ear, or marked for the user

Scripts can't judge these. List the places with times:

- stress on the first and on the last word of paragraphs
- every phrase marked `unsure`, and every place from the correction book (section 6 puts them into one file)
- endings that stay level where they should fall
- every name, on its first appearance
- every place that the name check marked, could not measure or could not compare
- changes between speech and tag: do they sound like one breath?
- any place where two takes meet

## Report

Tell the user what was checked, how many findings remain and where they are, and what was not checked. Give times in the file they will listen to.
