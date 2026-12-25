"""Scripted check for `scripts/usage_limits.py`, the usage-limit rules.

Covers the start rules for one stage alone and beside running stages, the
wrap line, the weekly warning, averages, the wait rule, time parsing and the
shared usage file.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ul = load("usage_limits")
el = load("effortlog")


class StartRules(unittest.TestCase):
    def test_alone(self):
        h = ul.holds_alone
        self.assertFalse(h("five_hour", None, None, None))
        self.assertFalse(h("five_hour", 60.0, 90.0, 90.0))   # the 60% minimum
        self.assertTrue(h("five_hour", 60.1, 35.0, None))
        self.assertFalse(h("five_hour", 74.0, 21.0, None))   # lands on 95
        self.assertTrue(h("five_hour", 74.1, 21.0, None))
        self.assertTrue(h("five_hour", 90.0, 0.0, None))     # wrap line, whatever the average
        self.assertFalse(h("five_hour", 79.9, None, None))
        self.assertTrue(h("five_hour", 80.0, None, None))
        self.assertTrue(h("five_hour", 70.0, None, 26.0))    # other models' average
        self.assertFalse(h("weekly", 90.0, 2.0, None))
        self.assertTrue(h("weekly", 90.1, 2.0, None))
        self.assertTrue(h("weekly", 90.0, None, None))
        self.assertTrue(h("weekly", 92.0, 0.0, None))

    def test_beside(self):
        a = ul.allows_beside
        self.assertTrue(a("five_hour", 10.0, None, [None, None], 1))
        self.assertFalse(a("five_hour", 10.0, None, [None] * 3, 2))
        self.assertTrue(a("five_hour", 50.0, 20.0, [20.0, 20.0], 1))   # 90
        self.assertFalse(a("five_hour", 50.1, 20.0, [20.0, 20.0], 1))  # no 95 beside others
        self.assertFalse(a("five_hour", 55.0, 20.0, [20.0, 20.0], 1))  # no 60% minimum either
        self.assertFalse(a("five_hour", 80.0, None, [1.0, 1.0], 1))    # unmeasured model
        self.assertFalse(a("five_hour", 90.0, 0.0, [0.0, 0.0], 1))


class Wrapping(unittest.TestCase):
    def test_wrap_lines_and_latest_reset(self):
        got = ul.wrap_check({"five_hour": {"percent": 90, "resets_at": 200.0},
                             "weekly": {"percent": 92, "resets_at": 900.0}}, now=100.0)
        self.assertEqual((got["windows"], got["resets_at"]), (["five_hour", "weekly"], 900.0))
        self.assertIsNone(ul.wrap_check({"five_hour": {"percent": 89.9, "resets_at": 200.0}}, 100.0))

    def test_a_wrapping_window_with_no_reset_leaves_the_reset_unknown(self):
        got = ul.wrap_check({"five_hour": {"percent": 95, "resets_at": 200.0},
                             "weekly": {"percent": 93, "resets_at": None}}, now=100.0)
        self.assertIsNone(got["resets_at"])
        self.assertIn("5-hour", got["line"])

    def test_a_passed_reset_counts_as_zero(self):
        self.assertIsNone(ul.wrap_check({"five_hour": {"percent": 99, "resets_at": 50.0}}, 100.0))
        self.assertEqual(ul.current({"percent": 99, "resets_at": 50.0}, 100.0),
                         {"percent": 0.0, "resets_at": None})
        self.assertIsNone(ul.current(None, 100.0))

    def test_weekly_warning(self):
        self.assertIsNone(ul.weekly_warning({"percent": 84.9, "resets_at": None}))
        self.assertIsNone(ul.weekly_warning(None))
        text = ul.weekly_warning({"percent": 85.0, "resets_at": None})
        self.assertTrue(text.startswith("weekly limit at 85%"))

    def test_average_and_wait(self):
        samples = [("opus", 20.0), ("opus", 30.0), ("sonnet", 10.0)]
        self.assertEqual((ul.average(samples, "opus"), ul.average(samples)), (25.0, 20.0))
        self.assertIsNone(ul.average(samples, "haiku"))
        self.assertIsNone(ul.average([]))
        self.assertTrue(ul.can_wait(3600.0, 0.0, 3660.0))
        self.assertFalse(ul.can_wait(3601.0, 0.0, 3660.0))   # reset plus the 60 s margin
        self.assertFalse(ul.can_wait(None, 0.0, 3660.0))

    def test_max_wait_seconds(self):
        self.assertEqual(ul.max_wait_seconds({}), 6 * 3600)
        self.assertEqual(ul.max_wait_seconds({"CLAUDE_STAGE_MAX_WAIT_HOURS": "2"}), 7200)
        self.assertEqual(ul.max_wait_seconds({"CLAUDE_STAGE_MAX_WAIT_HOURS": "x"}), 6 * 3600)
        self.assertEqual(ul.max_wait_seconds({"CLAUDE_STAGE_MAX_WAIT_HOURS": "-1"}), 6 * 3600)


class TimesAndFile(unittest.TestCase):
    def test_parse_time(self):
        self.assertEqual(ul.parse_time("1700000000"), 1700000000.0)
        self.assertEqual(ul.parse_time("2023-11-14T22:13:20Z"), 1700000000.0)
        self.assertEqual(ul.parse_time("2023-11-14T22:13:20"), 1700000000.0)  # naive = UTC
        with self.assertRaises(ValueError):
            ul.parse_time("nonsense")
        self.assertEqual(ul.clock_text(None), "an unknown time")
        self.assertEqual(ul.clock_text(1700000000.0), "2023-11-14 22:13 UTC")

    def test_usage_file_round_trip_and_bad_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.json"
            readings = {"five_hour": {"percent": 40.0, "resets_at": 500.0},
                        "weekly": {"percent": 10.0, "resets_at": None}}
            ul.write_usage(path, readings)
            self.assertEqual(ul.read_usage(path), readings)
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["usage.json"])
            path.write_text(json.dumps({"five_hour": {"percent": "x"}, "weekly": {"percent": 5,
                                        "resets_at": 9}, "other": {"percent": 1, "resets_at": 1}}))
            self.assertEqual(ul.read_usage(path), {"weekly": {"percent": 5.0, "resets_at": 9.0}})
            for text in ('{"five_hour"', "[]", ""):
                path.write_text(text)
                self.assertEqual(ul.read_usage(path), {})
            self.assertEqual(ul.read_usage(Path(tmp) / "missing.json"), {})


class InStageCheck(unittest.TestCase):
    """`effortlog.py check` reads the usage and exits 4 to wrap the stage up."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.usage = self.tmp / "usage.json"
        self.marker = self.tmp / "wrap.json"
        self.reset = time.time() + 3600

    def check(self, *argv, env=None, measure=(1000, None)):
        base = {k: v for k, v in os.environ.items()
                if k not in ("PSR_USAGE_FILE", "PSR_WRAP_FILE", "PSR_IGNORE_USAGE",
                             "CLAUDE_STAGE_MAX_WAIT_HOURS")}
        base.update(env or {})
        side = {"side_effect": measure} if isinstance(measure, Exception) else {"return_value": measure}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, base, clear=True), \
                mock.patch.object(el, "measure", **side), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = el.main(["check", *argv])
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue()

    def runner_env(self):
        return {"PSR_USAGE_FILE": str(self.usage), "PSR_WRAP_FILE": str(self.marker)}

    def test_a_file_over_the_wrap_line_exits_4_and_writes_the_marker(self):
        ul.write_usage(self.usage, {"five_hour": {"percent": 91.0, "resets_at": self.reset},
                                    "weekly": {"percent": 40.0, "resets_at": self.reset + 86400}})
        code, out = self.check(env=self.runner_env())
        self.assertEqual(code, 4, out)
        self.assertIn("action=end", out)
        self.assertIn("5-hour limit at 91%", out)
        marker = json.loads(self.marker.read_text(encoding="utf-8"))
        self.assertEqual(marker["windows"], ["five_hour"])
        self.assertEqual(marker["resets_at"], self.reset)

    def test_the_override_ignores_the_file_and_the_flags_but_not_the_breaker(self):
        ul.write_usage(self.usage, {"five_hour": {"percent": 99.0, "resets_at": self.reset}})
        env = {**self.runner_env(), "PSR_IGNORE_USAGE": "1"}
        flags = ("--usage-weekly", "99", "--resets-weekly", str(self.reset))
        code, out = self.check(*flags, env=env)
        self.assertEqual(code, 0, out)
        self.assertNotIn("usage:", out)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.check("--budget", "1", env=env)[0], 3)

    def test_exit_4_beats_the_breaker_and_a_failed_measurement(self):
        ul.write_usage(self.usage, {"weekly": {"percent": 93.0, "resets_at": self.reset}})
        self.assertEqual(self.check("--budget", "1", env=self.runner_env())[0], 4)
        self.assertEqual(self.check(env=self.runner_env(), measure=RuntimeError("no transcript"))[0], 4)

    def test_an_unreadable_usage_file_changes_nothing(self):
        for text in (None, '{"five_hour"', "[]"):
            if text is not None:
                self.usage.write_text(text, encoding="utf-8")
            code, out = self.check(env=self.runner_env())
            self.assertEqual(code, 0, (text, out))
            self.assertFalse(self.marker.exists())

    def test_flags_choose_wait_or_end(self):
        code, out = self.check("--usage-5h", "95", "--resets-5h", str(self.reset))
        self.assertEqual(code, 4)
        self.assertIn("action=wait", out)
        self.assertIn("until=20", out)
        code, out = self.check("--usage-5h", "95", "--resets-5h", str(time.time() + 10 * 3600))
        self.assertEqual(code, 4)
        self.assertIn("action=end", out)

    def test_flags_win_over_the_file_and_the_weekly_warning_is_printed(self):
        ul.write_usage(self.usage, {"five_hour": {"percent": 99.0, "resets_at": self.reset}})
        code, out = self.check("--usage-5h", "20", "--resets-5h", str(self.reset),
                               "--usage-weekly", "86", "--resets-weekly", str(self.reset),
                               env={"PSR_USAGE_FILE": str(self.usage)})
        self.assertEqual(code, 0, out)
        self.assertIn("usage: warning weekly limit at 86%", out)

    def test_a_percent_without_its_reset_is_refused(self):
        self.assertEqual(self.check("--usage-5h", "95")[0], 2)
        self.assertEqual(self.check("--resets-weekly", str(self.reset))[0], 2)


