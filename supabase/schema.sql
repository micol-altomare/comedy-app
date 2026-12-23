-- Bitgraph schema. Run in the Supabase SQL editor.
-- No transcripts, subtitles, audio or video are ever stored. Only facts, links and our own words.
create extension if not exists vector;

create table comedians (
  id text primary key,              -- slug, e.g. 'john-mulaney'
  name text not null,
  tmdb_id int unique,               -- stable ID to avoid name mix-ups
  created_at timestamptz default now()
);

create table specials (
  slug text primary key,
  comedian_id text not null references comedians(id),
  title text not null,
  platform text not null,           -- where the full special lives: netflix, youtube, max …
  year int,
  runtime_min int,
  watch_url text,                   -- link to the full special
  tmdb_id int,                      -- null for YouTube and self-released specials
  status text not null default 'draft' check (status in ('draft','published')),
  sources jsonb not null default '[]',  -- where the bits came from: album, subtitles, chapters … (see docs/DATASET.md)
  review jsonb not null default '{}',   -- spot checks, hands-on minutes, what review changed vs the draft
  created_at timestamptz default now()
);

create table bits (
  id bigserial primary key,
  special_slug text not null references specials(slug) on delete cascade,
  position int not null,            -- order in the special (bit number)
  title text not null,
  description text not null,        -- premise in our own words. No punchlines, no quotes
  keywords text[] not null default '{}',  -- 3–6 searchable words: topics, names, things people remember
  start_sec int,                    -- optional. A bit ends where the next one starts
  time_precision text not null default 'none'
    check (time_precision in ('exact','approx','none')),
  source text not null default 'manual'
    check (source in ('album','chapters','comments','subtitles','transcript','manual','user')),
  evidence jsonb not null default '{}', -- start time each source found, e.g. {"album": 1455, "subtitles": 1492}
  embedding vector(1024),           -- for meaning-based search; built from title + description + keywords
  created_at timestamptz default now(),
  unique (special_slug, position),
  check (start_sec is null or start_sec >= 0),
  check ((start_sec is null) = (time_precision = 'none'))   -- no time ⇔ precision 'none'
);

-- One bit can have several places to watch or listen to it.
create table bit_links (
  id bigserial primary key,
  bit_id bigint not null references bits(id) on delete cascade,
  kind text not null check (kind in ('official_clip','album_track','special_at_time')),
  platform text not null,           -- youtube, spotify, apple_music, netflix …
  url text not null,
  verified boolean not null default false,  -- a person checked it's the right bit
  created_at timestamptz default now(),
  unique (bit_id, url)
);

-- Best link per bit for the "Watch this bit" button:
-- official clip → album track → special at the start time. Fallback is the special's watch_url.
create view bit_best_link as
  select distinct on (bit_id) bit_id, kind, platform, url
  from bit_links
  order by bit_id,
    case kind when 'official_clip' then 1 when 'album_track' then 2 else 3 end,
    verified desc;

create table bit_ratings (
  user_id uuid not null references auth.users(id) on delete cascade,
  bit_id bigint not null references bits(id) on delete cascade,
  score int not null check (score between 1 and 10),
  created_at timestamptz default now(),
  primary key (user_id, bit_id)     -- one rating per user per bit
);

create table special_ratings (
  user_id uuid not null references auth.users(id) on delete cascade,
  special_slug text not null references specials(slug) on delete cascade,
  score int not null check (score between 1 and 10),
  created_at timestamptz default now(),
  primary key (user_id, special_slug)
);

create table notes (
  id bigserial primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  special_slug text references specials(slug) on delete cascade,
  bit_id bigint references bits(id) on delete cascade,
  body text not null check (char_length(body) <= 1000),
  is_public boolean not null default false,   -- private by default
  created_at timestamptz default now(),
  check (special_slug is not null or bit_id is not null)
);

create table suggestions (
  id bigserial primary key,
  user_id uuid references auth.users(id),
  special_slug text references specials(slug),
  bit_id bigint references bits(id),
  body text not null,
  status text not null default 'open' check (status in ('open','accepted','rejected')),
  created_at timestamptz default now()
);

create table search_log (            -- failed searches show catalog gaps
  id bigserial primary key,
  query text not null,
  clicked_bit_id bigint references bits(id),
  created_at timestamptz default now()
);

-- Averages. The app hides a bit's point until rating_count >= 5.
create view bit_scores as
  select b.id as bit_id, b.special_slug, b.position,
         round(avg(r.score)::numeric, 1) as avg_score, count(r.score) as rating_count
  from bits b left join bit_ratings r on r.bit_id = b.id
  group by b.id;

create view special_scores as
  select s.slug, round(avg(r.score)::numeric, 1) as avg_score, count(r.score) as rating_count
  from specials s left join special_ratings r on r.special_slug = s.slug
  group by s.slug;

-- Meaning-based bit search.
create or replace function match_bits(query_embedding vector(1024), match_count int default 10)
returns table (bit_id bigint, special_slug text, title text, similarity float)
language sql stable as $$
  select id, special_slug, title, 1 - (embedding <=> query_embedding)
  from bits where embedding is not null
  order by embedding <=> query_embedding
  limit match_count;
$$;

-- Row-level security.
-- Catalog tables: anyone can read; only the admin (service role, which skips RLS) writes.
alter table comedians enable row level security;
alter table specials enable row level security;
alter table bits enable row level security;
alter table bit_links enable row level security;
create policy "read comedians" on comedians for select using (true);
create policy "read published specials" on specials for select using (status = 'published');
create policy "read bits" on bits for select using (true);
create policy "read bit links" on bit_links for select using (true);

-- User tables: anyone can read ratings and public notes; users write only their own rows.
alter table bit_ratings enable row level security;
alter table special_ratings enable row level security;
alter table notes enable row level security;
alter table suggestions enable row level security;
alter table search_log enable row level security;
create policy "read ratings" on bit_ratings for select using (true);
create policy "write own bit ratings" on bit_ratings for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "read special ratings" on special_ratings for select using (true);
create policy "write own special ratings" on special_ratings for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "read public or own notes" on notes for select using (is_public or auth.uid() = user_id);
create policy "write own notes" on notes for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "submit suggestions" on suggestions for insert with check (auth.uid() = user_id);
create policy "log searches" on search_log for insert with check (true);
