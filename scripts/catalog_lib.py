"""
Shared code for the Bitgraph catalog: reading and writing the dataset, validating it,
checking that sources agree, and comparing a machine draft with the reviewed version.

The dataset lives in data/:
    comedians.json          comedians, with IDs on other services and a "follow" flag for discovery
    specials/<slug>.json    one file per special (the source of truth)
    drafts/<slug>.draft.json  the untouched machine draft, kept to measure how much review changed
    inbox.json              specials that discovery found but nobody has added yet
    watchlist.json          YouTube channels that discovery watches
"""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SPECIALS_DIR = DATA / "specials"
DRAFTS_DIR = DATA / "drafts"
COMEDIANS_FILE = DATA / "comedians.json"
INBOX_FILE = DATA / "inbox.json"
WATCHLIST_FILE = DATA / "watchlist.json"

STATUSES = {"draft", "published"}
SOURCES = {"album", "chapters", "comments", "subtitles", "transcript", "manual", "user"}
PRECISIONS = {"exact", "approx", "none"}
LINK_KINDS = {"official_clip", "album_track", "special_at_time"}

# How close a listed start time must be to the real one, in seconds.
TOLERANCE = {"exact": 15, "approx": 60}
# Two sources "agree" on a bit when their times differ by at most this, after removing
# the constant offset between them (album audio vs video, walk-on music, etc.).
AGREE_SEC = 15
# Times this close count as the same boundary when matching a draft to the final list.
MATCH_SEC = 30
SPOT_CHECKS_NEEDED = 3


# ---------- small helpers ----------

def today() -> str:
    return dt.date.today().isoformat()


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())).strip()


def slugify(s: str) -> str:
    return norm(s).replace(" ", "-")


def fmt_time(sec: float | None) -> str:
    if sec is None:
        return "–"
    sec = int(round(sec))
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_time(text: str) -> int:
    """'24:31', '1:02:05' or '1471' → seconds."""
    parts = [int(p) for p in text.strip().split(":")]
    sec = 0
    for p in parts:
        sec = sec * 60 + p
    return sec


def who_am_i() -> str:
    try:
        return subprocess.run(["git", "config", "user.name"], capture_output=True, text=True, cwd=ROOT).stdout.strip() or "admin"
    except OSError:
        return "admin"


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text())


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


# ---------- dataset I/O ----------

def load_comedians() -> dict:
    return load_json(COMEDIANS_FILE, {"comedians": []})


def comedians_by_id() -> dict[str, dict]:
    return {c["id"]: c for c in load_comedians()["comedians"]}


def find_comedian(name: str) -> dict | None:
    want = norm(name)
    return next((c for c in load_comedians()["comedians"] if norm(c["name"]) == want), None)


def upsert_comedian(record: dict) -> dict:
    data = load_comedians()
    for i, c in enumerate(data["comedians"]):
        if c["id"] == record["id"]:
            data["comedians"][i] = {**c, **{k: v for k, v in record.items() if v is not None}}
            save_json(COMEDIANS_FILE, data)
            return data["comedians"][i]
    data["comedians"].append(record)
    data["comedians"].sort(key=lambda c: c["id"])
    save_json(COMEDIANS_FILE, data)
    return record


def special_path(slug: str) -> Path:
    return SPECIALS_DIR / f"{slug}.json"


def draft_path(slug: str) -> Path:
    return DRAFTS_DIR / f"{slug}.draft.json"


def load_special(slug: str) -> dict:
    path = special_path(slug)
    if not path.exists():
        raise SystemExit(f"No special called '{slug}'. Run `python3 scripts/catalog.py status` to list them.")
    return json.loads(path.read_text())


def save_special(special: dict) -> None:
    save_json(special_path(special["slug"]), special)


def all_specials() -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(SPECIALS_DIR.glob("*.json"))]


# ---------- do the sources agree? ----------

