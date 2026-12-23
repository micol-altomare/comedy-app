#!/usr/bin/env python3
"""
Bitgraph catalog tool: build the bit dataset, check it's right, and add new specials.

  status                          Every special: status, bits, how much is checked
  validate [slug ...] [--strict]  Rule checks. Fails if a published special has errors
                                  (--strict: if any special has errors)
  discover [--days 30]            Look for new specials (Apple albums, YouTube channels, TMDB)
                                  and add them to data/inbox.json
  add "Comedian" "Title" [opts]   Run the source waterfall and write a draft special
  check <slug> [--n 3]            Spot-check bit times against the video (interactive)
  check <slug> --bit 4 --at 24:31 | --ok | --missing    Record one check
  shift <slug> <seconds> [--from-bit N]   Move start times, e.g. after a failed check
  diff <slug>                     What review changed vs the machine draft
  publish <slug> [--minutes 25]   Gate: no errors and passing spot checks, then publish
  comedian "Name" [--youtube @handle] [--follow]   Add or update a comedian

Keys (all optional; each step is skipped without its key):
  YOUTUBE_API_KEY, OPENSUBTITLES_API_KEY/_USERNAME/_PASSWORD, TMDB_API_KEY
LLM steps use a free local model through Ollama by default (see scripts/split_bits_llm.py).
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import random
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from catalog_lib import (  # noqa: E402
    INBOX_FILE, ROOT, SPOT_CHECKS_NEEDED, TOLERANCE, WATCHLIST_FILE,
    all_specials, comedians_by_id, current_checks, diff_bits, draft_path, evidence_report,
    find_comedian, fmt_time, load_json, load_special, norm, parse_time, save_json, save_special,
    slugify, special_path, today, upsert_comedian, validate, who_am_i,
)

UA = "Bitgraph/0.1 (catalog script)"


def fetch(url: str, **headers) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **headers})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def has(*keys: str) -> bool:
    return all(os.environ.get(k) for k in keys)


# =====================================================================
# status / validate
# =====================================================================

def cmd_status(a) -> None:
    comedians = comedians_by_id()
    rows = []
    for s in all_specials():
        E, W, st = validate(s, comedians, s["slug"])
        who = comedians.get(s["comedianId"], {}).get("name", s["comedianId"])
        rows.append((s["status"], f"{who}: {s['title']}", s["slug"], st, len(E), len(W)))
    order = {"published": 0, "draft": 1}
    rows.sort(key=lambda r: (order.get(r[0], 3), r[1]))
    print(f"{'status':10} {'special':42} {'bits':>4} {'timed':>5} {'descr':>5} {'2-src':>5} {'checks':>6} {'err':>4} {'warn':>4}")
    for status, name, slug, st, ne, nw in rows:
        print(f"{status:10} {name[:42]:42} {st['bits']:>4} {st['timed']:>5} {st['described']:>5} {st['corroborated']:>5} "
              f"{st['checks_passed']}/{SPOT_CHECKS_NEEDED:<4} {ne:>4} {nw:>4}")
    live = sum(1 for r in rows if r[0] == "published")
    drafts = sum(1 for r in rows if r[0] == "draft")
    inbox = [c for c in (load_json(INBOX_FILE, {}) or {}).get("candidates", []) if c.get("status") == "new"]
    print(f"\n{live} published · {drafts} drafts · {len(inbox)} new in the inbox (target: 25–30 published)")
    print("2-src = bits where two independent sources agree on the start time. checks = spot checks passed.")


def cmd_validate(a) -> None:
    comedians = comedians_by_id()
    specials = [load_special(s) for s in a.slugs] if a.slugs else all_specials()
    failed = False
    for s in specials:
        E, W, st = validate(s, comedians, s["slug"])
        mark = "✗" if E else ("!" if W else "✓")
        print(f"{mark} {s['slug']} ({s['status']}): {len(E)} errors, {len(W)} warnings · "
              f"{st['described']}/{st['bits']} described · {st['corroborated']} corroborated · {st['checks_passed']} checks passed")
        for e in E:
            print(f"    error: {e}")
        for w in W if (a.verbose or a.slugs) else []:
            print(f"    warn:  {w}")
        if E and (s["status"] == "published" or a.strict):
            failed = True
    if not a.verbose and not a.slugs:
        print("\nAdd -v to see warnings, or name a slug.")
    sys.exit(1 if failed else 0)


# =====================================================================
# add: the source waterfall
# =====================================================================

def match_by_title(title: str, bits: list[dict]) -> dict | None:
    t = norm(title)
    for b in bits:
        o = norm(b["title"])
        if t == o or (len(t) > 5 and len(o) > 5 and (t in o or o in t)):
            return b
    return None


def draft_from_notes(notes: str, comedian: str, title: str, platform: str, year) -> list[dict]:
    from split_bits_llm import ask_llm, parse_json_array
    template = (ROOT / "prompts" / "draft_bits.md").read_text().split("\n---\n")[1]
    prompt = (template.replace("{{comedian}}", comedian).replace("{{title}}", title)
              .replace("{{platform}}", platform or "?").replace("{{year}}", str(year or "?")).replace("{{notes}}", notes))
    bits = []
    for i, b in enumerate(parse_json_array(ask_llm(prompt)), 1):
        start = b.get("startSec")
        bits.append({
            "order": i, "title": str(b.get("title", "")).strip(), "description": str(b.get("description", "")).strip(),
            "keywords": [str(k).lower() for k in b.get("keywords", [])][:6],
            "startSec": int(start) if start is not None else None,
            "timePrecision": "approx" if start is not None else "none", "source": "manual",
            **({"needs_check": True} if b.get("needs_check") else {}),
        })
    return bits


def cmd_add(a) -> None:
    import fetch_album_bits as albums
    import subtitle_bits as subs
    import youtube_bits as yt
    from split_bits_llm import llm_name, llm_ready, split_into_bits

    name, title = a.comedian, a.title
    comedian = find_comedian(name) or upsert_comedian({"id": slugify(name), "name": name, **itunes_artist(name)})
    slug = a.slug or f"{comedian['id']}-{slugify(title)}"
    if special_path(slug).exists() and not a.force:
        sys.exit(f"{slug} already exists. Pass --force to rebuild the draft (this overwrites the file, including edits).")

    found: dict[str, list[dict]] = {}
    sources: list[dict] = []
    year, runtime = a.year, a.runtime
    print(f"Adding {name}: {title} → data/specials/{slug}.json\n")

    # 1. Album: the comedian's own track titles and boundaries.
    try:
        album = albums.find_album(name, title)
    except Exception as e:  # network trouble shouldn't stop the other sources
        album = None
        print(f"  ✗ album      lookup failed: {e}")
    if album:
        bits = albums.album_bits(album["collectionId"])
        total = round(sum(b["durationSec"] for b in bits) / 60)
        found["album"] = bits
        sources.append({"kind": "album", "ref": f"itunes:{album['collectionId']}", "url": album.get("collectionViewUrl"),
                        "fetched": today(), "note": f"{album['collectionName']}: {len(bits)} tracks, {total} min of audio"})
        year = year or int(album.get("releaseDate", "0")[:4] or 0) or None
        runtime = runtime or total
        if not comedian.get("itunesArtistId"):
            comedian = upsert_comedian({**comedian, "itunesArtistId": album.get("artistId")})
        print(f"  ✓ album      {len(bits)} tracks from “{album['collectionName']}” ({total} min)")
    elif album is None:
        print("  ✗ album      none in Apple's catalog")

    # 2. YouTube chapters or fan timestamp comments.
    if a.youtube:
        if has("YOUTUBE_API_KEY"):
            out = yt.bits_for_video(a.youtube)
            if out["bits"]:
                found[out["source"]] = out["bits"]
                sources.append({"kind": out["source"], "ref": f"youtube:{a.youtube}", "fetched": today(),
                                "url": f"https://www.youtube.com/watch?v={a.youtube}", "note": out["video"]})
                print(f"  ✓ youtube    {len(out['bits'])} bits from {out['source']}")
            else:
                print("  ✗ youtube    no chapters or timestamp comments")
        else:
            print("  – youtube    skipped: set YOUTUBE_API_KEY")

    # 3. Subtitles split by the LLM (uses the album titles as hints when there are any).
    llm_ok, llm_fix = llm_ready()
    if "chapters" not in found:
        if has("OPENSUBTITLES_API_KEY", "OPENSUBTITLES_USERNAME", "OPENSUBTITLES_PASSWORD") and llm_ok:
            sub = subs.find_subtitle(name, title)
            if sub:
                cues = subs.parse_srt(subs.download_srt(sub["files"][0]["file_id"]))
                hint = [b["title"] for b in found.get("album", [])] or None
                found["subtitles"] = split_into_bits(cues, name, title, hint_titles=hint)
                runtime = runtime if a.runtime else (round(cues[-1][0] / 60) if cues else runtime)
                del cues  # the subtitle text is never kept
                sources.append({"kind": "subtitles", "ref": f"opensubtitles:{sub['files'][0]['file_id']}", "fetched": today(),
                                "model": llm_name(), "note": f"{sub.get('release')}. Text used in memory only, not stored"})
                print(f"  ✓ subtitles  {len(found['subtitles'])} bits with exact times (split by {llm_name()})")
            else:
                print("  ✗ subtitles  none on OpenSubtitles")
        else:
            why = [] if has("OPENSUBTITLES_API_KEY", "OPENSUBTITLES_USERNAME", "OPENSUBTITLES_PASSWORD") else ["set the OPENSUBTITLES_* keys"]
            print(f"  – subtitles  skipped: {'; '.join(why + ([] if llm_ok else [llm_fix]))}")

    # 4. Your own watch notes (last resort).
    if a.notes:
        found["manual"] = draft_from_notes(Path(a.notes).read_text(), name, title, a.platform, year)
        sources.append({"kind": "manual", "ref": f"notes:{Path(a.notes).name}", "fetched": today(), "model": llm_name(), "note": "my watch notes, tidied by the LLM"})
        print(f"  ✓ notes      {len(found['manual'])} bits")

    # The skeleton comes from the best source; the others become evidence for each bit.
    base_src = next((s for s in ("chapters", "subtitles", "comments", "album", "manual") if found.get(s)), None)
    bits: list[dict] = []
    if base_src:
        for i, b in enumerate(found[base_src], 1):
            bit = {k: b.get(k) for k in ("title", "description", "keywords", "startSec", "timePrecision", "source")}
            bit = {"order": i, **bit, "description": bit["description"] or "", "keywords": bit["keywords"] or []}
            if b.get("needs_check") and base_src in ("subtitles", "manual"):
                bit["needs_check"] = True  # the LLM flagged a doubtful boundary
            bit["links"] = list(b.get("links") or [])
            bit["evidence"] = {base_src: b["startSec"]} if b.get("startSec") is not None else {}
            for src, other in found.items():
                if src == base_src:
                    continue
                m = match_by_title(bit["title"], other)
                if m and m.get("startSec") is not None:
                    bit["evidence"][src] = m["startSec"]
                if m and src == "album":
                    bit["links"] += [l for l in m.get("links", []) if l.get("url")]
            if not bit["links"]:
                del bit["links"]
            bits.append(bit)

    # Official single-bit clips become the "watch this bit" link.
    clips_left = []
    if has("YOUTUBE_API_KEY") and bits:
        for clip in yt.find_clips(name, title):
            bit = match_by_title(re.sub(r"\s*[|#(].*$", "", clip["title"]), bits) or next(
                (b for b in bits if len(norm(b["title"])) > 5 and norm(b["title"]) in norm(clip["title"])), None)
            if bit:
                bit.setdefault("links", []).append({"kind": "official_clip", "platform": "youtube", "url": clip["url"], "verified": False})
            else:
                clips_left.append(clip)
        print(f"  ✓ clips      {sum(1 for b in bits for l in b.get('links', []) if l['kind'] == 'official_clip')} matched, "
              f"{len(clips_left)} to match by hand")

    if not base_src:
        missing = [k for k in ("YOUTUBE_API_KEY", "OPENSUBTITLES_API_KEY") if not os.environ.get(k)] + ([] if llm_ok else [f"the LLM ({llm_fix})"])
        if missing:
            print(f"\n  Nothing found yet, and some sources were skipped: {'; '.join(missing)}. Then rerun with --force.")
        print("  If no source has it: watch it, write rough notes (time + a few words per bit),\n"
              "  then rerun with --notes my-notes.txt --force.")

    platform = a.platform or ("YouTube" if a.youtube else "")
    special = {
        "slug": slug, "title": title, "comedianId": comedian["id"], "platform": platform,
        "year": year, "runtimeMin": runtime,
        "watchUrl": a.watch_url or (f"https://www.youtube.com/watch?v={a.youtube}" if a.youtube else ""),
        "status": "draft", "sources": sources,
        "review": {"addedAt": today(), "addedBy": who_am_i(), "checks": [], **({"clipsToMatch": clips_left} if clips_left else {})},
        "bits": bits,
    }
    save_special(special)
    save_json(draft_path(slug), {"slug": slug, "createdAt": today(), "skeleton": base_src, "sources": sources, "bits": copy.deepcopy(bits)})
    mark_inbox(name, title, slug)

    E, W, st = validate(special, comedians_by_id(), slug)
    print(f"\n{st['bits']} bits from {base_src or 'nothing'} · {st['corroborated']} confirmed by a second source · "
          f"{len(E)} errors · {len(W)} warnings")
    print(f"""
