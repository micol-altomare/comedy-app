# The bit dataset

How bits get into the catalog, how we know they're right, and how new specials get added. Bit rules are in `docs/BIT_RULES.md`. Everything runs through one tool: `python3 scripts/catalog.py`.

## Files
| File | What it holds |
|---|---|
| `data/specials/<slug>.json` | One special: facts, bits, sources and review log. **The source of truth** |
| `data/drafts/<slug>.draft.json` | The untouched machine draft, to measure how much review changed |
| `data/comedians.json` | Comedians and their Apple and YouTube IDs. `"follow": true` puts one on the watchlist |
| `data/watchlist.json` | YouTube channels that discovery reads |
| `data/inbox.json` | Specials discovery found that aren't in the catalog yet |

**Status**
- `draft`: shown in dev only.
- `published`: has passed the publish gate below. The only status production shows.

**What each part records**
- **Each special** lists its `sources`.
- **Each bit** keeps `evidence`: the start time every source found for it, for example `{"album": 1455, "subtitles": 1492}`.
- **Never stored:** transcripts, subtitle text, audio or video. Subtitles are read in memory, turned into facts and thrown away.

## Where bits come from
`catalog.py add` tries each source it can reach. The best one becomes the skeleton, and the others become evidence for each bit.

| Source | Gives | Coverage | Needs |
|---|---|---|---|
| **YouTube chapters / fan timestamp comments** | Exact times and titles for YouTube specials | Good for YouTube | `YOUTUBE_API_KEY` |
| **Subtitles, split into bits by a local LLM** | Exact times on the streaming version | Likely good for Netflix, Max and Prime (not yet tested) | OpenSubtitles keys + Ollama |
| **Comedy album track list** | The comedian's own titles and boundaries; "about" times | Partial (3 of 10 big names) | Nothing |
| **Your watch notes, tidied by the LLM** | Everything, slowly | 100% | `--notes notes.txt` |
| **Official YouTube clips** | The "watch this bit" link | Good for Netflix | `YOUTUBE_API_KEY` |

## Is it correct? Four checks
1. **Rules** (`catalog.py validate`). Catches:
   - times that go backwards or past the end
   - quote marks in descriptions
   - missing fields
   - odd bit counts or lengths
2. **Two sources agree.** Each bit's evidence is compared across sources after removing the constant offset between them (walk-on music, album vs video). Within 15s, the bit is corroborated. Further apart, it gets a warning.
3. **Spot check** (`catalog.py check <slug>`). You find 3 bits in the video, doubtful ones first, and type their real start times.
   - **Pass:** within 15s for exact times, 60s for "about" times.
   - **Stale checks:** a check stops counting if that bit's time or title changes.
   - **One failed check blocks publishing.** If every time is off by the same amount, `catalog.py shift <slug> <seconds>` moves them all.
4. **Splitter eval** (`evals/eval_bit_splits.py`). The LLM splits each special that has an album from its subtitles, without seeing the album, and is scored against the comedian's tracks.
   - **Pass bar: F1 ≥ 0.70.** If it passes, specials with no album can rely on the LLM plus a spot check.
   - **Run it per model** to compare them, for example `LLM_MODEL=gpt-oss:20b`.

**Publish gate** (`catalog.py publish <slug> --minutes N`): no rule errors, every bit described, 3 spot checks passed and none failed. It also logs the hands-on minutes and what review changed compared with the draft.

## Adding a new special
1. **Discover.** `catalog.py discover` checks four places and adds new finds to the inbox, with followed comedians marked ★:
   - Netflix Is A Joke clips, which are tagged `#Comedian #Special` around a release
   - full uploads on specials channels
   - new and upcoming albums from followed comedians
   - TMDB, if you have a key

   Run it weekly. Without a YouTube key, it only sees each channel's latest 15 videos.
2. **Add.** `catalog.py add "Comedian" "Title" [--platform Netflix --year 2026 --youtube ID --notes FILE]`.
3. **Review.** Edit the JSON: fix the bits, write descriptions and keywords, and fill in `watchUrl`. Repeat `catalog.py validate <slug>` until it shows no errors.
4. **Check and publish.** `catalog.py check <slug>`, then `catalog.py publish <slug> --minutes N`.

Other commands:
- `catalog.py status` gives an overview.
- `catalog.py diff <slug>` shows what review changed.
- `catalog.py comedian "Name" --follow [--youtube @handle]` adds a comedian to the watchlist.
- `python3 scripts/test_catalog.py` tests the checks themselves.

## Open question: do subtitles cover streaming specials?
Round 1 (Nov 22) tested 10 specials. Albums gave a full bit list for 2 of them: *Baby J* (13 bits) and *Wake Up* (20 bits). The other cells need the OpenSubtitles key:

| Special | Platform | Album |
|---|---|---|
| John Mulaney: Baby J (2023) | Netflix | ✅ |
| Taylor Tomlinson: Prodigal Daughter (2026) | Netflix | ✗ |
| Ali Wong: Single Lady (2024) | Netflix | ✗ |
| Your Friend, Nate Bargatze (2024) | Netflix | ✗ |
| Mary Beth Barone: Galaxy Brain | Netflix | ✗ |
| Robby Hoffman: Wake Up (2025) | Netflix or YouTube (sources disagree) | ✅ |
| Mark Normand: Out to Lunch (2020) | YouTube `tDolNU89SXI` | ✗ |
| David Cross: The End of the Beginning of the End (2026) | YouTube | ✗ |
| Jerrod Carmichael: Don't Be Gay (2025) | HBO Max | ✗ |
| Atsuko Okatsuka: Father (2025) | Hulu | ✗ |

**To answer it**, run this check for each of the 8 streaming specials, then try the YouTube ones:
```bash
python3 scripts/subtitle_bits.py --check "Ali Wong" "Single Lady"
python3 scripts/youtube_bits.py bits tDolNU89SXI
```

**Decision rule**
- **Subtitles exist for 6 or more of the 8:** the plan works. Launch with album, then subtitles, then the LLM.
- **Fewer than 6:** launch with album and YouTube specials, use watch notes for a few big ones, and build the in-app "mark a bit" button sooner.
