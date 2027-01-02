---
name: audiobook-production-manager
description: Runs an audiobook production over many chapters, sessions and agents without losing track. Keeps a logbook of chapters, takes, approvals in the user's own words, price limits, open points and decisions, works out the next step, and lets another agent go on exactly where the last one stopped. Use it whenever an audiobook has more than one chapter or will take more than one session, when someone asks where the production stands, what is approved, what it has cost or what comes next, when work is handed to another agent or resumed after a break, and before anything is recorded, approved, mixed or delivered in a running production.
---

# Managing an audiobook production

An audiobook takes weeks. Sessions end, agents change, and what was only said in a chat is gone. Then a rejected take slips into the mix, or a chapter is recorded and paid for twice. This skill keeps the facts in one file, so that anyone can go on from there.

It manages the work of the other skills and does none of it. Reading, recording, checking, mixing and packaging stay where they are.

## Begin every session like this

```bash
python scripts/production.py status
python scripts/production.py check
```

`status` shows every chapter, the next step, the open points, and which file counts for which part. `check` compares every file with its entry. Trust these two more than your memory, a summary or a file name such as `final_v3`. Settle what `check` reports before you go on. Before a new story or chapter, also read the correction book that `audiobook-voice-check` keeps for all stories (section 6 there).

If there is a production but no logbook yet, set one up from what you can prove: files that exist and approvals you can quote. Ask the user about the rest. Don't guess an approval.

Run the script from the folder that holds the project, and call it by its full path. It only reads and writes inside that folder.

## The logbook

`production.jsonl` holds one entry per line and only grows. Nothing is changed or deleted later, so you can always see what was decided, when, and in whose words. If a session breaks off in the middle of an entry, only that one line is lost, and `check` names it.

Write each entry when it happens, not at the end of the session.

| What happened | Command |
| --- | --- |
| A chapter begins | `chapter ch01 ch01/story.json --title "The Well"` |
| The user approved a price | `order ch01 ch01/jobs.json --limit 60 --words "yes, go ahead"` |
| A job was recorded | `take ch01/job-3 ch01/takes/job-003_take-1.wav --cost 4.2` |
| A paragraph was cut and joined | `take ch01/12 ch01/paragraphs/12_v1.wav` |
| The joined voice, the mix, the master or the package is done | `take ch01/voice ch01/voice_v1.wav`, and the same with `ch01/mix`, `ch01/master`, `ch01/package` |
| The user accepted something | `approve ch01/12 --words "much better"` |
| The user accepted the whole voice | `approve ch01/all --words "..."`, then the same for `ch01/voice` |
| The user rejected something | `reject ch01/12 --words "the name is wrong"` |
| Something is still open | `note ch01/12 "second sentence sounds tinny"`, with `--waits` if only the user can settle it |
| It was settled | `close 4 "recorded again, take 2"` |
| A rule for the whole book | `decide "No music under the letters" --words "leave the letters alone"` |

## Rules

**Approval comes from the user, in their words.** `--words` is a quotation, not a summary. If "ok" could mean two things, ask, or write down with `--meaning` how you understood it. An approval of a sample is not an approval of the rest, and an approval of the voice is not one of the mix. Your own checks are no approval.

**No order without a limit.** `order` refuses a job file that costs more than the user allowed. When the takes together cost more than the limit, the script warns. Stop then and ask.

**Every take keeps its own file.** The logbook remembers the content of each file. If a new take was saved over an old one, it is refused. Give each take its number in the name.

**The text decides what is valid.** If a paragraph changes after its approval, the approval no longer counts and the paragraph is open again. The same goes for everything made from it: when a sentence is replaced, voice, mix, master and package show as `outdated` until they are made again.

**An approved job take is written into the job file**, into `take`. `build_jobs.py` in `audiobook-recording` then knows which takes can be used again.

## Hand over

```bash
python scripts/production.py status --out HANDOVER.md
```

`HANDOVER.md` is a picture of the moment for people who don't want to read the logbook. It is written anew each time, so don't edit it. What belongs in it but is missing is a `note` or a `decide`.

Before you stop, ask yourself what the next agent would have to ask the user again: a taste ("the drums stay quiet"), a promise, a workaround for a name, the reason for a strange choice. Write that down too. Then the next one reads `status`, runs `check` and does the first open step.

## What belongs where

| Question | Place |
| --- | --- |
| What counts, what is open, what was it allowed to cost? | the logbook |
| How is this paragraph read, and what went wrong before? | `reading` and `watch` in the reading script |
| How is this name spoken? | the names list |
| With which voice and settings? | the config of `audiobook-recording` |
| Does volume 4 still sound like volume 1? | `audiobook-continuity-check` |
| Is everything ready to publish? | `audiobook-release-check` |
