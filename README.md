# Bitgraph

Stand-up specials, bit by bit. See where a special peaks and sags, skip to the best bits, and find the bit you half-remember.

- Product: `USER_PROBLEM.md`, `PRD_bitgraph.md`, plus `PRD_specialstracker.md` for the companion app
- Plan: `BUILD_PLAN.md`
- Dataset (how to build it, check it and add new specials): `docs/DATASET.md`
- Rules for writing bits: `docs/BIT_RULES.md`
- Source research: `docs/BIT_SOURCING.md`. Coverage test, round 1: `docs/COVERAGE_TEST.md`

## Run the site
```bash
npm install
npm run dev        # http://localhost:3000. Needs Node 20.9+
```
It reads the catalog in `data/`, with no backend.
- **Dev** shows drafts as well as published specials.
- **Production** shows published specials only.
- **Ratings** are saved in your browser until milestone 2.

## Work on the dataset
```bash
python3 scripts/catalog.py status                      # what's in the catalog
python3 scripts/catalog.py discover                    # look for new specials
python3 scripts/catalog.py add "Comedian" "Special"    # draft a special from every available source
python3 scripts/catalog.py check <slug>                # spot-check 3 bit times against the video
python3 scripts/catalog.py publish <slug> --minutes 25
```
The free keys and the local LLM setup are described in `.env.example`.

## Where things live
| Path | What |
|---|---|
| `app/`, `components/`, `lib/` | The site. `lib/data.ts` reads `data/` (Supabase later) |
| `data/` | The catalog: specials, comedians, watchlist, inbox |
| `scripts/catalog.py` | The catalog tool. The other scripts are its sources (album, YouTube, subtitles, LLM) |
| `evals/eval_bit_splits.py` | Grades the LLM bit splitter against album track lists |
| `prompts/draft_bits.md` | Prompt that turns rough watch notes into a bit list |
| `supabase/schema.sql` | Database for milestone 2 |