class WaitCommand(unittest.TestCase):
    """`usage_limits.py wait --until T` sleeps past the reset, in short steps."""

    def run_wait(self, until, start=1_000_000.0, env=None, extra=()):
        clock = {"now": start}
        slept = []

        def sleep(seconds):
            slept.append(seconds)
            clock["now"] += seconds

        out = io.StringIO()
        with mock.patch.dict(os.environ, env or {}, clear=True), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            code = ul.main(["wait", "--until", until, *extra], clock=lambda: clock["now"], sleep=sleep)
        return code, clock["now"], slept, out.getvalue()

    def test_for_sleeps_one_piece_and_says_to_go_on(self):
        code, _, slept, _ = self.run_wait("1000900", extra=("--for", "540"))
        self.assertEqual((code, sum(slept)), (3, 540))

    def test_for_ends_when_the_reset_is_reached(self):
        code, _, slept, _ = self.run_wait("1000100", extra=("--for", "540"))
        self.assertEqual((code, sum(slept)), (0, 100 + ul.RESET_MARGIN_SECONDS))

    def test_it_sleeps_until_the_reset_plus_the_margin(self):
        code, ended, slept, out = self.run_wait(str(1_000_000 + 3600))
        self.assertEqual(code, 0)
        self.assertGreaterEqual(ended, 1_000_000 + 3600 + ul.RESET_MARGIN_SECONDS)
        self.assertTrue(slept and all(s <= 60 for s in slept))
        self.assertIn("usage reset reached", out)

    def test_a_past_reset_returns_at_once(self):
        code, _, slept, _ = self.run_wait(str(1_000_000 - 3600))
        self.assertEqual((code, slept), (0, []))

    def test_a_reset_past_the_longest_wait_is_refused(self):
        self.assertEqual(self.run_wait(str(1_000_000 + 10 * 3600))[0], 2)

    def test_a_time_that_cannot_be_read_is_refused(self):
        self.assertEqual(self.run_wait("nonsense")[0], 2)


if __name__ == "__main__":
    unittest.main()
