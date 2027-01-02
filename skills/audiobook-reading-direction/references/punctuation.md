# Reading the punctuation

Punctuation is the author's own reading direction. It says who is speaking, where a thought ends and which words belong together. A listener sees none of it, so every mark has to become a voice, a pause or a movement in pitch.

Items marked *(tested)* come from recordings of several classic tales, in which speeches, tags and whole stories sit inside each other. The examples below are invented.

## Contents

1. Each mark and what it asks for
2. Quotation marks: who is speaking
3. Before, between and after the speech
4. Speech without a named speaker
5. Speech inside speech, stories inside stories, verse
6. Marks that are missing or wrong
7. A routine for each paragraph

## 1. Each mark and what it asks for

| Mark | What it tells the reader |
| --- | --- |
| Comma | The thought goes on. Stay level, take a very short pause. |
| Semicolon | One thought is complete, the next answers or balances it. Fall slightly, leave more room than at a comma. |
| Colon | Something follows from this: a speech, a list, a result. Keep the expectation open. |
| Full stop | The thought rests. Let the voice come down. |
| Question mark | Rise for a yes or no question. A question with who, why or where usually falls. |
| Exclamation mark | Weight, not volume. A plea, a vow and a shout all carry one. The scene decides which. |
| Dash | A break, a turn or an insertion. In older books also a change of speaker between two speeches. |
| Ellipsis | The thought is left hanging. Don't close it. |
| New paragraph | A new step: another speaker, place or time. A longer pause. |

In a sentence of several lines the commas and semicolons show its joints. Read from joint to joint, and let only the last part close. Some joints carry no mark, often before an "and" that opens a new step. They get a tiny pause too, see "Pauses" in `reading-craft.md`.

## 2. Quotation marks: who is speaking

Books use different pairs: `"..."`, `“...”`, `„...“`, `»...«` and `«...»`. The single forms mark speech inside speech. Find out which pair the book uses before you split the paragraphs.

A character's colour begins at the opening mark and ends at the closing mark. Everything outside belongs to the narrator, even two words in the middle of a speech *(tested)*:

> “I will wait,” said the ferryman, “but only until dark.”

| Part | Voice |
| --- | --- |
| “I will wait,” | ferryman |
| said the ferryman, | narrator |
| “but only until dark.” | ferryman, the same sentence going on |

If the tag ends with a comma, the speech continues. If it ends with a full stop, the second half is a new sentence of the same speaker.

## 3. Before, between and after the speech

The same words need a different join, depending on where they stand *(tested)*:

- **Before, with a colon.** *The ferryman said: “Wait until dark.”* The narrator announces. A pause may follow, and the speech starts afresh.
- **After, with a comma.** *“Wait until dark,” said the ferryman.* This is one sentence. The voice doesn't close before the tag and doesn't start again on it, even if the speech ends in `!` or `?`.
- **Between.** The tag is an aside. Afterwards the speech picks up where it stopped.

A speech and the tag after it belong in one recording. `audiobook-recording` keeps them together.

## 4. Speech without a named speaker

Two speeches side by side usually mean that the speaker has changed:

> “Is the river deep?” “Deep enough.”

The page shows that, the ear doesn't. Work out the speaker from the content: who asked, who knows the answer, who was addressed by name. Enter the name in `speaker`, note it in `watch`, and plan a short pause and a clear change of attitude.

When the speaker is named only after a long speech, the listener needs to know sooner. The attitude has to show it from the first word.

If the text really leaves it open, ask the user. Don't guess.

## 5. Speech inside speech, stories inside stories, verse

- **Speech inside speech.** *“My father always said: ‘Never pay before the far bank.’”* The ferryman quotes his father. He stays the speaker and only colours the quotation a little.
- **A story inside a story.** When a character starts to tell a story, that character becomes the narrator. Record the level in `level`. Make a clear pause when the level changes, in both directions.
- **An outer mark around a whole story.** Older books open a quotation when the tale begins and close it many pages later. Don't read the whole tale as dialogue. Treat it as narration on its own level, and only the speeches inside it as `speech`.
- **Verse inside a speech.** Give it the type `verse`. It keeps its speaker, but it is slower and follows its lines. Return to plain speech afterwards.

## 6. Marks that are missing or wrong

Digitised old books often lose marks. In two tales we compared with their e-book, closing or opening quotation marks were missing in about a dozen places, and at least one comma that a listener needs was not there *(tested)*. A missing mark gives a sentence to the wrong voice.

Signs of a missing mark:

- An opening mark is followed by another opening mark, or the count doesn't come out even.
- A colon announces a speech and no quotation mark follows.
- A tag such as "he said" stands inside the quotation.
- Somebody says "I" outside any quotation, and it isn't a narrator who says "I".

`check_reading.py` points out paragraphs whose quotation marks don't come out even. A speech that runs over several paragraphs can cause a false hint.

What to do:

1. Decide from the meaning who speaks and where the speech ends.
2. Enter that in `parts` and `speaker`. Put a missing pause into `watch`.
3. Leave the text as it is. Change a mark in it only if the user agrees, and keep a list of every change.

One comma can decide the sense: *“Listen, Anna, the baker is calling”* speaks to Anna. *“Listen, Anna the baker is calling”* makes Anna the baker.

## 7. A routine for each paragraph

1. Mark every opening and closing quotation mark and check that they pair up.
2. Name the speaker of every piece between them.
3. Assign everything outside to the narrator, including short tags.
4. Look at each join: colon before, comma after, tag between, or nothing at all.
5. Find the level: main story, inner story, speech inside speech, verse.
6. Split long sentences at their commas and semicolons, and decide where the voice comes to rest.
7. Write what the marks don't show into `watch`.
