#!/usr/bin/env python3
"""
How good is the automatic bit splitter? Grade it against comedians' own album track lists.

For every special in the catalog that has an album source, the album's track starts are the
gold boundaries (the comedian chose them). The LLM then splits the same special from its
subtitles *without* seeing the album titles, and we score its start times against the album:

    precision  share of the LLM's bits that match an album track start (±30s, after offset)
    recall     share of album tracks the LLM found
    F1         the two combined

Pass bar: average F1 ≥ 0.70. If it passes, a subtitle-only draft (no album) is a good enough
skeleton to review and publish. If not, specials without albums need watch notes or more review.

Needs the OpenSubtitles keys and an LLM (local Ollama by default). Run it once per model to compare
models: LLM_MODEL=gpt-oss:20b python3 evals/eval_bit_splits.py. To grade some other bit list instead
(YouTube comments, your notes …) without any keys:
    python3 evals/eval_bit_splits.py --pred <slug> path/to/bits.json

Results are saved to evals/results/bit_splits_<date>_<model>.json for the build log.
"""
import json
import os
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from catalog_lib import ROOT, all_specials, boundary_scores, comedians_by_id, save_json, today  # noqa: E402

PASS_F1 = 0.70


def gold_starts(special: dict) -> list[int] | None:
    import fetch_album_bits as albums
    ref = next((s["ref"] for s in special.get("sources", []) if s["kind"] == "album"), None)
    if not ref:
        return None
    return [b["startSec"] for b in albums.album_bits(int(ref.split(":")[1]))]


def blind_llm_starts(comedian: str, title: str) -> list[int] | None:
    import subtitle_bits as subs
    from split_bits_llm import split_into_bits
    sub = subs.find_subtitle(comedian, title)
    if not sub:
        return None
    cues = subs.parse_srt(subs.download_srt(sub["files"][0]["file_id"]))
    return [b["startSec"] for b in split_into_bits(cues, comedian, title, hint_titles=None)]


def main() -> None:
    comedians = comedians_by_id()
    rows = []
    if len(sys.argv) == 4 and sys.argv[1] == "--pred":
        slug, path = sys.argv[2], sys.argv[3]
        special = next(s for s in all_specials() if s["slug"] == slug)
        data = json.loads(Path(path).read_text())
        pred = [b["startSec"] for b in (data["bits"] if isinstance(data, dict) else data) if b.get("startSec") is not None]
        rows.append({"slug": slug, "method": f"file:{Path(path).name}", **boundary_scores(pred, gold_starts(special))})
    else:
        from split_bits_llm import llm_name, llm_ready
        need = ["OPENSUBTITLES_API_KEY", "OPENSUBTITLES_USERNAME", "OPENSUBTITLES_PASSWORD"]
        if not all(os.environ.get(k) for k in need):
            sys.exit("Set " + ", ".join(need) + " (or use --pred).")
        ok, fix = llm_ready()
        if not ok:
            sys.exit(f"The LLM can't run: {fix}.")
        method = f"llm-from-subtitles ({llm_name()})"
        for s in all_specials():
            gold = gold_starts(s)
            if not gold:
                continue
            name = comedians[s["comedianId"]]["name"]
            pred = blind_llm_starts(name, s["title"])
            if pred is None:
                print(f"  – {s['slug']}: no subtitles")
                continue
            rows.append({"slug": s["slug"], "method": method, **boundary_scores(pred, gold)})

    for r in rows:
        print(f"{r['slug']:32} P {r['precision']:.2f}  R {r['recall']:.2f}  F1 {r['f1']:.2f}  "
              f"bits {r['pred']} vs album {r['gold']}  offset {r['offset']:+d}s")
    if not rows:
        sys.exit("Nothing to grade: no specials with both an album and subtitles.")
    avg = round(statistics.mean(r["f1"] for r in rows), 2)
    print(f"\nAverage F1 {avg:.2f} over {len(rows)} specials · pass bar {PASS_F1:.2f} · {'PASS' if avg >= PASS_F1 else 'FAIL'}")
    tag = re.sub(r"[^a-z0-9]+", "-", rows[0]["method"].lower()).strip("-")
    save_json(ROOT / "evals" / "results" / f"bit_splits_{today()}_{tag}.json", {"date": today(), "passF1": PASS_F1, "avgF1": avg, "rows": rows})


if __name__ == "__main__":
    main()
