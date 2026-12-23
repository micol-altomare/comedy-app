# How to get bits: sourcing plan

*Research and tests, Nov 22, 2026. Not legal advice.*

## Bottom line
- **No single source covers every special.** Instead, run a "waterfall" per special: try the cleanest, cheapest source first and fall back to the next one. A person checks the result at the end.
- **The best source is comedy albums.** Many specials come out as audio albums where each track is a bit, titled by the comedian. Apple's free catalog API gives the titles and lengths in seconds. I tested it: *Baby J* gives 13 bits and Robby Hoffman's *Wake Up* gives 20. The catch is coverage: only about 3 of the 10 big-name comedians I checked had albums.
- **For Netflix specials, use subtitles to get exact times.** Subtitle files carry the full text with timestamps that match the streaming version. An LLM splits that into bits. Use the text only during processing and never store it.
- **For YouTube specials, YouTube supplies most of the data:**
  - chapters in the description
  - timestamp comments from fans
  - the "Most replayed" graph, which is a free crowd-sourced "best bits" signal
- **Your clip idea is a big one, but as the "watch" button, not the data source.** Netflix can't link to a timestamp, but Netflix's own YouTube channel posts official clips of single bits. A bit page can embed the official clip: legal, free, and you can watch the bit immediately.
- **You don't need transcripts.** You need bit boundaries, titles, times and an own-words description. Transcripts are useful during processing, then thrown away.

## A bit record is three separate problems
1. **Boundaries and order:** where each bit starts and ends.
2. **Titles:** what each bit is called.
3. **Times on the version people watch:** Netflix, YouTube and album timings differ.

Each source solves a different mix of these, which is why combining them works.

## Sources compared

| Source | Gives you | Coverage | Risk | Cost | Verdict |
|---|---|---|---|---|---|
| **Comedy albums** (iTunes Search API, MusicBrainz) | Boundaries and titles chosen by the comedian; album times | Partial: tested 3 of 10 big names. Strong for 800 Pound Gorilla, Comedy Dynamics and some Netflix releases | 🟢 Facts only | Free, no key | **Use first.** Script: `scripts/fetch_album_bits.py` |
| **YouTube chapters and timestamp comments** (YouTube Data API) | Boundaries, titles and exact times for YouTube specials | Good for YouTube, the biggest platform for new specials | 🟢 Official API | Free, 10k units/day | **Use first for YouTube specials** |
| **Official YouTube clips** (Netflix Is A Joke, Comedy Central Stand-Up, 800 Pound Gorilla, comedian channels) | One bit per clip, an official title, and an embeddable player | Good for Netflix, partial elsewhere | 🟢 Embedding is allowed | Free | **Use as the watch link** and to confirm titles |
| **Subtitles** (OpenSubtitles API) | Full text with exact timestamps matching the streaming version | Likely good for Netflix, Max and Prime. Test this | 🟡 Copyrighted text: use while processing, store only facts | Free tier, small daily limit | **Main machine route for streaming specials** |
| **"Most replayed" graph** (scraped from the YouTube page) | Where viewers rewatch, a crowd "best bits" signal | YouTube videos with enough views | 🟡 Not in the official API, so it's scraping | Free or about $5 per 1k | **Use to seed graphs** for YouTube specials |
| **Scraps From The Loft transcripts** | Full text, no times | Partial, mostly big names | 🟡 Third-party reposts | Free | **Reference only** when there are no subtitles |
| **Audio → speech-to-text → LLM** (your idea) | Everything, plus laughter detection | Any special you can get audio for | 🔴 if you download from YouTube or capture Netflix (breaks the terms or the copy protection). 🟡 if it's an album you bought | About $10 per album | **Only on purchased albums**, mainly for the laugh graph |
| **Your own watch notes** | Everything, slowly | 100% | 🟢 | About 30–60 min per special | **Last resort**, and the quality check |
| **In-app "mark a bit" button** (later) | Users add bits at their current watch time | Grows with users | 🟢 | Free | **The long-term engine** |

## Proof: what an album gives you
John Mulaney, *Baby J* (album, 2023). This is real output from MusicBrainz, and the same data is in Apple's catalog:

| # | Album start | Title |
|---|---|---|
| 1 | 0:00 | Miss America |
| 2 | 7:57 | Lost in New York |
| 3 | 14:47 | Star-Studded Intervention |
| 4 | 24:12 | Koala Baby Changing Station |
| 5 | 29:22 | Dr. Michael |
| 6 | 37:10 | A Call From Al Pacino |
| … | … | 7 more, 79 min total |

**What this shows:**
- Titles chosen by the comedian: better than anything an LLM would make up.
- Clean boundaries.
- Watch-out: 79 minutes of album audio may not match the video's runtime, so treat album times as rough until they're aligned to the video.

