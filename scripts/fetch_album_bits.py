#!/usr/bin/env python3
"""
Step 1 of the bit pipeline: get a bit skeleton from a special's comedy album.

Many specials are released as audio albums where each track is a bit, titled by the
comedian. Apple's iTunes Search API is free and needs no key. We store only facts:
track titles, order and lengths. No audio, no lyrics, no transcript.

Usage:
    python3 scripts/fetch_album_bits.py "John Mulaney" "Baby J"
    python3 scripts/fetch_album_bits.py "Robby Hoffman" "Wake Up" > data/drafts/wake-up.json

Caveat: the album edit can differ from the video (extra or cut material), so start
times are approximate until they're checked against the video or subtitles.
"""
import json
import re
import sys
import urllib.parse
import urllib.request

API = "https://itunes.apple.com"


def get(path: str, **params) -> dict:
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def find_album(artist: str, title: str) -> dict | None:
    results = get("search", term=f"{artist} {title}", entity="album", limit=25)["results"]
    last = norm(artist).split()[-1]
    want = norm(title)
    matches = [
        a for a in results
        if last in norm(a.get("artistName", "")) and want in norm(a.get("collectionName", ""))
    ]
    # Prefer the full album over singles.
    return max(matches, key=lambda a: a.get("trackCount", 0), default=None)


def album_bits(collection_id: int) -> list[dict]:
    tracks = [t for t in get("lookup", id=collection_id, entity="song")["results"] if t.get("wrapperType") == "track"]
    tracks.sort(key=lambda t: (t.get("discNumber", 1), t.get("trackNumber", 0)))
    bits, start = [], 0
    for i, t in enumerate(tracks, 1):
        dur = round(t.get("trackTimeMillis", 0) / 1000)
        bits.append({
            "order": i,
            "title": re.sub(r"(?<=\w) - (?=\w)", "-", t["trackName"]),  # Apple writes "Star - Studded"
            "description": "",          # to write: premise in our own words
            "keywords": [],             # to write: 3-6 searchable words
            "startSec": start,          # album time, approximate on the video
            "timePrecision": "approx",
            "source": "album",
            "links": [{"kind": "album_track", "platform": "apple_music", "url": t.get("trackViewUrl")}],
            "durationSec": dur,         # helper for aligning to the video; not stored
            "needs_check": True,
        })
        start += dur
    return bits


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    artist, title = sys.argv[1], sys.argv[2]
    album = find_album(artist, title)
    if not album:
        sys.exit(f"No album found for {artist} – {title}. Fall back to the next source (YouTube chapters, subtitles, watch notes).")
    bits = album_bits(album["collectionId"])
    total = sum(b["durationSec"] for b in bits)
    print(json.dumps({
        "comedian": album["artistName"],
        "album": album["collectionName"],
        "released": album.get("releaseDate", "")[:10],
        "albumUrl": album.get("collectionViewUrl"),
        "totalMin": round(total / 60),
        "bits": bits,
    }, indent=2))
    print(f"✓ {len(bits)} bits, {round(total/60)} min of album audio. Times are album times: check against the video.", file=sys.stderr)


if __name__ == "__main__":
    main()
