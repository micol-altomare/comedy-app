#!/usr/bin/env python3
"""
Get bits for a special that's on YouTube, and find official clips for any special.

Uses only the official YouTube Data API (free key, 10,000 units a day).

  bits <video_id>               Chapters from the description, else the best fan
                                timestamp comment. Costs about 2 units.
  clips "<comedian>" "<special>"  Search for official clips of single bits. Costs 100 units.

Needs YOUTUBE_API_KEY (Google Cloud console → YouTube Data API v3 → credentials).

Usage:
    python3 scripts/youtube_bits.py bits tDolNU89SXI
    python3 scripts/youtube_bits.py clips "Taylor Tomlinson" "Prodigal Daughter"
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

API = "https://www.googleapis.com/youtube/v3"


def get(path: str, **params) -> dict:
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        raise SystemExit("Set YOUTUBE_API_KEY.")
    url = f"{API}/{path}?{urllib.parse.urlencode({**params, 'key': key})}"
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


STAMP = r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})"
LINE_START = re.compile(rf"^\s*[\(\[]?{STAMP}[\)\]]?\s*[-–—:|.)]*\s*(.+?)\s*$")
LINE_END = re.compile(rf"^\s*(.+?)\s*[-–—:|(\[]*\s*{STAMP}[\)\]]?\s*$")


def to_sec(h, m, s) -> int:
    return int(h or 0) * 3600 + int(m) * 60 + int(s)


def parse_timestamps(text: str) -> list[dict]:
    """Find 'mm:ss Title' or 'Title mm:ss' lines. Returns bits sorted by time."""
    found = []
    for line in text.splitlines():
        m = LINE_START.match(line)
        if m:
            h, mi, s, title = m.groups()
        else:
            m = LINE_END.match(line)
            if not m:
                continue
            title, h, mi, s = m.groups()
        title = re.sub(r"\s+", " ", title).strip(" -–—:|")
        if title and not re.fullmatch(STAMP, title):
            found.append({"startSec": to_sec(h, mi, s), "title": title[:80]})
    found.sort(key=lambda b: b["startSec"])
    # Drop duplicate times.
    uniq = [b for i, b in enumerate(found) if i == 0 or b["startSec"] != found[i - 1]["startSec"]]
    return uniq


def to_bits(stamps: list[dict], source: str, video_id: str) -> list[dict]:
    return [{
        "order": i,
        "title": b["title"],
        "description": "",
        "keywords": [],
        "startSec": b["startSec"],
        "timePrecision": "exact",
        "source": source,
        "links": [{"kind": "special_at_time", "platform": "youtube",
                   "url": f"https://www.youtube.com/watch?v={video_id}&t={b['startSec']}"}],
        "needs_check": True,
    } for i, b in enumerate(stamps, 1)]


def bits_for_video(video_id: str) -> dict:
    v = get("videos", part="snippet,contentDetails", id=video_id)["items"][0]
    snip = v["snippet"]
    chapters = parse_timestamps(snip.get("description", ""))
    if len(chapters) >= 4:
        return {"video": snip["title"], "channel": snip["channelTitle"], "source": "chapters",
                "bits": to_bits(chapters, "chapters", video_id)}

    # Fall back to fan comments: the comment with the most timestamps wins.
    best: list[dict] = []
    page = get("commentThreads", part="snippet", videoId=video_id, order="relevance", maxResults=100, textFormat="plainText")
    for item in page.get("items", []):
        text = item["snippet"]["topLevelComment"]["snippet"]["textDisplay"]
        stamps = parse_timestamps(text)
        if len(stamps) > len(best):
            best = stamps
    if len(best) >= 4:
        return {"video": snip["title"], "channel": snip["channelTitle"], "source": "comments",
                "bits": to_bits(best, "comments", video_id)}
    return {"video": snip["title"], "channel": snip["channelTitle"], "source": None, "bits": [],
            "note": "No chapters or timestamp comments. Fall back to subtitles or watch notes."}


OFFICIAL = re.compile(r"netflix is a joke|comedy central|800 pound gorilla|don't tell comedy|\bhbo\b|\bhbo max\b|peacock|\bhulu\b|prime video", re.I)


def find_clips(comedian: str, special: str) -> list[dict]:
    res = get("search", part="snippet", q=f"{comedian} {special}", type="video", maxResults=25)
    clips = []
    for it in res.get("items", []):
        s = it["snippet"]
        official = bool(OFFICIAL.search(s["channelTitle"])) or comedian.lower() in s["channelTitle"].lower()
        if official and comedian.split()[-1].lower() in s["title"].lower():
            clips.append({"title": s["title"], "channel": s["channelTitle"],
                          "url": f"https://www.youtube.com/watch?v={it['id']['videoId']}"})
    return clips


def main() -> None:
    if len(sys.argv) >= 3 and sys.argv[1] == "bits":
        out = bits_for_video(sys.argv[2])
        print(json.dumps(out, indent=2))
        print(f"{'✓' if out['bits'] else '✗'} {len(out['bits'])} bits from {out['source'] or 'nothing'}.", file=sys.stderr)
    elif len(sys.argv) == 4 and sys.argv[1] == "clips":
        clips = find_clips(sys.argv[2], sys.argv[3])
        print(json.dumps(clips, indent=2))
        print(f"✓ {len(clips)} likely official clips. Match each to a bit by title, then mark it verified.", file=sys.stderr)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
