#!/usr/bin/env python3
"""Tests for telling the work Slack workspace from a personal one.

The focus log names the app, and one Slack window holds both workspaces. The
workspace in front comes from the client's console log, where every
navigation line carries the team id it happened in. These pin the parse, the
durable timeline that outlives the log's rotation, and the credit rule: Slack
counts only while a work workspace is in front, and so do sends.

Run: pytest tests/test_slack_workspace.py
"""

import importlib.util
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

spec = importlib.util.spec_from_file_location(
    "wp", os.path.join(ROOT, "bin", "worktime-probe.py"))
wp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wp)

DAY = "2026-12-21"
WORK = "T038H14JA"
HOME = "T0CU29W2597"
SLACK = wp.SLACK_BUNDLE


def nav(t, team, trigger="NAVIGATION"):
    # Verbatim shape from ~/Library/Application Support/Slack/logs/default/.
    return (f"[12/21/26, {t}:977] info: [NAVIGATE-LISTENERS] ({team}) Starting"
            f" navigation listeners for triggerType {trigger} \n"
            f"[12/21/26, {t}:978] info: [NAVIGATE-LISTENERS] ({team})"
            " Navigation listeners complete without errors \n")


def send(t, team):
    return (f"[12/21/26, {t}:833] info: [API-Q] ({team}) d41f3295-1.833"
            " chat.postMessage called with reason: webapp_message_send \n")


class WorkspaceCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        self.logdir = os.path.join(d, "slack")
        os.makedirs(self.logdir)
        self.saved = {k: getattr(wp, k) for k in (
            "SLACK_LOG_DIR", "SLACK_LOG", "SLACK_TEAMS_LOG",
            "SLACK_TEAMS_CURSOR", "FOCUS_DIR", "PRESENCE_PATH",
            "_SLACK_WORK_TEAMS")}
        wp.SLACK_LOG_DIR = self.logdir
        wp.SLACK_LOG = os.path.join(self.logdir, "webapp-console.log")
        wp.SLACK_TEAMS_LOG = os.path.join(d, "slack-teams.jsonl")
        wp.SLACK_TEAMS_CURSOR = os.path.join(d, "slack-teams-cursor.json")
        wp.FOCUS_DIR = os.path.join(d, "focus")
        os.makedirs(wp.FOCUS_DIR)
        wp.PRESENCE_PATH = os.path.join(d, "presence.json")
        wp._SLACK_WORK_TEAMS = {WORK}
        wp._slack_teams_cache.clear()
        wp._slack_log_state.clear()

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(wp, k, v)
        wp._slack_teams_cache.clear()
        wp._slack_log_state.clear()
        self.tmp.cleanup()

    def log(self, text, name="webapp-console.log"):
        with open(os.path.join(self.logdir, name), "a") as fh:
            fh.write(text)

    def focus(self, rows):
        with open(os.path.join(wp.FOCUS_DIR, f"{DAY}.jsonl"), "a") as fh:
            for t, bundle, idle in rows:
                fh.write(json.dumps({"day": DAY, "t": t, "bundle": bundle,
                                     "app": "Slack", "idle": idle}) + "\n")

    def team_at(self, hms):
        base = datetime.strptime(DAY, "%Y-%m-%d").replace(tzinfo=wp.LOCAL)
        h, m, s = (int(x) for x in hms.split(":"))
        return wp.slack_team_at(
            (base + timedelta(hours=h, minutes=m, seconds=s)).timestamp())

    def credited(self):
        return [d.strftime("%H:%M:%S") for d in wp.focus_for(DAY)]