Next:
  1. Edit data/specials/{slug}.json: fix the bit list, write descriptions and keywords (docs/BIT_RULES.md).
     Fill in anything empty: platform, watchUrl, runtimeMin.
  2. python3 scripts/catalog.py validate {slug}
  3. python3 scripts/catalog.py check {slug}        # spot-check 3 times against the video
  4. python3 scripts/catalog.py publish {slug} --minutes <hands-on minutes>""")


# =====================================================================
# check / shift / diff / publish
# =====================================================================

def record_check(special: dict, bit: dict, actual: int | None, missing: bool) -> dict:
    listed, prec = bit.get("startSec"), bit.get("timePrecision")
    if missing:
        ok = False
    elif listed is None or actual is None:
        ok = True  # untimed bit: the check only confirms it's in the special
    else:
        ok = abs(actual - listed) <= TOLERANCE.get(prec, 60)
    check = {"bit": bit["order"], "title": bit["title"], "listedSec": listed, "actualSec": actual,
             "ok": ok, "date": today(), "by": who_am_i(), **({"missing": True} if missing else {})}
    special.setdefault("review", {}).setdefault("checks", []).append(check)
    verdict = "✓" if ok else "✗"
    detail = "not in the special" if missing else (
        f"listed {fmt_time(listed)}, actually {fmt_time(actual)} ({actual - listed:+d}s)" if listed is not None and actual is not None else "present")
    print(f"  {verdict} bit {bit['order']} “{bit['title']}”: {detail}")
    return check


def watch_hint(special: dict, bit: dict) -> str:
    for l in bit.get("links", []):
        if l["kind"] in ("special_at_time", "official_clip"):
            return l["url"]
    url = special.get("watchUrl") or "(no watchUrl yet)"
    if "youtu" in url and bit.get("startSec") is not None:
        return f"{url}{'&' if '?' in url else '?'}t={bit['startSec']}"
    return url


def cmd_check(a) -> None:
    sp = load_special(a.slug)
    bits = {b["order"]: b for b in sp["bits"]}
    if a.bit:
        bit = bits.get(a.bit) or sys.exit(f"No bit {a.bit}.")
        actual = bit.get("startSec") if a.ok else (None if a.missing else (parse_time(a.at) if a.at else sys.exit("Give --at m:ss, --ok or --missing.")))
        record_check(sp, bit, actual, a.missing)
    else:
        done = {c["bit"] for c in current_checks(sp) if c["ok"]}
        timed = [b for b in sp["bits"] if b.get("startSec") is not None and b["order"] not in done]
        pool = timed or [b for b in sp["bits"] if b["order"] not in done]
        corroborated = evidence_report(sp["bits"])["corroborated"]
        random.shuffle(pool)
        pool.sort(key=lambda b: (not b.get("needs_check"), b["order"] in corroborated))  # check the doubtful ones first
        picks = sorted(pool[:a.n], key=lambda b: b["order"])
        print(f"Spot check: {sp['title']}. Open the special and find where each bit starts.")
        print("Type the real start time (m:ss), 'ok' if the listed time is right, 'x' if the bit isn't there, or Enter to skip.\n")
        for bit in picks:
            print(f"Bit {bit['order']}: {bit['title']}  (listed: {fmt_time(bit.get('startSec'))}, {bit.get('timePrecision')})")
            print(f"  {watch_hint(sp, bit)}")
            ans = input("  > ").strip().lower()
            if not ans:
                continue
            if ans == "x":
                record_check(sp, bit, None, True)
            else:
                record_check(sp, bit, bit.get("startSec") if ans == "ok" else parse_time(ans), False)
    save_special(sp)
    checks = current_checks(sp)
    passed = sum(c["ok"] for c in checks)
    print(f"\n{passed} passed, {len(checks) - passed} failed (need {SPOT_CHECKS_NEEDED} passing, none failing).")
    offs = [c["actualSec"] - c["listedSec"] for c in checks if c.get("actualSec") is not None and c.get("listedSec") is not None]
    if any(not c["ok"] for c in checks) and offs:
        med = sorted(offs)[len(offs) // 2]
        print(f"Times are off by about {med:+d}s. If that's true everywhere: python3 scripts/catalog.py shift {a.slug} {med}")
        print("If only part of it is off (an edit or cut), shift from that bit on: add --from-bit N. Then check again.")


def cmd_shift(a) -> None:
    sp = load_special(a.slug)
    moved = 0
    for b in sp["bits"]:
        if b["order"] >= a.from_bit and b.get("startSec") is not None:
            b["startSec"] = max(0, b["startSec"] + a.seconds)
            moved += 1
    save_special(sp)
    print(f"Moved {moved} bits by {a.seconds:+d}s. Earlier spot checks on those bits no longer count; check again.")


def cmd_diff(a) -> None:
    sp = load_special(a.slug)
    draft = load_json(draft_path(a.slug))
    if not draft:
        sys.exit(f"No machine draft saved for {a.slug}.")
    d = diff_bits(draft["bits"], sp["bits"], (sp.get("runtimeMin") or 0) * 60 or None)
    sp.setdefault("review", {})["edits"] = d
    save_special(sp)
    print(f"{a.slug}: draft {d['draftBits']} bits → final {d['finalBits']} bits")
    print(f"  kept as-is {d['unchanged']} ({d['keptPct']}%) · retitled {d['retitled']} · retimed {d['retimed']} · "
          f"descriptions rewritten {d['rewritten']}")
    print(f"  split {d['split']} · merged {d['merged']} · added {d['added']} · removed {d['removed']}")


def cmd_publish(a) -> None:
    sp = load_special(a.slug)
    E, W, st = validate(sp, comedians_by_id(), a.slug, for_publish=True)
    if E:
        print(f"✗ Can't publish {a.slug} yet:")
        for e in E:
            print(f"    {e}")
        sys.exit(1)
    review = sp.setdefault("review", {})
    if load_json(draft_path(a.slug)):
        review["edits"] = diff_bits(load_json(draft_path(a.slug))["bits"], sp["bits"], (sp.get("runtimeMin") or 0) * 60 or None)
    if a.minutes:
        review["minutes"] = a.minutes
    review["publishedAt"] = today()
    sp["status"] = "published"
    save_special(sp)
    print(f"✓ Published {a.slug}: {st['bits']} bits, {st['corroborated']} confirmed by two sources, {st['checks_passed']} spot checks passed.")
    if W:
        print(f"  {len(W)} warnings left; see `catalog.py validate {a.slug}`.")


# =====================================================================
# comedians
# =====================================================================

def itunes_artist(name: str) -> dict:
    import fetch_album_bits as albums
    try:
        res = albums.get("search", term=name, entity="album", limit=50)["results"]
    except Exception:
        return {}
    hit = next((r for r in res if norm(r.get("artistName", "")) == norm(name) and r.get("primaryGenreName") == "Comedy"), None)
    return {"itunesArtistId": hit["artistId"]} if hit else {}


def youtube_channel(handle_or_id: str) -> dict:
    if handle_or_id.startswith("UC"):
        return {"youtubeChannelId": handle_or_id}
    handle = handle_or_id.lstrip("@")
    if has("YOUTUBE_API_KEY"):
        q = urllib.parse.urlencode({"part": "snippet", "forHandle": handle, "key": os.environ["YOUTUBE_API_KEY"]})
        items = json.loads(fetch(f"https://www.googleapis.com/youtube/v3/channels?{q}")).get("items", [])
        return {"youtubeChannelId": items[0]["id"], "youtubeChannelName": items[0]["snippet"]["title"]} if items else {}
    page = fetch(f"https://www.youtube.com/@{handle}").decode("utf-8", "replace")
    cid = re.search(r'"externalId":"(UC[^"]+)"', page)
    title = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    return {"youtubeChannelId": cid.group(1), "youtubeChannelName": title.group(1) if title else None} if cid else {}


def cmd_comedian(a) -> None:
    rec = find_comedian(a.name) or {"id": slugify(a.name), "name": a.name}
    if not rec.get("itunesArtistId"):
        rec.update(itunes_artist(a.name))
    if a.youtube:
        found = youtube_channel(a.youtube)
        if not found:
            sys.exit(f"Couldn't find the YouTube channel {a.youtube}.")
        rec.update(found)
    if a.follow:
        rec["follow"] = True
    rec = upsert_comedian(rec)
    print(json.dumps(rec, indent=2, ensure_ascii=False))
    if a.youtube and rec.get("youtubeChannelName"):
        print(f"Check that “{rec['youtubeChannelName']}” is really {a.name}'s channel.", file=sys.stderr)


# =====================================================================
# discover: find new specials
# =====================================================================

NOT_A_NAME = {"shorts", "short", "standup", "standupcomedy", "comedy", "netflix", "netflixisajoke", "funny", "jokes",
              "comedian", "comedyspecial", "crowdwork", "podcast", "fyp", "viral", "netflixcomedy"}
FULL_SPECIAL = re.compile(r"full (comedy |stand.?up )?special|stand.?up (comedy )?special|comedy special|full (set|hour)", re.I)
NOT_FULL = re.compile(r"full video (on|at)|#shorts|\bclip\b|\btrailer\b|\bteaser\b", re.I)
BOILERPLATE = re.compile(r"^(full )?(stand.?up )?(comedy )?(special|set|hour)$|^full (video|special).*|^stand.?up comedy$", re.I)


def parse_upload_title(title: str, known: dict[str, dict]) -> tuple[str, str]:
    """'Smoke If Ya Got 'Em | Adam Gilbert | Stand Up Comedy Special' → ('Adam Gilbert', "Smoke If Ya Got 'Em")."""
    parts = [p.strip(" -–—\"“”") for p in re.split(r"\s[|•]\s|\s[-–—]\s", title)]
    parts = [p for p in parts if p and not BOILERPLATE.match(p) and not FULL_SPECIAL.fullmatch(p)]
    for i, p in enumerate(parts):
        if p.replace(" ", "").lower() in known and len(parts) > 1:
            return known[p.replace(" ", "").lower()]["name"], parts[1 - i] if len(parts) == 2 else parts[0 if i else 1]
    if len(parts) >= 2:
        return parts[1], parts[0]
    return "", parts[0] if parts else title