**Coverage test** (comedians with a matching album in Apple's catalog):
- **Yes:** John Mulaney, Nate Bargatze, Robby Hoffman.
- **No:** Taylor Tomlinson, Ali Wong, Bill Burr, Matt Rife, Hasan Minhaj, Dave Chappelle, Jerrod Carmichael.

## The pipeline (run per special)

```
1. FIND THE SPECIAL     TMDB / Wikipedia (+ YouTube API for YouTube specials)

2. GET THE SKELETON     first one that works:
   (boundaries+titles)  a. album track list            (iTunes / MusicBrainz)
                        b. YouTube chapters or timestamp comments
                        c. LLM splits subtitles into bits   (OpenSubtitles)
                        d. LLM splits a transcript into bits (Scraps From The Loft)
                        e. my watch notes → LLM tidies them

3. GET VIDEO TIMES      YouTube: native times
                        Streaming: line up the skeleton with subtitle timestamps
                        Fallback: album times, labelled "about"

4. ENRICH               LLM writes an own-words description + tags (premise, no punchline)
                        find an official clip per bit (YouTube API: "<comedian> <bit title>")

5. SEED THE GRAPH       YouTube "Most replayed" and/or laughs per minute (purchased audio)

6. CHECK                rules + source agreement + 3 spot checks, then publish (docs/DATASET.md)
```

**The clever part is step 3:** albums and clips give good titles but the wrong times, and subtitles give exact times but no titles. An LLM can match each album track or clip title to the subtitle lines where that topic starts. That gives comedian-chosen titles with exact Netflix timestamps.

## Two out-of-the-box ideas worth building

**1. Official clips as the watch link.** Netflix specials can't link to a timestamp, but Netflix's YouTube channel posts single-bit clips titled like "A Joke about Technology". Embed the clip on the bit page.
- It's legal and free, and fans can watch the bit right away.
- Bit pages become far more useful and more shareable.
- It quietly confirms that the bit list is right.

**2. A graph that's full on day one.** Empty graphs are the cold-start problem, and two automatic signals fix it:
- **Most replayed** (YouTube specials): YouTube's own graph of where people rewatch.
- **Laughs per minute** (any special whose album you buy): open-source laughter detectors work on stand-up audio. The ChuckleNet model was trained on stand-up and scores F1 0.879 on held-out videos.
- Show "Audience laughs" next to "Fan ratings": two lines on one graph. Nobody else has this, and it's a strong AI-native portfolio story.

## What to store and what never to store
- **Store:** bit titles, order, start times, lengths, own-words descriptions, tags, links to official clips and platforms, laugh scores, and the source of each field.
- **Never store or show:** transcripts, subtitle text, audio, video.
- **On transcripts:** you don't need them for the product. If you want search to match actual lines, an option is to turn the transcript into search vectors during processing and throw the text away. That's a grey area, so decide later.

## De-risk experiment: run this before building more
**Goal:** prove you can get 10 specials' bits with little hand work.
1. Pick 10 specials: 4 big Netflix, 2 smaller Netflix, 2 YouTube, 1 Max and 1 800 Pound Gorilla.
2. For each one, fill in a coverage table: album? subtitles? YouTube chapters or comments? official clips? transcript?
3. Run the waterfall and time your hands-on minutes.
4. Spot-check 3 bit times per special against the video.

**Pass if:**
- 7 of 10 specials get a skeleton automatically.
- Median hands-on time is 15 minutes or less.
- Times are within 15 seconds.

**If it fails:** cut launch to the specials that have albums or YouTube versions, and lean on the "mark a bit" button.

**What you need:**
- a YouTube Data API key (free, Google Cloud)
- an OpenSubtitles account and API key (free)
- Ollama with an open model (free, runs locally; `ollama pull qwen3:30b`)

## Open risks
- **Subtitle coverage for streaming specials isn't tested yet.** That's the biggest unknown in the waterfall.
- **Album edits differ from the video.** Every album-only time needs alignment or an "about" label.
- **Scraped sources** (Most replayed, transcripts) can break or disappear. Never make one of them the only source for a special.
- **TMDB and Wikipedia terms:** keep the project non-commercial, or license them.

## Round 1 coverage test (Nov 22)
Full table in the repo at `docs/COVERAGE_TEST.md`.
- **Albums found a full bit list for 2 of 10 specials:** *Baby J* and *Wake Up*.
- **No 2023–26 special I checked had a transcript.** Transcripts are useful for older specials.
- ***Baby J*'s album runs 79 minutes and the special runs 80,** so album times can be close to video times.
- **Subtitles and YouTube need free API keys, and they decide the result.** The scripts are ready: `subtitle_bits.py`, `youtube_bits.py` and `split_bits_llm.py`.
- **Decision rule:** if subtitles exist for 6 or more of the 8 streaming specials, build the editor around album, then subtitles, then the LLM. Otherwise launch with album and YouTube specials, and pull the in-app "mark a bit" button forward.

## Sources
- https://itunes.apple.com/search (Apple's iTunes Search API, tested)
- https://musicbrainz.org/release/832bcd1a-c1fc-487b-93b1-aa3c6b505b33 (Baby J track list, tested)
- https://developers.google.com/youtube/v3/docs/captions/download (caption download needs edit permission on the video)
- https://opensubtitles.tawk.help/article/about-the-api
- https://huggingface.co/Hayasuki/chucklenet
- https://github.com/jrgillick/laughter-detection
- https://www.udiscovermusic.com/news/mary-beth-barone-galaxy-brain/ (a Netflix special released as an album)
- https://www.primetimer.com/features/netflixs-youtube-comedy-channel-is-90s-era-comedy-central-reborn
