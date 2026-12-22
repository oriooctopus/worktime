#!/usr/bin/env python3
"""Naming a recorded call after the fact: meeting_untitled and meeting_title.

Run: pytest tests/test_meeting_titles.py
"""

import importlib.util
import json
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

spec = importlib.util.spec_from_file_location(
    "wp", os.path.join(ROOT, "bin", "worktime-probe.py"))
wp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wp)


class MeetingTitles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = wp.MEETINGS
        wp.MEETINGS = os.path.join(self.tmp, "meetings.jsonl")
        rows = [
            {"day": "2026-12-15", "start": 13 * 60 + 32, "end": 14 * 60 + 32,
             "title": "meeting", "app": "us.zoom.xos"},
            {"day": "2026-12-15", "start": 16 * 60 + 31, "end": 17 * 60 + 2,
             "title": "meeting", "app": "us.zoom.xos"},
            {"day": "2026-12-16", "start": 11 * 60, "end": 11 * 60 + 25,
             "title": "Standup"},
            {"day": "2026-12-16", "start": 16 * 60, "end": None,
             "title": "meeting"},
        ]
        with open(wp.MEETINGS, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")

    def tearDown(self):
        wp.MEETINGS = self.saved

    def test_untitled_lists_only_closed_placeholder_calls(self):
        got = wp.untitled_meetings("2026-12-15", "2026-12-16")
        self.assertEqual(
            [(m["day"], m["start"], m["end"], m["minutes"]) for m in got],
            [("2026-12-15", "13:32", "14:32", 60),
             ("2026-12-15", "16:31", "17:02", 31)])

    def test_untitled_respects_the_day_range(self):
        self.assertEqual(wp.untitled_meetings("2026-12-16", "2026-12-16"), [])

    def test_title_names_exactly_the_matching_call(self):
        wp.set_meeting_title("2026-12-15", 16 * 60 + 31, "Oliver / MC")
        rows = [json.loads(l) for l in open(wp.MEETINGS)]
        self.assertEqual([r["title"] for r in rows],
                         ["meeting", "Oliver / MC", "Standup", "meeting"])
        self.assertEqual(rows[1]["app"], "us.zoom.xos")
        self.assertEqual(len(wp.untitled_meetings("2026-12-15", "2026-12-15")), 1)

    def test_title_for_a_call_that_was_not_recorded_raises(self):
        with self.assertRaises(ValueError):
            wp.set_meeting_title("2026-12-15", 9 * 60, "Nothing")
        with self.assertRaises(ValueError):
            wp.set_meeting_title("2026-12-14", 16 * 60 + 31, "Wrong day")


if __name__ == "__main__":
    unittest.main()
