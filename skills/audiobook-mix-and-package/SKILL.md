---
name: audiobook-mix-and-package
description: Puts music under an approved narration without covering the voice, masters it to an even loudness and packages it as MP3 or as an M4B audiobook with chapters and cover for Apple Books and other players. Use it when someone wants background music for an audiobook, bedtime story or narrated podcast, says the music is too loud or distracting, asks how loud narration should be, or wants an M4B, chapter marks or cover art in an audio file.
---

# Mixing and packaging an audiobook

Start only when the user has approved the voice on its own. Every later change to the voice means a new mix, a new master and new files.

## Music under a voice

The values were settled by ear on several finished stories with one listener. They are a good first proposal, not a rule.

- **Level:** about 15 to 18 dB below the voice. Let it rise a little in long pauses. When in doubt, go quieter.
- **Bed:** one long low note, held without chord changes, gives calm and never competes with the sentence melody. Low, but not so low that it rumbles.
- **Melody:** single phrases in the gaps, with one instrument at a time. Avoid layered flutes or strings in the voice's range.
- **Rhythm:** only where the scene calls for it, quiet, and without fills.
- **Variation:** give each part of the story its own piece in the same style. A figure or place may have a motif that returns. Otherwise don't repeat a melody.
- **Intro:** let it build in steps (rhythm, then melody, then bed) and thin out before the first word.
- **Tuning:** check sampled low plucked notes for pitch. Some libraries drift, and alone over a held note it is obvious.
- **Sound effects:** ask first. Ambient noise can disturb a pure reading.
- **Rights:** use your own instruments, licensed loops or music that you may use. A reference track shows a mood, so never copy its audio.

For oriental music, `oriental-music` adds rhythms, maqam and instruments. The values here still decide what goes under the voice.

Make a sample of about a minute that contains the start of the story and one change of mood. Have it approved before scoring the whole story.

## Mix and master

1. Lay the voice on one track from 0:00 and keep it untouched. Export every stem in full length from 0:00, so that parts can be swapped later.
2. Balance the music against the voice while it speaks, not in the pauses.
3. Master the finished mix. -18 LUFS integrated worked well for calm stories at home. Audiobook platforms have their own rules, so look up the current ones before you submit anywhere.
4. Keep peaks at or below -1.5 dBFS. Measure with `ffmpeg -i mix.wav -af ebur128=peak=true -f null -`.
5. Listen to the start, one dialogue, the loudest scene and the end. Then run the voice check once more on the voice track that went into the mix.

## Package as M4B

Write a chapter list, with times in the finished file:

```csv
start_s;title
0;Opening
312.4;The well
```

The timeline from `audiobook-recording` gives the paragraph starts. Add the length of the music intro and any gaps you inserted. Place each chapter mark about 0.6 s before its first word.

```bash
python scripts/make_m4b.py master.wav --chapters chapters.csv --title "The Well" --author "Author" --narrator "Narrator" --cover cover.jpg --out "The Well.m4b"
```

Run the scripts from the folder that holds the project, and call them by their full path. They only read and write inside that folder, so that a wrong path or paragraph id can't touch anything else.

It needs `ffmpeg` and `ffprobe`. The script leaves the level alone and checks afterwards that length and chapters are right. Use a square JPEG as the cover.

For players that don't know M4B, also make an MP3:

```bash
ffmpeg -i master.wav -i cover.jpg -map 0:a -map 1:v -c:a libmp3lame -b:a 192k -c:v copy -id3v2_version 3 -disposition:v attached_pic -metadata title="The Well" "The Well.mp3"
```

## Measure the finished files

Encoding to AAC or MP3 changes the peaks a little. A master that was fine as WAV can end up too high, so measure what the listener gets:

```bash
python scripts/check_master.py "The Well.m4b" "The Well.mp3" --master master.wav
```

It reads every file to the end and reports loudness, true peak, length and chapters. The defaults are -18 LUFS, give or take 1 LU, and a true peak of at most -1 dBTP. Set `--target` and `--max-peak` to the rules of the platform. It changes nothing. If the peak is too high, lower the limiter ceiling in the master by the difference, export again and package again. Don't turn down the finished file.

Before you publish or hand over, `audiobook-release-check` proves that nothing is missing and looks at rights and platform rules.

Say honestly that the voice is AI-generated when the audiobook is shared. Many platforms require it.

## Delivery

Put only finished, mastered files in the user's delivery folder. Samples, comparisons and unmastered versions stay in the working folder. Whenever the master changes, make every packaged file again.
