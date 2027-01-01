---
name: audiobook-release-check
description: Last check before an audiobook is published or handed over. Proves that no paragraph is missing, that chapter marks, tags and cover are right, that text, voice, music and cover each have an owner, a licence and a proof, and that the files meet the rules of the platform, such as ACX, Google Play Books, Spotify or Kobo, including whether an AI voice is allowed there and how it must be declared. Use it whenever someone wants to publish, upload, sell, submit or deliver an audiobook, asks "is it ready", "can I put this on Audible" or "what rights do I need", or after an upload was rejected.
---

# Checking an audiobook before release

After an upload, mistakes are public. A missing paragraph, a wrong chapter name or music without a licence is cheap to find now. This skill collects the proof. It doesn't upload anything and doesn't replace legal advice.

Loudness and damage of the finished files are measured by `check_master.py` in `audiobook-mix-and-package`. Run that first.

## 1. Describe the release

```json
{
  "title": "The Well",
  "author": "Author",
  "narrator": "Narrator",
  "language": "en",
  "ai_voice": true,
  "ai_notice": "Read by an AI voice. In the description and in the closing credits.",
  "book": "out/The Well.m4b",
  "cover": "cover.jpg",
  "credits": "Music: Composer, CC BY 4.0",
  "platforms": ["google", "kobo"],
  "chapters": [
    {"title": "Opening", "file": "out/01.mp3", "script": "ch01/story.json", "timeline": "ch01/timeline.csv"}
  ],
  "rights": [
    {"for": "text", "what": "The Well", "owner": "Author", "licence": "public domain in our countries", "proof": "rights/text.txt", "publishing": true},
    {"for": "voice", "what": "synthetic voice", "owner": "Provider", "licence": "paid plan", "proof": "https://...", "publishing": true},
    {"for": "music", "what": "Night song", "owner": "Composer", "licence": "CC BY 4.0", "proof": "https://...", "publishing": true, "credit": "Composer, CC BY 4.0"},
    {"for": "cover", "what": "cover.jpg", "owner": "Author", "licence": "own work", "proof": "rights/cover.txt", "publishing": true}
  ]
}
```

`chapters` lists every chapter in order, `file` its own sound file, if the platform wants one per chapter. `timeline` comes from `join_paragraphs.py`. Leave `platforms` empty for a private copy.

Fill in only what you know. An empty field is reported, a guessed one is not. Never invent a licence, an owner or an ISBN.

## 2. Run the check

```bash
python scripts/check_release.py release.json
```

Run it from the folder that holds the project, and call it by its full path. It needs `ffmpeg` and `ffprobe`, only reads inside that folder and changes nothing.

| Part | What is proved |
| --- | --- |
| Text complete | Every paragraph of the script is in the timeline, in the right order, and the file is not shorter than its text. |
| Chapter marks | The M4B has exactly the chapters of the list. The first begins at the start, and none lasts under two seconds. |
| Metadata | Title, author, narrator, language and the notice about an AI voice are given. The tags in the files match, and a cover is inside. |
| Rights | Text, voice, music and cover each have an owner, a licence and a proof that exists. Nothing has run out, and demanded credits are given. |
| Platform | File format, bit rate, sample rate, length, size, RMS, peak, noise and cover, and whether an AI voice is accepted. |

The timeline proves that a recording of each paragraph was put in. It doesn't prove what is said in it. That is the word check in `audiobook-voice-check`, so run it on the final voice track.

The noise value is the quietest half second of the file. Music that never rests can exceed the limit, although nothing hums.

## 3. Rights, one by one

- **Text:** An old book may be free while its translation, its notes or its edition are not. The date that counts is the death of the author and of the translator, and countries differ. Ask the user where they will publish.
- **Voice:** The plan of the provider decides whether the result may be sold. Free plans often don't allow it. A cloned voice needs the consent of that person, in writing.
- **Music and samples:** An instrument library usually allows music made with it, but not its loops on their own. Read whether audiobooks and AI-read books are named.
- **Cover:** The picture, the font, and the terms of the image generator if there was one.

`publishing` means that somebody has read in the licence that this use is allowed. Only the user can say so. Don't set it yourself.

## 4. Platforms

`references/platforms.json` holds the rules of five platforms, with the official page for each and the day on which they were looked up. They change often. Open the linked pages before every release. If something differs, follow the page, copy the file into your project, correct it there and use `--rules`. The script says when the list is older than 90 days.

**Whether an AI voice is allowed comes first**, before any decibel. On the day of the last look-up, ACX asked for human narrators unless it had authorized something else, and Voices by INaudio took AI narration only as unchanged packages of certain providers. Google Play Books, Spotify and Kobo accepted it if it was declared. Never declare an AI voice as a human one to get past a check.

Laws can ask for a notice as well, for example in the European Union. Tell the user to look up what holds where they publish.

## 5. Report

Give the user the problems first, then the list "To do by hand", because no script can hear the credits or read a cover. Say what was not checked. Whether and where to publish is the user's decision, and only they press the button.

## Done when

The script reports no problems, the points to do by hand are ticked off, and the user has listened to the start, one chapter change and the end of the very files that will be uploaded.
