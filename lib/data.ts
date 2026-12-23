import fs from "node:fs";
import path from "node:path";
import type { Bit, BitLink, Comedian, Special } from "./types";

// Reads the catalog in data/ (one JSON file per special; see docs/DATASET.md).
// Swap these for Supabase queries in milestone 2.
// Production shows only published specials. Dev also shows drafts.
const DATA = path.join(process.cwd(), "data");
const SHOW_ALL = process.env.NODE_ENV !== "production";

const comedians = (JSON.parse(fs.readFileSync(path.join(DATA, "comedians.json"), "utf8")).comedians ?? []) as Comedian[];
const specials = fs
  .readdirSync(path.join(DATA, "specials"))
  .filter((f) => f.endsWith(".json"))
  .map((f) => JSON.parse(fs.readFileSync(path.join(DATA, "specials", f), "utf8")) as Special)
  .filter((s) => s.bits.length > 0 && (s.status === "published" || SHOW_ALL));

export function getSpecials(): Special[] {
  return specials;
}

export function getSpecial(slug: string): Special | undefined {
  return specials.find((s) => s.slug === slug);
}

export function getComedian(id: string): Comedian | undefined {
  return comedians.find((c) => c.id === id);
}

export type BitWithContext = Bit & { special: Special; comedian?: Comedian };

export function getAllBits(): BitWithContext[] {
  return specials.flatMap((special) =>
    special.bits.map((bit) => ({ ...bit, special, comedian: getComedian(special.comedianId) }))
  );
}

export function formatTime(bit: Pick<Bit, "startSec" | "timePrecision">): string | null {
  if (bit.startSec == null || bit.timePrecision === "none") return null;
  const sec = bit.startSec;
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = String(sec % 60).padStart(2, "0");
  const clock = h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
  return bit.timePrecision === "approx" ? `about ${clock}` : clock;
}

function isYouTube(url: string) {
  return url.includes("youtube.com") || url.includes("youtu.be");
}

const KIND_RANK = { official_clip: 1, album_track: 2, special_at_time: 3 } as const;

export type WatchLink = { url: string; label: string };

// "Watch this bit" picks the best place to go:
// official clip → album track → the special at the start time → the special itself.
export function bestWatchLink(special: Special, bit: Bit): WatchLink {
  const links = [...(bit.links ?? [])].sort(
    (a, b) => KIND_RANK[a.kind] - KIND_RANK[b.kind] || Number(!!b.verified) - Number(!!a.verified)
  );
  const best: BitLink | undefined = links[0];
  if (best?.kind === "official_clip") return { url: best.url, label: `Watch the clip (${pretty(best.platform)})` };
  if (best?.kind === "album_track") return { url: best.url, label: `Listen (${pretty(best.platform)})` };
  if (best?.kind === "special_at_time") return { url: best.url, label: `Watch from this bit (${pretty(best.platform)})` };

  const time = formatTime(bit);
  if (bit.startSec != null && bit.timePrecision !== "none" && isYouTube(special.watchUrl)) {
    const sep = special.watchUrl.includes("?") ? "&" : "?";
    return { url: `${special.watchUrl}${sep}t=${bit.startSec}`, label: "Watch from this bit (YouTube)" };
  }
  return { url: special.watchUrl, label: time ? `Watch the special, starts ${time}` : "Watch the special" };
}

function pretty(platform: string) {
  return ({ youtube: "YouTube", spotify: "Spotify", apple_music: "Apple Music", netflix: "Netflix" } as Record<string, string>)[platform] ?? platform;
}
