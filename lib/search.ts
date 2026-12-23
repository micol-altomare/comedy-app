import { getAllBits, type BitWithContext } from "./data";

// v0: keyword scoring over title, description and keywords so search works with no backend.
// Milestone 3 replaces this with meaning-based search (embeddings + match_bits in supabase/schema.sql)
// and is measured against a test set of real "which bit is this?" queries.
const STOP = new Set(["the", "a", "an", "about", "who", "that", "guy", "girl", "bit", "joke", "where", "talks", "is", "and", "of", "his", "her", "with"]);

function words(text: string): string[] {
  return text.toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 1 && !STOP.has(w));
}

export function searchBits(query: string, limit = 10): BitWithContext[] {
  const q = words(query);
  if (!q.length) return [];
  return getAllBits()
    .map((bit) => {
      const tags = bit.keywords.join(" ").toLowerCase();
      const title = bit.title.toLowerCase();
      const desc = bit.description.toLowerCase();
      const who = `${bit.comedian?.name ?? ""} ${bit.special.title}`.toLowerCase();
      const score = q.reduce(
        (sum, w) => sum + (tags.includes(w) ? 3 : 0) + (title.includes(w) ? 2 : 0) + (desc.includes(w) ? 1 : 0) + (who.includes(w) ? 1 : 0),
        0
      );
      return { bit, score };
    })
    .filter((r) => r.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((r) => r.bit);
}