class TestTimeline(WorkspaceCase):
    def test_the_newest_navigation_names_the_workspace_in_front(self):
        self.log(nav("09:41:00", HOME, "TEAM_SWITCH")
                 + nav("09:57:42", WORK, "TEAM_SWITCH")
                 + nav("10:01:36", WORK))
        self.assertIsNone(self.team_at("09:00:00"))
        self.assertEqual(self.team_at("09:50:00"), HOME)
        self.assertEqual(self.team_at("10:30:00"), WORK)

    def test_launch_mounts_do_not_say_which_workspace_is_shown(self):
        # Every workspace mounts at launch, the personal one last here, and
        # the work one is still the one on screen.
        self.log(nav("10:00:00", WORK, "TEAM_SWITCH")
                 + nav("10:01:29", WORK, "CLIENT_MOUNT")
                 + nav("10:01:30", HOME, "CLIENT_MOUNT"))
        self.assertEqual(self.team_at("10:02:00"), WORK)

    def test_switches_survive_the_log_rotating_away(self):
        self.log(nav("15:12:22", HOME, "TEAM_SWITCH"))
        self.assertEqual(self.team_at("15:30:00"), HOME)
        # Rotation: the live file is renamed and a fresh one starts. Here the
        # old content is gone entirely, as it is a day later.
        os.remove(wp.SLACK_LOG)
        wp._slack_teams_cache.clear()
        self.log(nav("17:12:34", WORK, "TEAM_SWITCH"))
        self.assertEqual(self.team_at("15:30:00"), HOME)
        self.assertEqual(self.team_at("17:20:00"), WORK)

    def test_rotation_finishes_the_renamed_file_then_reads_the_new_one(self):
        self.log(nav("12:00:00", WORK, "TEAM_SWITCH"))
        wp.slack_team_rows()
        # Written after the last read, then rotated before the next one.
        self.log(nav("12:24:40", HOME, "TEAM_SWITCH"))
        os.rename(wp.SLACK_LOG, os.path.join(self.logdir, "webapp-console1.log"))
        self.log(nav("12:28:06", WORK, "TEAM_SWITCH"))
        wp._slack_teams_cache.clear()
        self.assertEqual(self.team_at("12:25:00"), HOME)
        self.assertEqual(self.team_at("12:30:00"), WORK)

    def test_a_reread_does_not_duplicate_the_record(self):
        self.log(nav("12:00:00", WORK, "TEAM_SWITCH")
                 + nav("12:24:40", HOME, "TEAM_SWITCH"))
        wp.slack_team_rows()
        os.remove(wp.SLACK_TEAMS_CURSOR)
        wp._slack_teams_cache.clear()
        wp.slack_team_rows()
        with open(wp.SLACK_TEAMS_LOG) as fh:
            self.assertEqual(len([l for l in fh if l.strip()]), 2)


class TestCredit(WorkspaceCase):
    def test_slack_in_the_personal_workspace_earns_nothing(self):
        self.log(nav("14:00:00", HOME, "TEAM_SWITCH"))
        self.focus([("14:14:00", SLACK, 0), ("14:14:30", SLACK, 0)])
        self.assertEqual(self.credited(), [])

    def test_slack_in_the_work_workspace_still_counts(self):
        self.log(nav("14:00:00", WORK, "TEAM_SWITCH"))
        self.focus([("14:14:00", SLACK, 0)])
        self.assertEqual(self.credited(), ["14:14:00"])

    def test_switching_to_work_inside_slack_is_an_activation(self):
        # The app never changes, so without the workspace in the key the
        # switch would be a repeat row and earn nothing.
        self.log(nav("14:00:00", HOME, "TEAM_SWITCH")
                 + nav("14:20:00", WORK, "TEAM_SWITCH"))
        self.focus([("14:14:00", SLACK, 0), ("14:20:10", SLACK, 0)])
        self.assertEqual(self.credited(), ["14:20:10"])

    def test_off_when_no_work_teams_are_configured(self):
        wp._SLACK_WORK_TEAMS = set()
        self.log(nav("14:00:00", HOME, "TEAM_SWITCH"))
        self.focus([("14:14:00", SLACK, 0)])
        self.assertEqual(self.credited(), ["14:14:00"])

    def test_before_any_recorded_switch_slack_counts_as_before(self):
        self.log(nav("18:00:00", HOME, "TEAM_SWITCH"))
        self.focus([("14:14:00", SLACK, 0)])
        self.assertEqual(self.credited(), ["14:14:00"])


class TestSends(WorkspaceCase):
    def test_a_send_into_the_personal_workspace_is_not_work(self):
        self.log(send("12:00:00", WORK) + send("16:02:00", HOME))
        got = wp.last_slack_send(DAY)
        self.assertEqual(got.strftime("%H:%M:%S"), "12:00:00")


if __name__ == "__main__":
    unittest.main()
