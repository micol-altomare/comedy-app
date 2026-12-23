# Bitgraph build plan

*Turns the P0s in `PRD_bitgraph.md` into milestones. Riskiest work comes first.*

## The two big unknowns
1. **Can I make good bit lists fast, prove they're right, and keep up with new releases?** Everything depends on the catalog. The target is under 30 minutes per special.
2. **Can search find a bit from a vague description?** This is the feature nobody else has. The target is the right bit in the top 3 for at least 70% of queries.

Milestones 1 and 3 answer these. If either fails, rethink before polishing anything.

## Stack
| Part | Choice | Why |
|---|---|---|
| App | Next.js on Vercel | Pages work well with search engines, it's free to host, and it's quick to build with Claude |
| Database and sign-in | Supabase | Postgres, Google and email-link sign-in, row-level security, and pgvector for search, all on a free tier |
| Graphs | Recharts | Simple line charts with custom points |
| Styling | Tailwind | Fast and consistent |
| LLM | Open model run locally with Ollama (default `qwen3:30b`), scripts only | Free, and subtitle text never leaves my computer. Splits subtitles into bits and tidies my notes. Never runs in the browser. Can switch to any OpenAI-compatible server with `LLM_PROVIDER` |
| Embeddings | To decide, e.g. Voyage or OpenAI small | Powers meaning-based search. The `vector(1024)` size in the schema must match the model |

## Milestone 0: Starter app (done)
- [x] Next.js app with a home page, special pages, a bit graph, bit lists, 1–10 ratings (saved in the browser for now) and keyword search
- [x] Placeholder seed data, the database schema, bit rules, the drafting prompt and a search test template
- **Done when:** `npm run dev` shows the example special with its graph. ✅

## Milestone 1: The dataset (riskiest)
How it works: `docs/DATASET.md`. Sources: `docs/BIT_SOURCING.md`. Coverage test: `docs/COVERAGE_TEST.md`.

**1a. Build the dataset and prove it's right**
- [x] Dataset format: one JSON file per special, with sources, start times from each source ("evidence") and a review log
- [x] Four layers of checks:
  - rules (`catalog.py validate`)
  - two sources agreeing on each bit
  - a required 3-bit spot check against the video
  - a pipeline eval against comedians' album track lists (`evals/eval_bit_splits.py`)
- [x] Publish gate: no errors, every bit described, 3 spot checks passed. Production shows only published specials
- [x] First real drafts from albums: *Baby J* (13 bits) and *Wake Up* (20 bits)
- [ ] Get the free API keys (OpenSubtitles, YouTube, TMDB), install Ollama and `ollama pull qwen3:30b`, then run the subtitle check for the 8 streaming specials → apply the decision rule in `docs/DATASET.md`
- [ ] Run `evals/eval_bit_splits.py` on the album specials. **Pass: F1 ≥ 0.70**, meaning subtitle-only drafts can be trusted after a spot check. If the local model falls short, run the eval for a second open model (`LLM_MODEL=gpt-oss:20b`) before considering a paid one
- [ ] Rebuild *Baby J* with `--force` once there are keys, so subtitles give exact times and a second source
- [ ] Review, check and publish 3 specials. Log `--minutes` and look at `catalog.py diff`
- [ ] Pick the 25–30 launch specials and add the comedians with `catalog.py comedian --follow`
- [ ] After 3 specials, decide whether editing JSON is fast enough. Build the admin page (paste notes, see the draft, edit, publish) only if it isn't
- **Done when:** 3 real specials are published, and I know my minutes per special and the splitter's F1.
- **If it's over 30 minutes per special:** cut launch to 15 specials, or recruit 2–3 fan friends to help.
- **If F1 is under 0.70:** launch with album and YouTube specials, and use watch notes for the big streaming ones.

**1b. Add new specials as they come out**
- [x] Discovery (`catalog.py discover`) checks:
  - Netflix Is A Joke clip hashtags
  - specials channels on YouTube
  - followed comedians' new and upcoming albums and YouTube uploads
  - TMDB, with a key
- [x] New finds go to `data/inbox.json`. The first run found *Good For Nathan* (Nate Bargatze)
- [x] `catalog.py add` runs the whole source waterfall in one command
- [ ] Run discovery weekly by hand. Automate it only once the catalog is live
- **Target:** a new special from a followed comedian is published within 7 days of release.

## Milestone 2: Real accounts and ratings
- [ ] Create a Supabase project, run `supabase/schema.sql` and `npm install @supabase/supabase-js @supabase/ssr`
- [ ] Load specials and bits from Supabase instead of the JSON files (`lib/data.ts`). Load only published specials, and copy `sources`, `review` and `evidence` across
- [ ] Sign in with Google and an email link; browsing works without an account
- [ ] Save bit and special ratings to Supabase; tapping again removes a rating
- [ ] Hide a bit's point until it has 5 ratings (`bit_scores` view; already handled in the UI)
- [ ] Add the special-level rating to the special page
- **Done when:** two people on different devices rate the same bit and both see the new average.

## Milestone 3: Search that understands meaning (risky)
- [ ] Collect 50 real "which bit is this?" queries from Reddit into a search test set, and make sure those bits are in the catalog
- [ ] Write a script that runs the test set and reports top-3 accuracy
- [ ] Measure the keyword search first, as the baseline
- [ ] Add embeddings for each bit (title + description + tags) and use `match_bits`
- [ ] Log every search, and whether a result was clicked, to `search_log`
- **Done when:** top-3 accuracy is at least 70%, and the result goes in the build log.

## Milestone 4: Fill and polish
- [ ] Seed to 25–30 specials
- [ ] Page titles and link previews for every special, like "Best bits in [Special] by [Comedian]"
- [ ] Check it on a phone
- [ ] Seed real ratings from me and friends so launch graphs aren't empty
- [ ] Track these events:
  - sign-up
  - first rating
  - 5th rating
  - search, clicked or not
  - share
- **Done when:** a friend can land on a special from a link, rate 5 bits and find a bit by search with no help.

## Milestone 5: Launch test
- [ ] Post graphs for 5 popular specials to r/StandUpComedy with a link
- [ ] Watch for: comments arguing about the rankings, sign-ups, and bits rated per visitor
- [ ] Write the build-log post: what the LLM got right and wrong, search accuracy, and the numbers

## How P0s map to milestones
| P0 requirement | Milestone |
|---|---|
| Special graph | 0 (done), real data in 2 |
| Bit list | 0 (done) |
| Rate a bit | 0 (local), 2 (saved) |
| Rate a special | 2 |
| Bit search | 0 (keywords), 3 (meaning) |
| Seeded catalog | 1 and 4 |
| Keeping the catalog current (new specials) | 1b |
| Bit editor | 1 (catalog tool now, admin page if needed) |
| Not enough ratings | 0 (UI), 2 (real counts) |
| Accounts | 2 |