def evidence_report(bits: list[dict]) -> dict:
    """
    Each bit can carry `evidence`: {source: start_sec} from every source that found it.
    For each pair of sources, remove their typical offset (median difference), then a bit is
    corroborated if two sources land within AGREE_SEC of each other.
    Returns {"corroborated": set(order), "disagree": [(order, a, b, residual_sec)], "offsets": {...}}.
    """
    sources = sorted({s for b in bits for s in (b.get("evidence") or {})})
    corroborated: set[int] = set()
    disagree: list[tuple[int, str, str, int]] = []
    offsets: dict[str, int] = {}
    for i, a in enumerate(sources):
        for b_src in sources[i + 1:]:
            pairs = [(b["order"], b["evidence"][a], b["evidence"][b_src]) for b in bits
                     if a in (b.get("evidence") or {}) and b_src in (b.get("evidence") or {})]
            if len(pairs) < 2:
                continue
            offset = statistics.median(y - x for _, x, y in pairs)
            offsets[f"{b_src}−{a}"] = round(offset)
            for order, x, y in pairs:
                residual = abs(y - x - offset)
                if residual <= AGREE_SEC:
                    corroborated.add(order)
                else:
                    disagree.append((order, a, b_src, round(residual)))
    return {"corroborated": corroborated, "disagree": disagree, "offsets": offsets}


# ---------- spot checks ----------

def check_counts(special: dict, check: dict) -> bool:
    """A spot check only counts if the bit still has the time and title that were checked."""
    bit = next((b for b in special["bits"] if b["order"] == check.get("bit")), None)
    return bool(bit) and bit.get("startSec") == check.get("listedSec") and norm(bit["title"]) == norm(check.get("title", ""))


def current_checks(special: dict) -> list[dict]:
    return [c for c in special.get("review", {}).get("checks", []) if check_counts(special, c)]


# ---------- validation ----------

QUOTE_MARKS = re.compile(r"[\"“”«»]")


