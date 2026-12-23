# Prompt: turn rough watch notes into a bit list

Used by the admin bit editor (P0). Input is MY rough notes from watching the special
(times + a few words each), not a transcript. The LLM cleans them up; I check the result.

---

You are helping catalog a stand-up special for Bitgraph.

Special: {{comedian}} — {{title}} ({{platform}}, {{year}})

My rough notes (time, then what happens):
{{notes}}

Turn these into a bit list. Follow the rules in docs/BIT_RULES.md:
- One premise or topic = one bit. A callback belongs to the bit it calls back to, unless it's the closer.
- Title: 2–5 words, plain, no punchline.
- Description: 1–2 sentences in your own words describing the premise. Never the punchline. Never quote the comedian.
- startSec: from my notes, in seconds, with timePrecision "approx". If I gave no time, startSec is null and timePrecision is "none".
- keywords: 3–6 lowercase words a fan might search for: topics, names, objects, places. Never quotes.
- If my notes are unclear, add "needs_check": true instead of guessing.

Return only JSON: [{ "order", "title", "description", "keywords", "startSec", "timePrecision", "needs_check"? }]
