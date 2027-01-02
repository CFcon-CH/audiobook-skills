# How the voice model behaves

Observed with ElevenLabs Eleven v4 in German, over several hours of finished audio with two preset voices. Test each trick with your own voice and language before relying on it. Official guidance: https://elevenlabs.io/docs/best-practices/prompting/eleven-v4

## Directions

- Put them in square brackets at the start: `[calm, warm, storytelling] It was once...`
- Words that worked for narration: calm, warm, low, soft, slow, hushed, storytelling.
- One direction per job. A direction in the middle of a text works for a single emotional line, see "Moving passages".
- `low` together with `cold, firm` made a female narrator sound male. Use normal pitch for stern characters.
- Asking for a deep voice changes little or swings between takes. Accept a hint of depth.
- Exclamation marks, `[emphasized]` and strong emotions quickly turn euphoric.

## Moving passages

From 39 laments, invocations and words of comfort in five German stories with two voices. One listener approved a sample of three passages in both strengths, then all 39. That is the judgement of one person on two voices. The numbers below are measured, not heard.

| Strength | Direction | For |
| --- | --- | --- |
| moving | `soft, slow, tender, moved, sorrowful` | Comfort, counsel |
| | `slow, tender, loving, deeply moved, warm` | Comfort, warmer |
| heartrending | `slow, heartbroken, pleading, trembling voice, close to tears` | Lament, fear of death, verse, love song |
| | `crying, heartbroken, trembling voice` | Speech under tears |
| | `slow, humble, praying, heartbroken, trembling voice, close to tears` | Prayer |

- **Change the direction inside the job**, right before the quotation mark: `[calm, warm, storytelling] She wept and called: [slow, heartbroken, pleading] "O my child!" [calm, warm, storytelling] No one answered.`
- **The narrator keeps the usual direction**, the same as in the rest of the book. We first gave the narrated sentences around a lament a sad direction (`sad`, `hushed`, `moved`). The narrator then sounded miserable, and the listener rejected it: only the words of the character may carry the feeling.
- **The effect comes from pitch and the sound of the voice, not from pace.** Against the earlier calm reading, heartrending passages were about 1.8 semitones higher (from -1.1 to +5.4), moving ones stayed at the same pitch and were 1.4 dB quieter. The length hardly changed, and the longest pauses even became shorter. So don't slow the audio down or lengthen pauses to add feeling.
- The shortest jobs had about 80 characters, the longest lasted about 65 s.
- Of 37 passages, 34 were clean in the first take, two in the second and one in the third.
- A broken voice blurs endings ("hage" instead of "habe"). Compare every passage with the text. The recogniser raises many false alarms here, so listen to what it reports.
- Commas around an old genitive to structure it gave long pauses and another meaning. The original punctuation was better. Where the model added an "um", a semicolon instead of the comma helped.

## Pauses

- The official guide says Eleven v4 does not support SSML `<break>` tags. Use punctuation and paragraphs.
- Pauses after sentences came out at about 0.45 s. For calm narration, lengthen them to about 0.8 s while editing.
- After an inserted phrase between commas there is often no pause at all. Add about 0.3 s where the sense needs it.
- A comma before an "and" that opens a new step gives a tiny pause. In one sample of 65 s, the places with a pause where the original has no mark rose from 3 to 8. The listener heard only a small difference, so use it for new recordings and leave finished ones alone.
- **Known limit: the voice sinks at commas.** A good reader keeps the voice up inside a sentence and lowers it only at the end. Five takes with two voices didn't get there, neither with directions ("keeps the voice lifted until the full stop", "suspended intonation at commas") nor with other marks. Don't spend credits on it until the model changes.

## Stress

| Problem | What helped |
| --- | --- |
| The first word is stressed ("ONE tells of...") | Record a short lead-in sentence before it and cut it off |
| The last word of an answer fades away | Include the line it answers, and end with a full stop instead of a comma |
| A line that ends with a colon rises at the end | Record it with a full stop |
| One word needs weight | Try the plain sentence with context first, then capitals (`DU`). Accents on the vowel are the strongest and often too much |
| The weight sits on the wrong word of a phrase ("born **deaf**" instead of "**born** deaf") | Put a sentence before it that names the contrast ("I only went *blind* later."), leave a pause after it and cut it off there. In one phrase, in two places of a book, this moved the weight, while capitals and `[emphasized]` didn't |
| The weight has to move to a noun later in the sentence | `[emphasized]` right before the noun worked in one sentence, recorded with the sentences around it. Shifting pitch and level in the finished take was rejected |
| Too much weight | Remove capitals and accents, and add a sentence before it |

## Names

- An acute accent moves the stress: `Harún`. It also lengthens the vowel.
- Listen for vowel length as well as stress. In one name, the final `a` at 140 ms sounded wrong and was accepted at about 75 ms.
- The stress of a name can change from sentence to sentence with the same spelling. One name was right eight times and wrong once, and a retake can repeat the fault. Compare all occurrences with `audiobook-voice-check`.
- If the accent does not move the stress in one sentence, write the stressed syllable as a word of its own, in ordinary spelling. For a two-syllable name with the stress at the end, the pattern is `ma Reck` for `Marek`. In one name on Eleven v4 this worked in a sentence where the accent, capital letters and IPA between slashes hardly helped. IPA made the syllable only partly longer.
- In the take that was accepted, a comma stood before the split name. It left a short pause that had to be trimmed. Listen for a gap inside the name too.
- This was tested on one name only. Try the accent first, because it is simpler, and keep the split form for the places where it fails.
- If two vowels at the end of a loan word run together, a diaeresis separates them. `Áloë` gave three syllables with the stress on the first. Tested on this one word.
- Double vowels (`Saliim`) sounded unnatural.
- The official guide also allows IPA between slashes, for example `/haˈruːn/`. We tried it on one name only, where it did not move the stress enough.

## Sounds, German

- `Z` after n, s or g, or at the start of a sentence, can soften to an s. Writing `tz` or `ts` (`tzog`, `Tzwölf`) brought it back. It does not suit every word: `Tzimmer` sounded like "Teezimmer".
- `wem der` merged into "wen der". Listen to every m before d.
- Check final -e and -en in old forms such as "dieses Viehes".

## Defects to expect

- Some sentences are cut off hard above about 8 kHz and sound tinny or far away. Equalising does not repair it. Record them again, with a lead-in sentence.
- Small clicks, often between "ch" and t or d.
- Added words ("um", "ja"). Always compare the wording.
- `audiobook-voice-check` finds all three.
