# Bit rules

Everyone who adds or edits bits follows these so graphs are comparable across specials.

## What counts as one bit
- One premise or topic = one bit. If the comedian moves to a new subject, it's a new bit.
- A long story with several jokes is still one bit.
- Short crowd work counts as a bit only if it lasts over a minute.
- A callback belongs to the bit it calls back to. The closer is the exception: it can be its own bit.
- Aim for 8–20 bits in an hour-long special.

## Titles
2–5 words, plain, no punchline. "Group chat with parents", not "Mom discovers caps lock".

## Descriptions
- 1–2 sentences, in our own words, describing the premise.
- Never the punchline, never a quote, never a transcript.
- Write it so a fan who half-remembers the bit would recognize it.

## Times
Start time only: a bit ends where the next one starts. Mark it `exact` (from YouTube or subtitles), `approx` (album or watch notes) or `none` (unknown, so startSec is empty).

A listed time counts as right if it's within 15 seconds (`exact`) or 60 seconds (`approx`) of where the bit starts in the video. Spot checks use those limits.

## Before publishing
`python3 scripts/catalog.py validate <slug>` shows no errors, and `catalog.py check <slug>` has 3 passing spot checks. `catalog.py publish` enforces both. See `docs/DATASET.md`.

## Links
Add every place to watch or listen to the bit: official clip, album track, or the special at the start time. The app picks the best one.

## Keywords
3–6 lowercase words a fan might search for: topics, names, objects, places ("parents", "airports", "crocodiles"). Never quotes.
