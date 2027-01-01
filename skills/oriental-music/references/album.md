# Albums, openings and mastering

Marks: [M] measured, [W] working rule. Everything here comes from one seamless album of ten pieces. See `SKILL.md`.

## A seamless album [W]

- Begin with a story. Each piece is a place. One main melody sounds at the very beginning and at the end, and only as a short echo in between.
- Each place can be recognised within the first ten seconds: its own lead instrument, its own drums and rhythm, its own maqam, its own room and its own plan. Neighbouring pieces share at most one melody instrument.
- Go through the whole sample library before you compose, and write down which instruments play in which piece. Do the same for the rhythms. Calm pieces stay calm.
- **From fast to slow:** never slow down under running drums and never lay two tempos over each other. It sounds as if the music trips over itself. Instead, one shared stroke on the downbeat, then the drums are silent. A drone and a free solo carry across for 8 to 15 seconds, and the new pulse starts afresh.
- **From slow to fast:** one drum alone counts in.
- The sound never breaks off. Cut into tracks only at the very end, sample by sample, and even out the loudness across the whole album.

## Opening and sounds of nature [W]

- Ask first whether sounds of nature are wanted at all.
- Begin gently but full: first nature, then a warm held note, then a free solo instrument. The drums open only after 45 to 60 seconds.
- Use real recordings. Check the licence and note the source. Playable sounds with names from nature are mostly synthetic pads.
- Use them sparingly, in transitions and calm parts. Fade them out under the full groove, and avoid audible loops.
- At about 9 to 14 dB below the solo instrument, nature stays audible. Check in the finished album that it isn't covered.

## Mastering and cutting [M]

These points were measured on that album. The listener had not yet judged the master when this was written.

- Use one gentle setting for the whole album, or the level jumps at the cuts. A low cut at 25 Hz, light compression and a limiter gave -14 LUFS with a peak of -1.1 dBTP. The calm pieces stayed about 2 to 3 dB quieter, as intended.
- Low drum strokes trigger the limiter most, above all in a dabke with davul. Measure the limiting for each piece.
- Master the whole album first, then cut it into tracks. Check that the tracks, put back together, give exactly the master.
- WAV, FLAC and ALAC join without a gap. For MP3, keep the LAME header with delay and padding. Some players still make a small pause.
- Encoding to MP3 raised the peak by 0.4 to 0.9 dB. Measure again afterwards. `check_master.py` in `audiobook-mix-and-package` does that, with `--target -14`.
