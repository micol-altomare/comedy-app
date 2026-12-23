export type Comedian = {
  id: string;
  name: string;
  follow?: boolean; // on the watchlist for new releases
  itunesArtistId?: number;
  youtubeChannelId?: string;
};

export type SourceKind = "album" | "chapters" | "comments" | "subtitles" | "transcript" | "manual" | "user";

export type LinkKind = "official_clip" | "album_track" | "special_at_time";

export type BitLink = {
  kind: LinkKind;
  platform: string; // youtube, spotify, apple_music, netflix …
  url: string;
  verified?: boolean;
};

export type TimePrecision = "exact" | "approx" | "none";

export type Bit = {
  order: number; // bit number
  title: string;
  description: string; // premise in our own words. Never the punchline, a quote or a transcript
  keywords: string[]; // 3–6 searchable words
  startSec: number | null; // optional. A bit ends where the next one starts
  timePrecision: TimePrecision;
  source: SourceKind; // where the skeleton (title + boundary) came from
  links?: BitLink[];
  evidence?: Partial<Record<SourceKind, number>>; // start time each source found; agreement = corroborated
  needs_check?: boolean;
};

// draft: machine output or under review · published: passed checks, live
export type SpecialStatus = "draft" | "published";

export type SpotCheck = {
  bit: number;
  title: string;
  listedSec: number | null;
  actualSec: number | null;
  ok: boolean;
  date: string;
  by: string;
  missing?: boolean;
};

export type Special = {
  slug: string;
  title: string;
  comedianId: string;
  platform: string;
  year: number | null;
  runtimeMin: number | null;
  watchUrl: string;
  status: SpecialStatus;
  sources?: { kind: string; ref?: string; url?: string; fetched?: string; note?: string }[];
  review?: { checks: SpotCheck[]; minutes?: number; publishedAt?: string; edits?: Record<string, number> };
  bits: Bit[];
};

// Average rating for a bit (milestone 2: from the bit_scores view in supabase/schema.sql).
export type Score = { avg: number; count: number };

// A bit's point is only drawn once it has this many ratings (PRD: "Not enough ratings").
export const MIN_RATINGS = 5;
