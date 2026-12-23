#!/usr/bin/env python3
"""Tests for the dataset checks. Run: python3 scripts/test_catalog.py"""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from catalog_lib import boundary_scores, diff_bits, evidence_report, validate  # noqa: E402

COMEDIANS = {"c": {"id": "c", "name": "C"}}


def bit(order, start, title=None, **kw):
    return {"order": order, "title": title or f"Bit number {order}", "description": "A premise in our own words.",
            "keywords": ["one", "two", "three"], "startSec": start, "timePrecision": "exact", "source": "subtitles", **kw}


def special(**kw):
    s = {"slug": "s", "title": "S", "comedianId": "c", "platform": "Netflix", "year": 2024, "runtimeMin": 60,
         "watchUrl": "https://x", "status": "draft", "sources": [{"kind": "subtitles"}], "review": {"checks": []},
         "bits": [bit(i, (i - 1) * 300) for i in range(1, 11)]}
    s.update(kw)
    return s


def passing_checks(s):
    return [{"bit": b["order"], "title": b["title"], "listedSec": b["startSec"], "actualSec": b["startSec"], "ok": True}
            for b in s["bits"][:3]]


class Validate(unittest.TestCase):
    def test_clean_draft_has_no_errors(self):
        E, W, _ = validate(special(), COMEDIANS, "s")
        self.assertEqual(E, [])

    def test_times_must_go_up(self):
        s = special()
        s["bits"][4]["startSec"] = 100
        E, _, _ = validate(s, COMEDIANS)
        self.assertTrue(any("not after the bit before" in e for e in E))

    def test_quote_in_description_is_an_error(self):
        s = special()
        s["bits"][0]["description"] = 'He says "the punchline".'
        E, _, _ = validate(s, COMEDIANS)
        self.assertTrue(any("quote" in e for e in E))

    def test_unknown_comedian(self):
        E, _, _ = validate(special(comedianId="nobody"), COMEDIANS)
        self.assertTrue(any("isn't in data/comedians.json" in e for e in E))

    def test_time_past_the_end(self):
        s = special()
        s["bits"][-1]["startSec"] = 3700
        E, _, _ = validate(s, COMEDIANS)
        self.assertTrue(any("after the special ends" in e for e in E))

    def test_publish_needs_spot_checks(self):
        s = special()
        E, _, _ = validate(s, COMEDIANS, for_publish=True)
        self.assertTrue(any("spot checks passed" in e for e in E))
        s["review"]["checks"] = passing_checks(s)
        E, _, _ = validate(s, COMEDIANS, for_publish=True)
        self.assertEqual(E, [])

    def test_check_goes_stale_when_the_time_changes(self):
        s = special()
        s["review"]["checks"] = passing_checks(s)
        s["bits"][0]["startSec"] = 10
        E, _, _ = validate(s, COMEDIANS, for_publish=True)
        self.assertTrue(any("2 of 3 spot checks" in e for e in E))

    def test_failed_check_blocks_publish(self):
        s = special()
        s["review"]["checks"] = passing_checks(s) + [
            {"bit": 5, "title": s["bits"][4]["title"], "listedSec": 1200, "actualSec": 1300, "ok": False}]
        E, _, _ = validate(s, COMEDIANS, for_publish=True)
        self.assertTrue(any("failed" in e for e in E))

    def test_publish_needs_descriptions(self):
        s = special()
        s["review"]["checks"] = passing_checks(s)
        s["bits"][6]["description"] = ""
        E, W, _ = validate(s, COMEDIANS)
        self.assertEqual(E, [])  # fine in a draft
        E, _, _ = validate(s, COMEDIANS, for_publish=True)
        self.assertTrue(any("no description" in e for e in E))


class Evidence(unittest.TestCase):
    def test_constant_offset_still_agrees_and_drift_is_flagged(self):
        bits = [bit(i, s, evidence={"album": s, "subtitles": s + 40}) for i, s in enumerate([0, 300, 600, 900, 1200], 1)]
        bits[4]["evidence"]["subtitles"] = 1200 + 40 + 90  # an album edit: 90s extra on video
        r = evidence_report(bits)
        self.assertEqual(r["offsets"], {"subtitles−album": 40})
        self.assertEqual(r["corroborated"], {1, 2, 3, 4})
        self.assertEqual([(d[0], d[3]) for d in r["disagree"]], [(5, 90)])


class Diff(unittest.TestCase):
    def test_counts_edits(self):
        draft = [bit(1, 0, "Airport line"), bit(2, 300, "Parents chat"), bit(3, 400, "Tiny bit"), bit(4, 900, "Zoo trip")]
        final = copy.deepcopy(draft)
        final[1]["title"] = "Group chat with parents"            # retitled (matched by time)
        del final[2]                                              # merged into bit 2
        final.append(bit(9, 1100, "New closer"))                 # split out of bit 4
        final.append(bit(9, 4000, "Encore"))                     # added: outside every draft bit
        d = diff_bits(draft, final, runtime_sec=3600)
        self.assertEqual((d["unchanged"], d["retitled"], d["merged"]), (2, 1, 1))
        self.assertEqual((d["split"], d["added"]), (1, 1))


class Boundaries(unittest.TestCase):
    def test_perfect_with_offset(self):
        gold = [0, 300, 600, 900]
        r = boundary_scores([g + 35 for g in gold], gold)
        self.assertEqual((r["precision"], r["recall"], r["offset"]), (1.0, 1.0, 35))

    def test_missed_and_extra(self):
        r = boundary_scores([0, 300, 450, 1500], [0, 300, 600, 900])
        self.assertEqual((r["precision"], r["recall"]), (0.5, 0.5))


if __name__ == "__main__":
    unittest.main(verbosity=1)
