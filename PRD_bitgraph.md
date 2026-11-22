# PRD: Bitgraph

*SeriesGraph for stand-up specials. Draft v1, Nov 22, 2026.*

## Summary
Bitgraph shows every stand-up special as a graph of its bits, rated by fans. You can see a special's best and worst moments at a glance, skip to the good parts, and find "that one bit" by describing it.

## Problems it solves
- **Is this special worth watching?** IMDb rates the whole special, not the parts.
- **Where was that bit?** Fans can't remember which special a bit came from or when it happens in it. They ask on Reddit or scrub through the whole thing.
- **What did I think of it?** Fans forget their takes on what they've watched.

## Who it's for
Heavy stand-up fans who watch many specials across Netflix, Max, Prime, YouTube and others.

## Success metrics
- **North star:** bit ratings per week.
- **Activation:** share of new users who rate 5 or more bits in their first visit.
- **Retention:** share of users who come back within 30 days.
- **Search quality:** share of bit searches where the user clicks a result and doesn't search again.

## Scope
- **In v1:** special pages with bit graphs, bit ratings, bit search, comedian pages, private notes, and 25–30 specials seeded at launch.
- **Later:** Letterboxd import, following users, lists and tier lists, a mobile app.
- **Separate product:** release alerts. See `PRD_specialstracker.md`.

## Requirements

| Topic | User story | Acceptance criteria | Priority |
|---|---|---|---|
| Special graph | As a user, I need to see a special's bits on one graph so I can spot the best and worst parts. | Each special has a page with a graph: bits in order across, average rating up. Hovering a point shows the bit; clicking opens it. | P0 |
| Bit list | As a user, I need to see the bits in a special so I know what's in it. | Each bit shows its order, a short title, a 1–2 sentence description, an approximate start time and topic tags. No transcript text. | P0 |
| Rate a bit | As a user, I need to rate a bit in one tap. | 1–10 rating. It saves without leaving the page, and I can change or remove it. One rating per user per bit. | P0 |
| Rate a special | As a user, I need to rate the whole special. | 1–10 rating, separate from bit ratings. The page shows its average. | P0 |
| Bit search | As a user, I need to find a bit by describing it in my own words, like "the guy who talks about crocodiles". | Search matches meaning, not just exact words, across bit descriptions and tags. Each result shows the bit, special, comedian and time. The right bit is in the top 3 for at least 70% of the test queries. | P0 |
| Seeded catalog | As a user, I need popular specials to already have bits so the site isn't empty. | 25–30 specials at launch, each with a complete bit list checked by a person. | P0 |
| Bit editor | As the admin, I need to create bit lists quickly. | An LLM drafts a bit list from public information. I can edit, reorder, merge, split and publish it. Each special takes under 30 minutes. | P0 |
| Not enough ratings | As a user, I need to know when a graph isn't reliable yet. | A bit's point appears only after 5 ratings. Until then it shows "Not enough ratings yet. Rate it." | P0 |
| Accounts | As a user, I need an account so my ratings are saved. | Sign in with Google or an email link. Browsing and search work without an account. | P0 |
| Comedian page | As a user, I need to see all of a comedian's specials and best bits. | The page lists their specials with average scores and their top 5 bits. | P1 |
| Notes | As a user, I need to write a short note on a bit or special so I remember what I thought. | Optional, and private by default. A toggle makes a note public. Public notes appear on the bit page. | P1 |
| Watch link | As a user, I need to get to where I can watch the special. | Links to the platform. YouTube links open at the bit's start time. | P1 |
| Share a graph | As a user, I need to share a special's graph. | A share button makes an image of the graph and title. Link previews show the graph. | P1 |
| Browse | As a user, I need to find specials worth watching. | Top-rated, most-rated and recently added lists. | P1 |
| My ratings | As a user, I need to see everything I've rated and noted. | A profile page lists my rated specials and bits and my notes. | P1 |
| Suggest a fix | As a user, I need to suggest a missing bit or a wrong time. | A form sends the suggestion to the admin. It doesn't go live until approved. | P1 |
| Letterboxd import | As a user, I need to import my Letterboxd history so I don't start from zero. | Upload the Letterboxd export. Stand-up specials are matched and marked watched, with my ratings. | P2 |
| Follow users | As a user, I need to follow fans whose taste I like. | A follow button on profiles, and a feed of their ratings and public notes. | P2 |
| Lists | As a user, I need to make lists and tier lists of specials or bits. | Create, edit, share and make lists public. | P2 |
| Compare specials | As a user, I need to compare two specials side by side. | Two graphs on one screen. | P3 |
| Mobile app | As a user, I need a phone app. | iOS and Android apps. Until then the website must work well on phones. | P3 |

## Functional requirements and watch-outs

**Copyright and content**
- Never store or show transcripts, clips or audio. Write bit descriptions in our own words.
- **Describe the premise, not the punchline.** Descriptions shouldn't spoil the joke.
- Show posters and metadata only from sources that allow it, such as TMDB (attribution required).

**Data**
- **A "bit" is subjective. Write a short rule before seeding:** one premise or topic = one bit. A callback belongs to the bit it calls back to. Aim for 8–20 bits per hour-long special.
- **Times are approximate** because they differ between platforms and versions. Label them "about 23:10".
- **TMDB doesn't list YouTube or self-released specials.** Add those by hand and with the YouTube Data API.
- **TMDB's free API is for non-commercial use.** Showing ads or charging money would need a commercial license.

**Ratings**
- One rating per user per bit.
- Rate-limit new accounts.
- Flag sudden floods of ratings on one special, which could be a comedian's fans or haters.
- Show how many ratings sit behind each average.

**Search**
- Build a test set of 50 real "which bit is this?" questions, many from Reddit, and measure top-3 accuracy before launch.
- **Keep a log of searches that fail.** They show which bits or specials are missing.

**Quality of LLM drafts**
- Track how much I change each draft: bits kept, merged, added and removed.
- That measures the LLM's accuracy and is a good story for the build log.

**Public content**
- Public notes and suggestions need a report button and an admin review queue.

**Pages**
- **Make special and bit pages easy for search engines to find**, each with a clear title like "Best bits in [Special] by [Comedian]". They are the main source of new visitors.
- The website must work well on phones.
- Every graph needs a table version for screen readers.

**Analytics**
Track these events:
- sign-up
- first rating
- 5th rating
- search, result clicked or not
- share
- note written

## Open questions
- Should ratings be 1–10 like IMDb, or simpler, like thumbs up or down per bit?
- Which 25–30 specials to seed: a mix of recent hits, classics and YouTube specials?
- Launch test: post 5 graphs to r/StandUpComedy and see if people argue about the rankings and sign up.
