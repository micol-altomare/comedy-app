# PRD: Specials Tracker

*Never miss a special from comedians you love. Draft v1, Nov 22, 2026.*

## Summary
Follow comedians and get told when they announce or release a special, on any platform, including YouTube. One calendar of every upcoming special, with alerts by email and in your own calendar app.

## Problem it solves
Specials come out across Netflix, Max, Prime, Hulu, Peacock, Apple TV+, Paramount+, YouTube and self-release sites. YouTube is now the largest single platform, and surprise drops are common. Fans who don't follow every comedian on social media find out late or never.

## Who it's for
Fans who follow roughly 10–30 comedians and watch on several platforms.

## Success metrics
This product works best when it's quiet, so don't use daily active users. Measure:
- **North star:** share of alerts that get clicked through to watch.
- **Activation:** share of users who follow 5 or more comedians.
- **Retention:** share of email or calendar subscribers still subscribed after 8 weeks.
- **Accuracy:** share of published dates and platforms that are correct, checked against the test set.

## Scope
- **In v1:**
  - follow comedians
  - an upcoming calendar
  - email alerts
  - a calendar feed
  - the automatic announcement pipeline
  - comedian pages
- **Later:** Letterboxd import, a weekly digest, tour dates in your city, a mobile app.
- **Shared with Bitgraph:** the comedian and special catalog. After release, a special's page can link to its Bitgraph page.

## Requirements

| Topic | User story | Acceptance criteria | Priority |
|---|---|---|---|
| Follow comedians | As a user, I need to follow comedians I like. | A follow button on every comedian page, and a list of my follows that I can edit. | P0 |
| Upcoming calendar | As a user, I need to see all upcoming specials in one place. | A list and calendar of announced specials across all platforms, including YouTube. Each shows comedian, title, platform, date and status. | P0 |
| Release alerts | As a user, I need to be told when a comedian I follow announces or releases a special. | An email when it's announced, when it gets a date, and on release day. One-click unsubscribe. | P0 |
| Calendar feed | As a user, I need release dates in my own calendar app. | A personal calendar link for Google, Apple or Outlook that updates on its own. Works without an account. | P0 |
| Find announcements | As the admin, I need new announcements found automatically. | A daily job reads news feeds and YouTube. An LLM pulls out the comedian, title, platform, date, how exact the date is, status, source link and a supporting quote. | P0 |
| Show the source | As a user, I need to trust that a date is real. | Every item links to its source. Items the system isn't confident about go to an admin review queue and aren't shown. | P0 |
| Measure accuracy | As the admin, I need to know how accurate the pipeline is. | A test set of 50 labeled announcements. At least 90% of dates and platforms are correct before launch. | P0 |
| Comedian page | As a user, I need to see what's next for a comedian. | The page shows their next special's stage (taped, announced, dated, released) and their past specials. | P1 |
| Quick setup | As a user, I need to follow many comedians fast. | Paste a list of names; the system matches them and I confirm. Also one-tap follows for popular comedians. | P1 |
| Surprise drops | As a user, I need to hear about specials released with no warning. | A YouTube and platform check finds unannounced releases. Followers get an alert within 24 hours. | P1 |
| Date changes | As a user, I need to know when a release date moves. | One email when the date changes. No repeat emails for the same change. | P1 |
| RSS feed | As a user, I need a feed for my reader. | A public RSS feed of all announcements, and one per comedian. | P1 |
| Letterboxd import | As a user, I need to follow comedians from my Letterboxd history. | Upload my export. Comedians whose specials I rated 4 stars or more are suggested to follow. | P2 |
| Submit a tip | As a user, I need to report a special the site missed. | A form with a link. It goes to the admin review queue. | P2 |
| Weekly digest | As a user, I need one weekly summary instead of many emails. | Choose instant alerts or a weekly email. | P2 |
| Tour dates | As a user, I need to know when a comedian I follow plays my city. | Uses the Ticketmaster API. An alert when a followed comedian has a show near me. | P3 |
| Mobile app | As a user, I need push notifications on my phone. | An iOS or Android app with push. Until then, email and calendar cover alerts. | P3 |

## Functional requirements and watch-outs

**Don't build Spotify or Apple Podcasts sync**
- Spotify limits new apps to 5 users and needs about 250,000 monthly users for wider access.
- Apple Podcasts has no export or web API.
- Use pasted lists and Letterboxd instead.

**Dates are messy**
- Taping news arrives months ahead with no date. Exact dates usually appear 2–6 weeks before release.
- Store how exact each date is (day, month, season or year) and show it honestly: "Spring 2027".

**Release times and time zones**
- Netflix drops at 3am ET.
- Show dates in the user's time zone, and send release-day alerts in their morning.

**Duplicates**
- Many outlets report the same announcement.
- Merge items by comedian and title, even when the wording differs, and keep every source link.

**Name mix-ups**
- Two comedians can share a name.
- Match people by a stable ID, such as TMDB or Wikipedia, not by name alone.

**Coverage gaps**
- Some specials are announced only on Instagram or TikTok, which we can't read.
- The tip form and the YouTube checks cover part of this. Be upfront that coverage isn't perfect.

**Broken feeds**
- News feeds change or die.
- Alert the admin if a source returns nothing for 7 days.

**Email**
- Use a proper email service with sender verification so alerts don't land in spam.

**Terms of use**
- TMDB is for non-commercial use, and Wikipedia content requires attribution.
- Store facts and links only, not article text.

**Cost**
Aim for under $5 a month in LLM costs. Run the site as a static page rebuilt daily.

**LLM errors**
- Never publish a date without a quoted source.
- Low-confidence items wait for review.
- Log every error into the test set.

**Accounts**
The calendar and RSS feeds work without an account. Email alerts need an email address only.

## Open questions
- Should we launch this before Bitgraph, after it, or as a tab inside it once the shared catalog exists?
- How many comedians should be in the catalog at launch: the top 200 by recent specials?
