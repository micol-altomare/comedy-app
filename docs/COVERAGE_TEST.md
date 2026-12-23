# Bit-sourcing coverage test: round 1

*Nov 22, 2026. Part of milestone 1 in `BUILD_PLAN.md`. Method in `docs/BIT_SOURCING.md`.*

## Result so far
- **No verdict yet.** The two sources that matter most, subtitles and YouTube, need free API keys. Without keys, albums gave a full bit list automatically for **2 of 10** specials. The pass bar is 7 of 10.
- **Subtitles decide this.** Netflix ships English subtitles for its specials, so the open question is only whether OpenSubtitles has them. One command answers it: see "Next" below.
- **Transcripts are mostly for older specials.** Scraps From The Loft has older specials from these comedians (Ali Wong's *Baby Cobra* and *Don Wong*, Mulaney's earlier hours). None of the 2023–26 specials I checked were there.
- **Album times can match the video closely.** *Baby J*'s album runs 79 minutes and the special runs 80. Mulaney has also said that he planned the album's tracks around what people remember as one stretch of material. That means tracks really are bits.

## Coverage matrix
✅ found · ✗ not found · 🔑 needs an API key to check · – doesn't apply

| # | Special | Platform | Album | Transcript | Full video on YouTube | Subtitles | Official clips |
|---|---|---|---|---|---|---|---|
| 1 | John Mulaney: Baby J (2023) | Netflix | ✅ 13 bits | ✗ | – | 🔑 | 🔑 |
| 2 | Taylor Tomlinson: Prodigal Daughter (2026) | Netflix | ✗ | ✗ | – | 🔑 | 🔑 |
| 3 | Ali Wong: Single Lady (2024) | Netflix | ✗ | ✗ | – | 🔑 | 🔑 |
| 4 | Your Friend, Nate Bargatze (2024) | Netflix | ✗ | not checked | – | 🔑 | 🔑 |
| 5 | Mary Beth Barone: Galaxy Brain | Netflix | ✗ in Apple's catalog, though an album was announced | not checked | – | 🔑 | 🔑 |
| 6 | Robby Hoffman: Wake Up (2025) | Sources disagree: Netflix or Joe List's YouTube | ✅ 20 bits | not checked | maybe | 🔑 | 🔑 |
| 7 | Mark Normand: Out to Lunch (2020) | YouTube | ✗ | ✗ | ✅ `tDolNU89SXI` | 🔑 | – |
| 8 | David Cross: The End of the Beginning of the End (2026) | YouTube | ✗ | not checked | ✅ | 🔑 | – |
| 9 | Jerrod Carmichael: Don't Be Gay (2025) | HBO Max | ✗ | ✗ | – | 🔑 | 🔑 |
| 10 | Atsuko Okatsuka: Father (2025) | Hulu | ✗ | not checked | – | 🔑 | 🔑 |

**Automatic so far:** 2/10 from albums. **Could be automatic once there are keys:** up to 10/10 if subtitles exist, plus 7 and 8 from YouTube chapters or comments.

## Also found
- **clip.cafe** hosts short clips of streaming specials (for example *Single Lady*) with timed text.
  - It's a possible way to check a bit's start time.
  - It's the same grey area as transcripts, so use it as a reference only.

## Next: about 15 minutes of setup, then one loop
1. Get the keys. Put them in `.env.local` and run `set -a; source .env.local; set +a` before the scripts.
   - `YOUTUBE_API_KEY`: free from the Google Cloud console. Enable YouTube Data API v3, then create an API key.
   - `OPENSUBTITLES_API_KEY`, `OPENSUBTITLES_USERNAME` and `OPENSUBTITLES_PASSWORD`: free account, then go to API consumers.
   - The LLM for step 3 is free and runs locally: install Ollama (ollama.com), then `ollama pull qwen3:30b` (about 19 GB). No key needed.
2. Fill in the 🔑 cells:
   ```bash
   while IFS='|' read -r a t; do python3 scripts/subtitle_bits.py --check "$a" "$t"; done <<'EOF'
   John Mulaney|Baby J
   Taylor Tomlinson|Prodigal Daughter
   Ali Wong|Single Lady
   Nate Bargatze|Your Friend
   Mary Beth Barone|Galaxy Brain
   Robby Hoffman|Wake Up
   Jerrod Carmichael|Don't Be Gay
   Atsuko Okatsuka|Father
   EOF
   python3 scripts/youtube_bits.py bits tDolNU89SXI
   python3 scripts/youtube_bits.py clips "Taylor Tomlinson" "Prodigal Daughter"
   ```
3. Rebuild the album specials with subtitles, then grade the LLM against the comedians' own tracks:
   ```bash
   python3 scripts/catalog.py add "John Mulaney" "Baby J" --platform Netflix --runtime 80 --force
   python3 evals/eval_bit_splits.py      # the LLM splits blind; pass bar is F1 ≥ 0.70
   python3 scripts/catalog.py check john-mulaney-baby-j
   ```
   *Baby J* and *Wake Up* are already in the catalog as album drafts (see `docs/DATASET.md`).
4. Time yourself while you write descriptions and fix a draft. That's the "minutes per special" number.

## Decision rule
- **Subtitles found for 6 or more of the 8 streaming specials:** the plan works. Build the admin editor around album, then subtitles, then the LLM.
- **Fewer than 6:** launch with the specials that have albums or YouTube versions, add watch notes for a few big ones, and pull the in-app "mark a bit" button forward.
