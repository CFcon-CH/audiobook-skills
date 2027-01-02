# Reading craft

What makes a reading sound like a person telling a story. Items marked *(tested)* come from listener corrections during the production of several hours of German audiobook with one listener. The rest comes from the sources at the end. Treat all numbers as starting values.

## Contents

1. Calm is the base
2. Sentence melody
3. Pauses
4. Stress
5. Tension
6. Characters and levels
7. Starting values
8. Sources

## 1. Calm is the base

- Tension and feeling appear only where the story causes them. Afterwards the voice returns to calm. *(tested)*
- Where the story does cause them, calm is not enough. A lament, a plea or an "O light of my eyes" has to reach the listener. Our listener missed exactly that in readings that were calm throughout. *(tested)*
- Calm does not mean uniform. Vary pitch, pace and volume slightly from sentence to sentence. A narrow pitch range on its own was heard as monotone. *(tested)*
- Understate. A cruel order given casually is colder than one that is shouted.
- The milder version of an effect usually wins. Test listeners in [1] preferred values near the lower end, and our listener did too.

## 2. Sentence melody

| Sentence | Voice at the end |
| --- | --- |
| Statement | falls clearly |
| Question with a question word (who, why) | usually falls after the stressed word |
| Yes or no question | rises |
| Comma inside a sentence | stays level or rises a little |
| Semicolon | falls slightly, with a longer pause than a comma |
| Colon before speech | stays open, short pause |

This table fits German and largely English. Check it for other languages. It says how the sentence should sound. A voice model may still lower the voice at a comma, see "Pauses" in `model-behaviour.md` of `audiobook-recording`.

The meaning can override the table. An answer that settles a matter must land on its last word, even in the middle of a dialogue. *(tested)*

## 3. Pauses

`punctuation.md` covers each mark in detail, including who speaks.

- Every punctuation mark should be audible. Listeners described readings without this as "glued together". *(tested)*
- A pause separates units of meaning and never splits a word group.
- **Read a long sentence in steps.** Where a new step of the action or the thought begins, a tiny pause of about 0.2 s helps the listener to follow, even without a mark in the text. Most often that is before an "and": *She took the lamp from the wall | and went down to the river | and called his name.* Not before every "and": *bread and salt* and *she sat and waited* stay together. *(measured on a narrator who reads long sentences clearly)*
- **Keep the pauses after sentences even,** mostly 0.6 to 1.0 s. If one sentence runs straight on and the next is followed by a long gap, the reading sounds restless. Longer pauses keep their effect at turning points.
- Pauses after a full sentence let it sink in. Do not scatter them inside short pieces.
- Put a longer pause before a revelation, at a change of level, and around an unannounced speaker.
- Some older texts leave out commas that a listener needs. Mark those places as a pause in `watch` rather than changing the text.

## 4. Stress

- One idea per sentence, one carrier word at most. Many sentences need none.
- Lift the word slightly. Let the whole sentence carry and the last word fade out calmly. Strong stress was heard as euphoric or artificial. *(tested)*
- New information and contrast are stressed. Function words at the start of a sentence ("One tells...", "In order to...") are not. Voice models tend to stress the first word, so note it in `watch`. *(tested)*
- A number that means something is stressed, an article is not: they shared *one* coat. Before a word that everyone knows by now, the weight moves to what is said about it: she was *born* deaf. *(tested)*
- Fixed phrases have fixed stress. "One well after the *other*" is one unit, and a wrong stress there is noticed at once. *(tested)*
- Never stretch words afterwards in an audio editor. It was heard as distortion. *(tested)*

## 5. Tension

- **Sudden turn:** pitch and volume go up briefly, then return at once.
- **Slow build:** rise gradually, then about one second of silence before the resolution.
- **Quiet dread:** slower, softer, factual. This works best for death, threat and magic.
- **Steps of three** (three attempts, three gates): keep the volume the same and change the attitude, for example hopeful, tired, resigned.
- Two people standing close together speak quietly, even in an argument. *(tested)*

## 6. Characters and levels

- One narrator hints at characters through attitude and colour. Keep pitch differences small, about one semitone. Shifting the pitch artificially was rejected as too extreme. *(tested)*
- Colour applies only inside the quotation marks. Narration in between returns to the narrator. *(tested)*
- A tag **after** speech ("...", he cried) belongs to the same sentence. It joins with a comma, without a closing fall before it and without a fresh start. A tag **before** speech ("He said:") may be followed by a pause and a new start. *(tested)*
- For a story within a story, give the inner teller a slightly plainer tone and mark the change with a clear pause.
- No imitated accents unless the user asks for them.

## 7. Starting values

For a calm narrator. The third column shows averages from [1].

| Measure | Calm narrator, our target | Storytellers in [1] |
| --- | --- | --- |
| Words per minute, pauses included | 120 to 145 | not given |
| Pause between sentences | mostly 0.6 to 1.0 s, even | 1.3 s (newsreaders 0.5 s) |
| Pause at a semicolon | about 0.6 s | not given |
| Pause inside a sentence | 0.25 to 0.4 s | 0.4 s |
| Tiny pause at a new step, without a mark | about 0.2 s | not given |
| Pause at turning points | 1.5 to 2.5 s, rarely | 1.04 s before a revelation |
| Pitch range, 10th to 90th percentile | 5.5 to 7 semitones | not given |
| Pause between paragraphs | about 1.8 s | not given |

The target values were derived by measuring one professional narrator and then adjusted by ear. They are not a standard.

## 8. Sources

[1] M. Theune, K. Meijs, D. Heylen, R. Ordelman, "Generating Expressive Speech for Storytelling Applications", IEEE Transactions on Audio, Speech, and Language Processing 14(4), 2006. The authors call their values preliminary. https://foreman.virt.dacs.utwente.nl/~theune/PUBS/Generating_Expressive_Speech_IEEE2006.pdf