def camel_words(tag: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", tag).strip()


def channel_videos(channel_id: str, since: str) -> list[dict]:
    """Recent uploads. With a YouTube key: the uploads playlist (up to 200, 1 unit per 50) plus
    durations. Without: the free RSS feed, which only has the latest 15 videos."""
    if has("YOUTUBE_API_KEY"):
        key = os.environ["YOUTUBE_API_KEY"]
        vids, token = [], None
        for _ in range(4):
            q = {"part": "snippet", "playlistId": "UU" + channel_id[2:], "maxResults": 50, "key": key, **({"pageToken": token} if token else {})}
            page = json.loads(fetch("https://www.googleapis.com/youtube/v3/playlistItems?" + urllib.parse.urlencode(q)))
            for it in page.get("items", []):
                s = it["snippet"]
                vids.append({"id": s["resourceId"]["videoId"], "title": s["title"], "published": s["publishedAt"][:10]})
            token = page.get("nextPageToken")
            if not token or (vids and vids[-1]["published"] < since):
                break
        vids = [v for v in vids if v["published"] >= since]
        for i in range(0, len(vids), 50):
            ids = ",".join(v["id"] for v in vids[i:i + 50])
            q = urllib.parse.urlencode({"part": "contentDetails", "id": ids, "key": key})
            for it in json.loads(fetch(f"https://www.googleapis.com/youtube/v3/videos?{q}")).get("items", []):
                m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", it["contentDetails"]["duration"])
                mins = (int(m.group(1) or 0) * 60 + int(m.group(2) or 0)) if m else None
                next(v for v in vids if v["id"] == it["id"])["minutes"] = mins
        return vids
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    root = ET.fromstring(fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"))
    out = []
    for e in root.findall("a:entry", ns):
        out.append({"id": e.findtext("yt:videoId", namespaces=ns), "title": e.findtext("a:title", namespaces=ns),
                    "published": (e.findtext("a:published", namespaces=ns) or "")[:10]})
    return [v for v in out if v["published"] >= since]


def looks_like_full_special(v: dict) -> bool:
    if v.get("minutes") is not None:
        return v["minutes"] >= 25
    return bool(FULL_SPECIAL.search(v["title"])) and not NOT_FULL.search(v["title"])


def hashtag_pair(title: str, known: dict[str, dict]) -> tuple[str, str, bool] | None:
    """'DoorDash is what's gonna get me #NateBargatze #GoodForNathan' → ('Nate Bargatze', 'Good For Nathan', sure)."""
    tags = [t for t in re.findall(r"#(\w+)", title) if t.lower() not in NOT_A_NAME]
    if len(tags) < 2:
        return None
    for i, t in enumerate(tags):
        if t.lower() in known:
            other = next(x for j, x in enumerate(tags) if j != i)
            return known[t.lower()]["name"], camel_words(other), True
    return camel_words(tags[0]), camel_words(tags[1]), False


def cmd_discover(a) -> None:
    since = (dt.date.today() - dt.timedelta(days=a.days)).isoformat()
    comedians = comedians_by_id()
    known = {c["name"].replace(" ", "").lower(): c for c in comedians.values()}
    followed = [c for c in comedians.values() if c.get("follow")]
    catalog = {(norm(comedians.get(s["comedianId"], {}).get("name", "")), norm(s["title"])) for s in all_specials()}
    catalog_titles = {t for _, t in catalog}
    inbox = load_json(INBOX_FILE) or {"_note": "Specials found by `catalog.py discover`. Set status to 'ignored' to hide one. "
                                                "`catalog.py add` marks it 'added'.", "candidates": []}
    new: list[dict] = []
    seen_now: set[str] = set()

    def offer(comedian: str, title: str, signal: dict) -> None:
        title = re.sub(r'^["“]|["”]$', "", title).strip()
        if (norm(comedian), norm(title)) in catalog or norm(title) in catalog_titles:
            return
        key = f"{slugify(comedian) or '?'}|{slugify(title)}"
        cand = next((c for c in inbox["candidates"] if c["key"] == key), None)
        if not cand:
            cand = {"key": key, "comedian": comedian, "title": title, "status": "new", "firstSeen": today(),
                    "followed": norm(comedian) in {norm(c["name"]) for c in followed}, "signals": []}
            inbox["candidates"].append(cand)
            new.append(cand)
        if not any(s["source"] == signal["source"] and s.get("url") == signal.get("url") for s in cand["signals"]):
            cand["signals"].append({**signal, "seen": today()})
        seen_now.add(key)

    report: list[str] = []

    # 1. Platform channels: official clips tagged #Comedian #Special mean a special is out or about to be.
    for ch in (load_json(WATCHLIST_FILE) or {}).get("channels", []):
        try:
            vids = channel_videos(ch["channelId"], since)
        except Exception as e:
            report.append(f"  ✗ {ch['name']}: {e}")
            continue
        pairs: dict[tuple[str, str], list[dict]] = {}
        for v in vids:
            if ch["kind"] == "platform":
                p = hashtag_pair(v["title"], known)
                if p:
                    pairs.setdefault((p[0], p[1]), []).append({**v, "sure": p[2]})
            elif looks_like_full_special(v):
                who, what = parse_upload_title(v["title"], known)
                offer(who, what, {"source": f"youtube:{ch['name']}", "detail": "full special upload" + (f", {v['minutes']} min" if v.get("minutes") else ""),
                                  "url": f"https://www.youtube.com/watch?v={v['id']}", "date": v["published"], "youtubeId": v["id"]})
        for (comedian, special), vs in pairs.items():
            sure = "" if vs[0]["sure"] else " (unsure which tag is the comedian)"
            offer(comedian, special, {"source": f"youtube:{ch['name']}", "detail": f"{len(vs)} official clip(s){sure}",
                                      "url": f"https://www.youtube.com/watch?v={vs[0]['id']}", "date": max(v['published'] for v in vs)})
        report.append(f"  ✓ {ch['name']}: {len(vids)} videos since {since}")

    # 2. Followed comedians: new or upcoming albums, and full specials on their own channels.
    for c in followed:
        if c.get("itunesArtistId"):
            import fetch_album_bits as albums
            try:
                res = albums.get("lookup", id=c["itunesArtistId"], entity="album", limit=50)["results"][1:]
            except Exception as e:
                report.append(f"  ✗ Apple albums for {c['name']}: {e}")
                res = []
            for r in res:
                if r.get("releaseDate", "")[:10] >= since and r.get("primaryGenreName") == "Comedy":
                    upcoming = r["releaseDate"][:10] > today()
                    offer(c["name"], re.sub(r"\s*\((live|explicit)\)$", "", r["collectionName"], flags=re.I),
                          {"source": "apple_music", "detail": f"{'upcoming ' if upcoming else ''}album, {r.get('trackCount')} tracks, {r['releaseDate'][:10]}",
                           "url": r.get("collectionViewUrl"), "date": r["releaseDate"][:10]})
        if c.get("youtubeChannelId"):
            try:
                for v in channel_videos(c["youtubeChannelId"], since):
                    if looks_like_full_special(v):
                        offer(c["name"], parse_upload_title(v["title"], known)[1],
                              {"source": "youtube:own channel", "detail": "possible full special",
                               "url": f"https://www.youtube.com/watch?v={v['id']}", "date": v["published"], "youtubeId": v["id"]})
            except Exception as e:
                report.append(f"  ✗ YouTube for {c['name']}: {e}")
    report.append(f"  ✓ {len(followed)} followed comedians checked (albums, own channels)")

    # 3. TMDB covers Netflix, Max, Prime and the rest. Free key for non-commercial use.
    if has("TMDB_API_KEY"):
        q = urllib.parse.urlencode({"with_keywords": 9716, "primary_release_date.gte": since, "sort_by": "primary_release_date.desc",
                                    "with_original_language": "en", "api_key": os.environ["TMDB_API_KEY"]})
        try:
            for m in json.loads(fetch(f"https://api.themoviedb.org/3/discover/movie?{q}")).get("results", []):
                who, _, what = m["title"].partition(": ")
                offer(who if what else "", what or m["title"],
                      {"source": "tmdb", "detail": f"released {m.get('release_date')}", "url": f"https://www.themoviedb.org/movie/{m['id']}",
                       "date": m.get("release_date"), "tmdbId": m["id"]})
            report.append("  ✓ TMDB stand-up releases")
        except Exception as e:
            report.append(f"  ✗ TMDB: {e}")
    else:
        report.append("  – TMDB skipped: set TMDB_API_KEY to cover Netflix, Max, Prime and others")

    save_json(INBOX_FILE, inbox)
    print("\n".join(report))
    open_cands = [c for c in inbox["candidates"] if c["status"] == "new"]
    print(f"\n{len(new)} new · {len(open_cands)} waiting in data/inbox.json")
    for c in sorted(new, key=lambda c: (not c["followed"], c["comedian"])):
        star = "★ " if c["followed"] else "  "
        sig = c["signals"][-1]
        print(f"{star}{c['comedian'] or '?'}: {c['title']}  [{sig['source']}: {sig['detail']}]")
        yt_id = next((s["youtubeId"] for s in c["signals"] if s.get("youtubeId")), None)
        print(f"    python3 scripts/catalog.py add \"{c['comedian']}\" \"{c['title']}\"" + (f" --youtube {yt_id}" if yt_id else ""))


def mark_inbox(comedian: str, title: str, slug: str) -> None:
    inbox = load_json(INBOX_FILE)
    if not inbox:
        return
    for c in inbox["candidates"]:
        if norm(c["title"]) == norm(title) and (not c["comedian"] or norm(c["comedian"]) == norm(comedian)):
            c["status"], c["slug"] = "added", slug
    save_json(INBOX_FILE, inbox)


# =====================================================================

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status").set_defaults(fn=cmd_status)

    v = sub.add_parser("validate")
    v.add_argument("slugs", nargs="*")
    v.add_argument("--strict", action="store_true")
    v.add_argument("-v", "--verbose", action="store_true")
    v.set_defaults(fn=cmd_validate)

    d = sub.add_parser("discover")
    d.add_argument("--days", type=int, default=30)
    d.set_defaults(fn=cmd_discover)

    ad = sub.add_parser("add")
    ad.add_argument("comedian")
    ad.add_argument("title")
    ad.add_argument("--platform", help="where the full special lives: Netflix, YouTube, Max …")
    ad.add_argument("--year", type=int)
    ad.add_argument("--runtime", type=int, help="length in minutes")
    ad.add_argument("--youtube", help="video ID, for specials on YouTube")
    ad.add_argument("--watch-url")
    ad.add_argument("--notes", help="your watch notes, if nothing else works")
    ad.add_argument("--slug")
    ad.add_argument("--force", action="store_true")
    ad.set_defaults(fn=cmd_add)

    c = sub.add_parser("check")
    c.add_argument("slug")
    c.add_argument("--n", type=int, default=SPOT_CHECKS_NEEDED)
    c.add_argument("--bit", type=int)
    c.add_argument("--at")
    c.add_argument("--ok", action="store_true")
    c.add_argument("--missing", action="store_true")
    c.set_defaults(fn=cmd_check)

    s = sub.add_parser("shift")
    s.add_argument("slug")
    s.add_argument("seconds", type=int)
    s.add_argument("--from-bit", type=int, default=1)
    s.set_defaults(fn=cmd_shift)

    df = sub.add_parser("diff")
    df.add_argument("slug")
    df.set_defaults(fn=cmd_diff)

    pb = sub.add_parser("publish")
    pb.add_argument("slug")
    pb.add_argument("--minutes", type=int, help="hands-on minutes this special took")
    pb.set_defaults(fn=cmd_publish)

    cm = sub.add_parser("comedian")
    cm.add_argument("name")
    cm.add_argument("--youtube", help="@handle or channel ID")
    cm.add_argument("--follow", action="store_true")
    cm.set_defaults(fn=cmd_comedian)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
