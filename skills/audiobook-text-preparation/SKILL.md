---
name: audiobook-text-preparation
description: Turns a raw book file into clean text that can be read aloud, before anyone works on the reading. Removes page numbers, running heads and line-end hyphens from PDF and scan text, takes footnotes out of EPUBs, finds the chapters, and lists every number, abbreviation, Roman numeral and symbol so that its spoken form is decided once. Use it when someone wants to make an audiobook from a PDF, EPUB, scan or text file, when a narration reads out page numbers, footnotes or web addresses, breaks off in the middle of sentences, or says "1832", "Dr.", "Louis XIV" or "5 %" wrongly.
---

# Preparing the text of a book

A voice reads everything it is given: page numbers, footnotes, the title at the top of every page. This skill removes what doesn't belong to the story and decides how the difficult places are spoken. It never changes the author's words.

If the user already has clean text without numbers or abbreviations, skip this and go on with `audiobook-reading-direction`.

## Workflow

### 1. Get the raw text

Keep the original file untouched and work on a copy. Ask whether the user may record and share this text.

- **EPUB:** the script reads it directly. Prefer it over a PDF of the same book.
- **PDF with text:** `pdftotext -layout book.pdf book.txt`
- **Scanned pages:** they need text recognition (OCR) first. Then expect misread letters and check them in step 3.
- **Text file:** if the umlauts or accents look broken, pass the right `--encoding`, for example `cp1252`.

### 2. Clean it

```bash
python scripts/clean_text.py book.epub --out book-clean.txt --report book-report.md
```

Run the scripts from the folder that holds the project, and call them by their full path. They only read and write inside that folder, so that a wrong path or paragraph id can't touch anything else.

The script

- drops page numbers and running heads, but only at the top or bottom of a page
- takes marked footnotes out of an EPUB
- cuts the notices around a Project Gutenberg text
- joins lines into paragraphs, also across a page break, and asks about the doubtful ones
- joins words that were hyphenated at a line end, and keeps hyphens that belong to the word
- keeps the line breaks of verse, if its lines are short and begin with a capital
- finds chapter headings and points out gaps in their numbering

Before it writes anything, it compares the letters of the result with the source. Whatever was taken out is listed in the report.

### 3. Read the report

Go through it with the text beside you:

- **To decide:** a gap in the chapter numbers usually means a heading was lost or misread. Lines that hold only a number may be page numbers the script did not dare to remove.
- **Taken out:** is there a sentence among the running heads? Does a footnote tell something the listener needs? Then ask the user.
- **Joined words:** look for joins that make no word.
- **Start and end:** decide with the user where the audiobook begins and ends. Title page, contents, adverts and imprint are normally left out. A preface is the user's choice. Then run the script again with `--from` and `--to` and the paragraph numbers from the report.

For scanned text, also look for typical misreadings: `0` for `O`, `1` or `l` for `I`, `rn` for `m`, and `11.` for `II.`. Correct them only if the original page or the sense leaves no doubt, and keep a list. If a sentence stays unclear, ask.

### 4. Decide how numbers and abbreviations are spoken

```bash
python scripts/find_readings.py book-clean.txt --out readings.csv
```

It lists every number, abbreviation, Roman numeral, symbol and web address once, with an example:

```csv
written;spoken;note
Dr.;Doctor;abbreviation, 4x: and Dr. Hale came in
1832;eighteen thirty-two;number, 1x: in the spring of 1832 the
XIV;the Fourteenth;Roman numeral or capitals, 1x: under Louis XIV the
```

Fill in `spoken` from the context, not from the sign alone:

- Is it a year, an amount, a time or a house number? Each is read differently.
- In languages with cases, the ending depends on the sentence. In German, "am 3. Mai" and "der 3. Mai" need different forms.
- If the same sign is read in two ways, put more of the sentence into `written`, for example `on 3 May;on the third of May`. The longest entry wins.
- `St.` can be Saint or Street. Look at each place when the count is above one.
- Leave `spoken` empty where the model reads it correctly as it stands. Try that in the sample.

Rows that you filled in are kept when you run the script again. Show the user the doubtful ones.

The text itself stays as the author wrote it. `audiobook-recording` puts the spoken form in only for the model, when its `build_jobs.py` gets both lists: `--names names.csv readings.csv`.

## What the scripts can't do

- They don't recognise text in pictures and don't correct spelling.
- Footnotes in a PDF, tables, captions and text in two columns look like normal lines. Look for them by eye.
- An EPUB without marked footnotes keeps them in the text.
- A running head has to appear on at least three pages to be recognised.

## Next step

`audiobook-reading-direction` reads the clean text as a story. Give it `book-clean.txt` as the source.
