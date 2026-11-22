# Bitgraph build plan

*Turns the P0s in `PRD_bitgraph.md` into milestones. Riskiest work comes first.*

## The two big unknowns
1. **Can I make good bit lists fast?** Everything depends on the catalog. The target is under 30 minutes per special.
2. **Can search find a bit from a vague description?** This is the feature nobody else has. The target is the right bit in the top 3 for at least 70% of queries.

Milestones 1 and 3 answer these. If either fails, rethink before polishing anything.

## Stack
| Part | Choice | Why |
|---|---|---|
| App | Next.js on Vercel | Pages work well with search engines, it's free to host, and it's quick to build with Claude |
| Database and sign-in | Supabase | Postgres, Google and email-link sign-in, row-level security, and pgvector for search, all on a free tier |
| Graphs | Recharts | Simple line charts with custom points |
| Styling | Tailwind | Fast and consistent |
| LLM | Claude API, scripts only | Drafts bit lists from my notes. Never runs in the browser |
| Embeddings | To decide, e.g. Voyage or OpenAI small | Powers meaning-based search. The `vector(1024)` size in the schema must match the model |

## Milestone 0: Starter app (done)
- [x] Next.js app with a home page, special pages, a bit graph, bit lists, 1–10 ratings (saved in the browser for now) and keyword search
- [x] Placeholder seed data, the database schema, bit rules, the drafting prompt and a search test template
- **Done when:** `npm run dev` shows the example special with its graph. ✅

## Milestone 1: Catalog workflow (riskiest)
- [ ] Pick the 25–30 launch specials: recent hits, classics and YouTube specials
- [ ] Watch 3 specials at 1.5×, writing rough notes with times
- [ ] Run the notes through `prompts/draft_bits.md`, then fix the output by hand
- [ ] Time each special, and log what I changed: bits kept, merged, split or added
- [ ] Build a simple admin page to paste notes, see the LLM draft, edit it and publish
- [ ] Replace the placeholder seed data with the 3 real specials
- **Done when:** 3 real specials are live and I know my minutes per special.
- **If it's over 30 minutes per special:** cut launch to 15 specials, or recruit 2–3 fan friends to help.

## Milestone 2: Real accounts and ratings
- [ ] Create a Supabase project and run `supabase/schema.sql`
- [ ] Load specials and bits from Supabase instead of the JSON file (`lib/data.ts`)
- [ ] Sign in with Google and an email link; browsing works without an account
- [ ] Save bit and special ratings to Supabase; tapping again removes a rating
- [ ] Hide a bit's point until it has 5 ratings (`bit_scores` view; already handled in the UI)
- [ ] Add the special-level rating to the special page
- **Done when:** two people on different devices rate the same bit and both see the new average.

## Milestone 3: Search that understands meaning (risky)
- [ ] Collect 50 real "which bit is this?" queries from Reddit into `evals/bit_search_queries.json`, and make sure those bits are in the catalog
- [ ] Write a script that runs the test set and reports top-3 accuracy
- [ ] Measure the keyword search first, as the baseline
- [ ] Add embeddings for each bit (title + description + tags) and use `match_bits`
- [ ] Log every search, and whether a result was clicked, to `search_log`
- **Done when:** top-3 accuracy is at least 70%, and the result goes in the build log.

## Milestone 4: Fill and polish
- [ ] Seed to 25–30 specials
- [ ] Page titles and link previews for every special, like "Best bits in [Special] by [Comedian]"
- [ ] Check it on a phone
- [ ] Remove all `demo` ratings, then seed real ratings from me and friends so launch graphs aren't empty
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
| Bit editor | 1 |
| Not enough ratings | 0 (UI), 2 (real counts) |
| Accounts | 2 |