def validate(special: dict, comedians: dict[str, dict], filename_slug: str | None = None,
             for_publish: bool = False) -> tuple[list[str], list[str], dict]:
    """Returns (errors, warnings, stats). Errors block publishing; warnings are worth a look."""
    E: list[str] = []
    W: list[str] = []
    status = special.get("status")
    publishing = for_publish or status == "published"

    for field in ("slug", "title", "comedianId", "platform", "status", "bits"):
        if special.get(field) in (None, ""):
            E.append(f"missing '{field}'")
    if status not in STATUSES:
        E.append(f"status must be one of {sorted(STATUSES)}, not {status!r}")
    if filename_slug and special.get("slug") != filename_slug:
        E.append(f"slug '{special.get('slug')}' doesn't match the file name '{filename_slug}.json'")
    if special.get("comedianId") not in comedians:
        E.append(f"comedian '{special.get('comedianId')}' isn't in data/comedians.json")
    runtime = special.get("runtimeMin")
    if not runtime:
        W.append("no runtimeMin, so times can't be checked against the length")
    if not special.get("sources"):
        W.append("no 'sources' recorded, so nobody can tell where the bits came from")

    bits = special.get("bits") or []
    if not bits:
        E.append("no bits")
    if [b.get("order") for b in bits] != list(range(1, len(bits) + 1)):
        E.append("bit 'order' must run 1, 2, 3 … in list order")

    if runtime and bits:
        per_hour = len(bits) / runtime * 60
        if per_hour < 6 or per_hour > 25:
            W.append(f"{len(bits)} bits in {runtime} min ({per_hour:.0f}/hour); the rule is 8–20 an hour")

    titles: dict[str, int] = {}
    prev_start = None
    for i, b in enumerate(bits):
        n = b.get("order", i + 1)
        tag = f"bit {n}"
        title = (b.get("title") or "").strip()
        desc = (b.get("description") or "").strip()
        kws = b.get("keywords") or []
        start = b.get("startSec")
        prec = b.get("timePrecision")

        if not title:
            E.append(f"{tag}: no title")
        elif b.get("source") != "album" and not 2 <= len(title.split()) <= 5:
            W.append(f"{tag}: title '{title}' should be 2–5 words")
        if norm(title) in titles:
            W.append(f"{tag}: same title as bit {titles[norm(title)]}")
        titles[norm(title)] = n

        if not desc:
            (E if publishing else W).append(f"{tag}: no description yet")
        else:
            if QUOTE_MARKS.search(desc):
                E.append(f"{tag}: description has quote marks. Describe the premise, never quote the comedian")
            if len(desc) > 300:
                W.append(f"{tag}: description is {len(desc)} characters; keep it to 1–2 sentences")
        if len(kws) < 3:
            (E if publishing else W).append(f"{tag}: {len(kws)} keywords; needs 3–6")
        elif len(kws) > 6:
            W.append(f"{tag}: {len(kws)} keywords; max is 6")
        if any(k != k.lower() for k in kws):
            W.append(f"{tag}: keywords should be lowercase")

        if b.get("source") not in SOURCES:
            E.append(f"{tag}: source {b.get('source')!r} isn't one of {sorted(SOURCES)}")
        if prec not in PRECISIONS:
            E.append(f"{tag}: timePrecision {prec!r} isn't one of {sorted(PRECISIONS)}")
        if (start is None) != (prec == "none"):
            E.append(f"{tag}: startSec must be empty exactly when timePrecision is 'none'")
        if start is not None:
            if not isinstance(start, int) or start < 0:
                E.append(f"{tag}: startSec must be a whole number of seconds ≥ 0")
            elif prev_start is not None and start <= prev_start:
                E.append(f"{tag}: starts at {fmt_time(start)}, not after the bit before it ({fmt_time(prev_start)})")
            elif runtime and start > runtime * 60 + 60:
                E.append(f"{tag}: starts at {fmt_time(start)}, after the special ends ({runtime} min)")
            if isinstance(start, int):
                prev_start = start
        if b.get("needs_check"):
            (E if publishing else W).append(f"{tag}: marked needs_check")

        for link in b.get("links") or []:
            if link.get("kind") not in LINK_KINDS:
                E.append(f"{tag}: link kind {link.get('kind')!r} isn't valid")
            if not str(link.get("url") or "").startswith("http"):
                E.append(f"{tag}: link has no valid url")

    # Bit lengths from consecutive start times.
    timed = [b for b in bits if isinstance(b.get("startSec"), int)]
    if timed and timed[0]["startSec"] > 300:
        W.append(f"first bit starts at {fmt_time(timed[0]['startSec'])}; is a bit missing at the start?")
    ends = [t["startSec"] for t in timed[1:]] + ([runtime * 60] if runtime else [])
    for b, end in zip(timed, ends):
        length = end - b["startSec"]
        if length < 30:
            W.append(f"bit {b['order']}: only {length}s long; merge it or check the times")
        elif length > 900:
            W.append(f"bit {b['order']}: {length // 60} min long; is it really one bit?")

    ev = evidence_report(bits)
    for order, a, b_src, residual in ev["disagree"]:
        W.append(f"bit {order}: {a} and {b_src} disagree by {residual}s; check it")

    checks = current_checks(special)
    passed = [c for c in checks if c.get("ok")]
    failed = [c for c in checks if not c.get("ok")]
    if publishing:
        for field in ("watchUrl", "year", "runtimeMin"):
            if not special.get(field):
                E.append(f"no {field}")
        needed = min(SPOT_CHECKS_NEEDED, len(timed)) if timed else min(SPOT_CHECKS_NEEDED, len(bits))
        if len(passed) < needed:
            E.append(f"{len(passed)} of {needed} spot checks passed. Run `python3 scripts/catalog.py check {special.get('slug')}`")
        if failed:
            E.append(f"{len(failed)} spot check(s) failed. Fix those bits (or `catalog.py shift` all times), then check again")

    stats = {
        "bits": len(bits),
        "timed": len(timed),
        "described": sum(1 for b in bits if (b.get("description") or "").strip()),
        "corroborated": len(ev["corroborated"]),
        "checks_passed": len(passed),
        "checks_failed": len(failed),
        "offsets": ev["offsets"],
    }
    return E, W, stats


# ---------- draft vs final ----------

