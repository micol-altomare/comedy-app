#!/usr/bin/env python3
"""
Get exact bit times for a streaming special (Netflix, Max, Prime…) from its subtitles.

Flow: search OpenSubtitles → download the English .srt into memory → LLM splits it into
bits → print bits. The subtitle text is never written to disk or stored.

Optional: pass album track titles (from fetch_album_bits.py) so the LLM uses the
comedian's own titles and only has to find where each one starts.

Needs: OPENSUBTITLES_API_KEY, OPENSUBTITLES_USERNAME, OPENSUBTITLES_PASSWORD, and an LLM (a local Ollama model by default; see split_bits_llm.py)

Usage:
    python3 scripts/subtitle_bits.py "Taylor Tomlinson" "Prodigal Daughter"
    python3 scripts/subtitle_bits.py "John Mulaney" "Baby J" --album data/drafts/baby-j.json
    python3 scripts/subtitle_bits.py --check "Ali Wong" "Single Lady"   # only report whether subtitles exist
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from split_bits_llm import split_into_bits  # noqa: E402

API = "https://api.opensubtitles.com/api/v1"
UA = "Bitgraph v0.1"


def call(path: str, method: str = "GET", token: str | None = None, **body) -> dict:
    key = os.environ.get("OPENSUBTITLES_API_KEY")
    if not key:
        raise SystemExit("Set OPENSUBTITLES_API_KEY (free at opensubtitles.com → API consumers).")
    headers = {"Api-Key": key, "User-Agent": UA, "Accept": "application/json", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"{API}/{path}"
    data = None
    if method == "GET" and body:
        url += "?" + urllib.parse.urlencode(sorted(body.items()))
    elif body:
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def find_subtitle(comedian: str, title: str) -> dict | None:
    res = call("subtitles", query=f"{comedian} {title}".lower(), languages="en")
    want = re.sub(r"[^a-z0-9]", "", title.lower())
    for item in res.get("data", []):
        a = item["attributes"]
        name = re.sub(r"[^a-z0-9]", "", (a.get("feature_details", {}).get("title") or a.get("release") or "").lower())
        if want in name and a.get("files"):
            return a
    return None


def download_srt(file_id: int) -> str:
    login = call("login", "POST", username=os.environ["OPENSUBTITLES_USERNAME"], password=os.environ["OPENSUBTITLES_PASSWORD"])
    link = call("download", "POST", token=login["token"], file_id=file_id)["link"]
    with urllib.request.urlopen(urllib.request.Request(link, headers={"User-Agent": UA}), timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->")


def parse_srt(srt: str) -> list[tuple[float, str]]:
    cues = []
    for block in re.split(r"\n\s*\n", srt.strip()):
        lines = block.strip().splitlines()
        for i, line in enumerate(lines):
            m = TIME.search(line)
            if m:
                h, mi, s, ms = map(int, m.groups())
                text = " ".join(re.sub(r"<[^>]+>", "", l).strip() for l in lines[i + 1:]).strip()
                if text:
                    cues.append((h * 3600 + mi * 60 + s + ms / 1000, text))
                break
    return cues


def main() -> None:
    args = sys.argv[1:]
    check_only = "--check" in args
    album = None
    if "--album" in args:
        i = args.index("--album")
        album = json.load(open(args[i + 1]))
        del args[i:i + 2]
    args = [a for a in args if a != "--check"]
    if len(args) != 2:
        sys.exit(__doc__)
    comedian, title = args

    sub = find_subtitle(comedian, title)
    if not sub:
        sys.exit(f"✗ No English subtitles found for {comedian} – {title}.")
    print(f"✓ Subtitles found: {sub.get('release')} ({sub.get('download_count', '?')} downloads)", file=sys.stderr)
    if check_only:
        return

    cues = parse_srt(download_srt(sub["files"][0]["file_id"]))
    hint = [b["title"] for b in album["bits"]] if album else None
    bits = split_into_bits(cues, comedian, title, hint_titles=hint)
    del cues  # subtitle text is not kept
    if album:
        # Keep the album links on the matching bits.
        by_title = {b["title"].lower(): b for b in album["bits"]}
        for b in bits:
            if b["title"].lower() in by_title:
                b["links"] = by_title[b["title"].lower()].get("links", [])
    print(json.dumps({"comedian": comedian, "special": title, "bits": bits}, indent=2))
    print(f"✓ {len(bits)} bits with exact times.", file=sys.stderr)


if __name__ == "__main__":
    main()