def _spans(bits: list[dict], runtime_sec: int | None) -> list[tuple[int, int]]:
    starts = [b.get("startSec") for b in bits]
    out = []
    for i, s in enumerate(starts):
        if s is None:
            out.append((-1, -1))
            continue
        nxt = next((x for x in starts[i + 1:] if x is not None), runtime_sec or 10**9)
        out.append((s, nxt))
    return out


def diff_bits(draft: list[dict], final: list[dict], runtime_sec: int | None = None) -> dict:
    """
    How much did review change the machine draft? Matches bits by title, then by start time
    (within MATCH_SEC). Unmatched final bits inside one draft bit were split out; unmatched
    draft bits inside one final bit were merged in.
    """
    used: set[int] = set()
    pairs: list[tuple[int, int]] = []
    for fi, f in enumerate(final):
        di = next((i for i, d in enumerate(draft) if i not in used and norm(d["title"]) == norm(f["title"])), None)
        if di is None and f.get("startSec") is not None:
            near = [(abs(d["startSec"] - f["startSec"]), i) for i, d in enumerate(draft)
                    if i not in used and d.get("startSec") is not None and abs(d["startSec"] - f["startSec"]) <= MATCH_SEC]
            di = min(near)[1] if near else None
        if di is not None:
            used.add(di)
            pairs.append((di, fi))

    matched_f = {fi for _, fi in pairs}
    d_spans, f_spans = _spans(draft, runtime_sec), _spans(final, runtime_sec)
    out = {"draftBits": len(draft), "finalBits": len(final), "unchanged": 0, "retitled": 0, "retimed": 0,
           "rewritten": 0, "split": 0, "added": 0, "merged": 0, "removed": 0}
    for di, fi in pairs:
        d, f = draft[di], final[fi]
        same_title = norm(d["title"]) == norm(f["title"])
        same_time = d.get("startSec") is None or f.get("startSec") is None or abs(d["startSec"] - f["startSec"]) <= 5
        out["retitled"] += not same_title
        out["retimed"] += not same_time
        if (d.get("description") or "").strip() and d.get("description") != f.get("description"):
            out["rewritten"] += 1
        out["unchanged"] += same_title and same_time
    for fi, f in enumerate(final):
        if fi in matched_f:
            continue
        s = f.get("startSec")
        inside = s is not None and any(a < s < b for a, b in d_spans)
        out["split" if inside else "added"] += 1
    for di, d in enumerate(draft):
        if di in used:
            continue
        s = d.get("startSec")
        inside = s is not None and any(a < s < b for a, b in f_spans)
        out["merged" if inside else "removed"] += 1
    out["keptPct"] = round(100 * out["unchanged"] / len(draft)) if draft else 0
    return out


# ---------- boundary accuracy (for the pipeline eval) ----------

def boundary_scores(pred: list[int], gold: list[int], tol: int = MATCH_SEC) -> dict:
    """
    Precision/recall of predicted bit starts against gold starts, within `tol` seconds,
    after removing the constant offset between the two timelines.
    """
    if not pred or not gold:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "offset": 0, "pred": len(pred), "gold": len(gold)}

    def count_hits(offset: float) -> int:
        used: set[int] = set()
        hits = 0
        for g in gold:
            cands = [(abs(p - offset - g), i) for i, p in enumerate(pred) if i not in used and abs(p - offset - g) <= tol]
            if cands:
                used.add(min(cands)[1])
                hits += 1
        return hits

    # The offset (walk-on music, album vs video edit) is whichever shift lines up the most
    # boundaries, within 5 minutes; ties go to the smallest shift.
    candidates = {p - g for p in pred for g in gold if abs(p - g) <= 300} | {0}
    offset = max(sorted(candidates, key=abs), key=count_hits)
    hits = count_hits(offset)
    precision, recall = hits / len(pred), hits / len(gold)
    f1 = 2 * precision * recall / (precision + recall) if hits else 0.0
    return {"precision": round(precision, 2), "recall": round(recall, 2), "f1": round(f1, 2),
            "offset": round(offset), "pred": len(pred), "gold": len(gold)}
