"""Scripted check for `scripts/estimates.py` and `effortlog.py usage`.

Builds a throwaway `.plan/` and transcript, and asserts the arithmetic the
skill relies on: ranges summed and taken along the longest `depends` chain,
what is left once stages close, `Actuals:` lines read back into a report, each
streamed message counted once, and calibration staying silent on too few rows.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


est = load("estimates")
el = load("effortlog")

# S1 and S2 both hang off S0 and run in parallel; SF waits on both.
PLAN = """# Demo

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate | estimate |
|---|---|---|---|---|---|---|---|---|
| S0 Keystone | `stage-0-keystone.md` | — | direct | inline | opus | high | auto | 1–2h |
| S1 Parser | `stage-1-parser.md` | S0 | direct | inline | sonnet | med | auto | 2-4h |
| S2 Writer | `stage-2-writer.md` | S0 | direct | inline | sonnet | low | auto | 0.5h |
| SF Plan review | `stage-f-review.md` | S1, S2 | direct | inline | sonnet | med | auto | — |

Plan flags: `merge: manual` · `plan-dir: delete`
"""

LEDGER = """# Demo — build ledger

## Status

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Keystone | done | yes | 2026-10-01 | landed |
| S1 Parser | doing | — | 2026-10-02 | half |
| S2 Writer | skipped | — | — | not needed |
| SF Plan review | todo | — | — | — |

## Notes

### S0 Keystone

Actuals: 2026-10-01T10:00:00Z → 2026-10-01T11:30:00Z · 90 min · tokens in=10 out=200 cache_read=3000 cache_write=400 · subagents=1

### S1 Parser

Actuals: 2026-10-02T09:00:00Z → 2026-10-02T09:30:00Z · 30 min · tokens in=1 out=20 cache_read=300 cache_write=40 · subagents=0
Actuals: 2026-10-02T13:00:00Z → 2026-10-02T14:00:00Z · 60 min · tokens in=2 out=30 cache_read=500 cache_write=60 · subagents=0

### SF Plan review
_(empty)_
"""


def run(module, *argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = module.main(list(argv))
    return code, buf.getvalue()


class PlanTotals(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "PLAN.md").write_text(PLAN, encoding="utf-8")
        (self.dir / "LEDGER.md").write_text(LEDGER, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_ranges(self):
        self.assertEqual(est.parse_range("1–2h"), (1.0, 2.0))
        self.assertEqual(est.parse_range("0.5-1h"), (0.5, 1.0))
        self.assertEqual(est.parse_range("2h"), (2.0, 2.0))
        self.assertIsNone(est.parse_range("—"))
        for bad in ("2-1h", "1-2", "about an hour"):
            with self.assertRaises(est.PlanError):
                est.parse_range(bad)

    def test_summed_and_elapsed(self):
        code, out = run(est, "plan", "--plan-dir", str(self.dir))
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["plan"]["summed"], [3.5, 6.5])
        # Longest chain is S0 -> S1 -> SF; S2 runs beside S1.
        self.assertEqual(data["plan"]["elapsed"], [3.0, 6.0])
        self.assertEqual(data["plan"]["unestimated"], ["SF"])
        self.assertIn("summed 3.5–6.5h · elapsed 3–6h", data["line"])
        # Done and skipped stages drop out of what is left.
        self.assertEqual(data["remaining"]["summed"], [2.0, 4.0])

    def test_missing_column_refused(self):
        (self.dir / "PLAN.md").write_text(PLAN.replace(" estimate |", " note |"), encoding="utf-8")
        code, _ = run(est, "plan", "--plan-dir", str(self.dir))
        self.assertEqual(code, 2)

    def test_report_reads_actuals(self):
        code, out = run(est, "report", "--plan-dir", str(self.dir))
        self.assertEqual(code, 0)
        self.assertIn("| S0 Keystone | done | 1–2h | 1.5h | 3410 | 200 | 1 |", out)
        # Two sessions on S1 are summed, not the last one kept.
        self.assertIn("| S1 Parser | doing | 2-4h | 1.5h | 903 | 50 | 2 |", out)
        self.assertIn("summed 3.0h over 2 measured stage(s)", out)
        self.assertIn("out 250", out)
        self.assertIn("**Not measured:** S2, SF", out)

    def check(self, stage):
        err = io.StringIO()
        with redirect_stderr(err):
            code, out = run(est, "check", "--plan-dir", str(self.dir), "--stage", stage)
        return code, out, err.getvalue()

    def test_check_passes_with_actuals_line(self):
        code, out, _ = self.check("S1")
        self.assertEqual(code, 0)
        self.assertIn("S1: 2 Actuals line(s)", out)

    def test_check_fails_naming_stage_without_line(self):
        code, _, err = self.check("SF")
        self.assertEqual(code, 1)
        self.assertIn("SF has no `Actuals:` line", err)

    def test_check_fails_when_ledger_missing(self):
        (self.dir / "LEDGER.md").unlink()
        code, _, err = self.check("S0")
        self.assertEqual(code, 1)
        self.assertIn("S0 has no", err)

    def test_check_reads_the_stage_own_block(self):
        # S0's line must not satisfy S2, and a waiver must not leak across blocks.
        ledger = LEDGER.replace(
            "### SF Plan review\n_(empty)_",
            "### S2 Writer\nActuals waived: no transcript\n\n### SF Plan review\n_(empty)_",
        )
        (self.dir / "LEDGER.md").write_text(ledger, encoding="utf-8")
        self.assertEqual(self.check("S2")[0], 0)
        self.assertEqual(self.check("SF")[0], 1)

    def test_check_accepts_waiver_with_reason(self):
        ledger = LEDGER.replace("### SF Plan review\n_(empty)_",
                                "### SF Plan review\nActuals waived: ran without a transcript\n")
        (self.dir / "LEDGER.md").write_text(ledger, encoding="utf-8")
        code, out, _ = self.check("SF")
        self.assertEqual(code, 0)
        self.assertIn("Actuals waived -- ran without a transcript", out)

    def test_check_refuses_waiver_without_reason(self):
        ledger = LEDGER.replace("### SF Plan review\n_(empty)_",
                                "### SF Plan review\nActuals waived:\n")
        (self.dir / "LEDGER.md").write_text(ledger, encoding="utf-8")
        self.assertEqual(self.check("SF")[0], 1)

    def test_check_unknown_stage_is_a_usage_error(self):
        self.assertEqual(self.check("S9")[0], 2)


class Usage(unittest.TestCase):
    def test_streamed_message_counted_once(self):
        usage = {"input_tokens": 1, "output_tokens": 50,
                 "cache_read_input_tokens": 100, "cache_creation_input_tokens": 10}
        rows = [
            {"type": "user", "timestamp": "2026-10-01T10:00:00Z"},
            {"type": "assistant", "timestamp": "2026-10-01T10:01:00Z",
             "message": {"id": "m1", "usage": usage}},
            {"type": "assistant", "timestamp": "2026-10-01T10:01:01Z",
             "message": {"id": "m1", "usage": usage}},
            {"type": "assistant", "timestamp": "2026-10-01T10:20:00Z",
             "message": {"id": "m2", "usage": usage}},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            got = el.sum_usage(path)
        self.assertEqual(got["tokens"], {"in": 2, "out": 100, "cache_read": 200, "cache_write": 20})
        self.assertEqual(got["start"], "2026-10-01T10:00:00Z")
        self.assertEqual(got["finish"], "2026-10-01T10:20:00Z")

    def test_actuals_line_round_trips(self):
        line = el.actuals_line({
            "start": "2026-10-01T10:00:00Z", "finish": "2026-10-01T10:20:00Z",
            "elapsed_minutes": 20, "subagents": 2,
            "tokens": {"in": 2, "out": 100, "cache_read": 200, "cache_write": 20},
        })
        m = est.ACTUALS_RE.search(line)
        self.assertIsNotNone(m)
        self.assertEqual((m["min"], m["out"], m["cw"]), ("20", "100", "20"))

    def test_usage_measures_a_named_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / ".claude" / "projects" / "demo"
            folder.mkdir(parents=True)
            (folder / "other.jsonl").write_text("\n".join(json.dumps(r) for r in TRANSCRIPT), encoding="utf-8")
            with mock.patch("pathlib.Path.home", return_value=Path(tmp)), \
                    mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "this-one"}):
                code, out = run(el, "usage", "--session", "other")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual((data["session_id"], data["elapsed_minutes"]), ("other", 20))
        self.assertEqual(data["tokens"]["out"], 70)


# One session's transcript: 20 minutes, two messages.
TRANSCRIPT = [
    {"type": "user", "timestamp": "2026-10-03T08:00:00Z"},
    {"type": "assistant", "timestamp": "2026-10-03T08:05:00Z",
     "message": {"id": "m1", "usage": {"input_tokens": 3, "output_tokens": 30,
                                       "cache_read_input_tokens": 300, "cache_creation_input_tokens": 30}}},
    {"type": "assistant", "timestamp": "2026-10-03T08:20:00Z",
     "message": {"id": "m2", "usage": {"input_tokens": 4, "output_tokens": 40,
                                       "cache_read_input_tokens": 400, "cache_creation_input_tokens": 40}}},
]


class RunnerFill(unittest.TestCase):
    """`report` fills stages with no `Actuals:` line and no waiver from the
    local runner's history: the transcript first, then the runner's times."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "plan"
        self.dir.mkdir()
        (self.dir / "PLAN.md").write_text(PLAN, encoding="utf-8")
        (self.dir / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
        self.home = Path(self.tmp.name) / "home"
        folder = self.home / ".claude" / "projects" / "demo"
        folder.mkdir(parents=True)
        (folder / "sess-s2.jsonl").write_text("\n".join(json.dumps(r) for r in TRANSCRIPT), encoding="utf-8")
        self.history = Path(self.tmp.name) / "history.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def write_history(self, *records):
        self.history.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    def report(self, *extra):
        with mock.patch("pathlib.Path.home", return_value=self.home):
            code, out = run(est, "report", "--plan-dir", str(self.dir), *extra)
        self.assertEqual(code, 0)
        return out

    S2 = {"id": "S2", "session_id": "sess-s2", "started": "2026-10-03T07:59:00Z",
          "finished": "2026-10-03T08:21:00Z", "outcome": "stage-dead", "usage": None}
    SF = {"id": "SF", "session_id": "sess-gone", "started": "2026-10-04T10:00:00Z",
          "finished": "2026-10-04T10:30:00Z", "outcome": "stage-dead",
          "usage": {"input_tokens": 5, "output_tokens": 50,
                    "cache_read_input_tokens": 500, "cache_creation_input_tokens": 5}}

    def test_fills_from_the_transcript_then_the_runner_times(self):
        self.write_history(self.S2, self.SF)
        out = self.report("--runner-history", str(self.history))
        # S2: the transcript's own span and tokens, not the runner's 22 minutes.
        self.assertIn("| S2 Writer | skipped | 0.5h | 0.3h | 777 | 70 | 1 runner |", out)
        # SF: no transcript, so the runner's start and finish and its result usage.
        self.assertIn("| SF Plan review | todo | — | 0.5h | 510 | 50 | 1 runner |", out)
        self.assertIn("summed 3.8h over 4 measured stage(s)", out)
        self.assertIn("out 370", out)
        self.assertIn("**Runner-measured:** S2 (1 from the session transcript); "
                      "SF (1 from the runner's start and finish times)", out)
        self.assertNotIn("Not measured", out)

    def test_no_result_usage_leaves_tokens_blank(self):
        self.write_history({**self.SF, "usage": None})
        out = self.report("--runner-history", str(self.history))
        self.assertIn("| SF Plan review | todo | — | 0.5h | — | — | 1 runner |", out)
        self.assertIn("1 with no token figures", out)
        self.assertIn("**Not measured:** S2", out)

    def test_measured_and_waived_stages_are_left_alone(self):
        ledger = LEDGER.replace("### SF Plan review\n_(empty)_",
                                "### SF Plan review\nActuals waived: transcript unreadable")
        (self.dir / "LEDGER.md").write_text(ledger, encoding="utf-8")
        self.write_history({**self.S2, "id": "S0"}, {**self.SF, "session_id": "sess-other"},
                           {"id": "S2", "session_id": None, "started": "2026-10-03T07:59:00Z"})
        out = self.report("--runner-history", str(self.history))
        self.assertIn("| S0 Keystone | done | 1–2h | 1.5h | 3410 | 200 | 1 |", out)
        self.assertIn("| SF Plan review | todo | — | — | — | — | 0 |", out)
        # A record with no session id fills nothing.
        self.assertIn("| S2 Writer | skipped | 0.5h | — | — | — | 0 |", out)
        self.assertNotIn("Runner-measured", out)
        self.assertIn("**Not measured:** S2, SF", out)

    def test_no_history_changes_nothing(self):
        plain = self.report()
        self.assertEqual(self.report("--runner-history", str(self.history)), plain)
        self.history.write_text("not json\n{\"id\": \"S2\"}\n", encoding="utf-8")
        self.assertEqual(self.report("--runner-history", str(self.history)), plain)
        self.assertIn("**Not measured:** S2, SF", plain)

    def test_sessions_older_than_the_plan_are_skipped(self):
        # The history is kept per plan branch name: a session that started
        # before this plan's PLAN.md was committed belongs to an older plan.
        git = ["git", "-C", str(self.dir), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        import subprocess
        subprocess.run(["git", "-C", str(self.dir), "init", "-q"], check=True)
        subprocess.run([*git, "add", "PLAN.md"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "plan"], check=True,
                       env={**os.environ, "GIT_COMMITTER_DATE": "2026-10-03T12:00:00Z"})
        self.write_history(self.S2, self.SF)
        out = self.report("--runner-history", str(self.history))
        self.assertIn("**Runner-measured:** SF (", out)
        self.assertIn("**Not measured:** S2", out)


class Calibrate(unittest.TestCase):
    def write_log(self, rows):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".ndjson", delete=False, encoding="utf-8")
        tmp.write("\n".join(json.dumps(r) for r in rows))
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)
        return tmp.name

    def test_too_few_rows_says_nothing(self):
        log = self.write_log([{"source": "stage-run", "estimate": "1-2h", "elapsed_minutes": 90}])
        _, out = run(est, "calibrate", "--log", log)
        data = json.loads(out)
        self.assertIsNone(data["factor"])
        self.assertEqual(data["scale_line"], "Estimate scale: 1")

    def stages(self, prefix, estimate, minutes, **extra):
        return [
            {"source": "stage-run", "target": f"{prefix}/S{i}", "estimate": estimate,
             "elapsed_minutes": m, "outcome": "stage-done", **extra}
            for i, m in enumerate(minutes)
        ]

    def test_scale_is_undone(self):
        # Judged 2-4h (midpoint 3h), scaled by 0.5 to 1-2h, took 30 min: the
        # ratio to the anchors is 1/6, not the 1/3 the logged range shows.
        log = self.write_log(self.stages("p", "1-2h", (30, 30, 30), estimate_scale=0.5))
        data = json.loads(run(est, "calibrate", "--log", log)[1])
        self.assertEqual(data["factor"], 0.17)
        self.assertEqual(data["scale_line"], "Estimate scale: 0.17")

    def test_factor_settles_across_plans(self):
        # Every stage is judged 2-4h and takes 36 min, 0.2x the midpoint. Each
        # plan applies the factor the one before it left; it must stay 0.2.
        rows, scale = [], 1.0
        for plan in range(5):
            rng = f"{2 * scale:g}-{4 * scale:g}h"
            rows += self.stages(f"p{plan}", rng, (36, 36, 36), estimate_scale=scale)
            scale = json.loads(run(est, "calibrate", "--log", self.write_log(rows))[1])["factor"]
            self.assertEqual(scale, 0.2)

    def test_rows_without_a_usable_scale_are_set_aside(self):
        rows = self.stages("old", "1-3h", (6, 6, 6, 6))
        rows += self.stages("bad", "1-3h", (6, 6), estimate_scale=0)
        rows += self.stages("new", "1-3h", (120, 120, 120), estimate_scale=1)
        data = json.loads(run(est, "calibrate", "--log", self.write_log(rows))[1])
        self.assertEqual((data["rows"], data["unscaled"], data["factor"]), (3, 6, 1.0))
        self.assertIn("6 stage(s) logged without an estimate scale were set aside", data["line"])

    def test_log_row_carries_the_scale(self):
        log = self.write_log([])
        with mock.patch.dict(os.environ, {"CLAUDE_EFFORT_LOG": log, "CLAUDE_CODE_SESSION_ID": ""}):
            run(el, "log", "--source", "stage-run", "--target", "p/S0", "--estimate", "0.1-0.2h",
                "--estimate-scale", "0.4", "--outcome", "stage-done")
        row = json.loads(Path(log).read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(row["estimate_scale"], 0.4)

    def test_median_ratio(self):
        rows = [
            {"source": "stage-run", "target": f"p/S{i}", "estimate": "1-3h",
             "elapsed_minutes": m, "outcome": "stage-done", "estimate_scale": 1}
            for i, m in enumerate((60, 120, 240))
        ]
        rows.append({"source": "work-issue", "target": "9", "estimate": "1-3h",
                     "elapsed_minutes": 999, "outcome": "merged"})
        rows.append({"source": "stage-run", "target": "p/S8", "estimate": None,
                     "elapsed_minutes": 999, "outcome": "stage-done"})
        # Unfinished: never counted, however long it ran.
        rows.append({"source": "stage-run", "target": "p/S9", "estimate": "1-3h",
                     "elapsed_minutes": 999, "outcome": "stage-doing"})
        _, out = run(est, "calibrate", "--log", self.write_log(rows))
        data = json.loads(out)
        self.assertEqual(data["rows"], 3)
        self.assertEqual(data["factor"], 1.0)

    def test_resumed_stage_summed(self):
        # Two sessions of one stage (60 + 60 min) against one 1-3h estimate.
        rows = [
            {"source": "stage-run", "target": "p/S0", "estimate": "1-3h",
             "elapsed_minutes": 60, "outcome": "stage-doing"},
            {"source": "stage-run", "target": "p/S0", "estimate": "1-3h",
             "elapsed_minutes": 60, "outcome": "stage-done", "estimate_scale": 1},
        ] + [
            {"source": "stage-run", "target": f"p/S{i}", "estimate": "1-3h",
             "elapsed_minutes": 120, "outcome": "stage-done", "estimate_scale": 1}
            for i in (1, 2)
        ]
        _, out = run(est, "calibrate", "--log", self.write_log(rows))
        data = json.loads(out)
        self.assertEqual((data["rows"], data["factor"]), (3, 1.0))

    def test_no_log(self):
        with mock.patch.dict(os.environ, {"CLAUDE_EFFORT_LOG": ""}):
            _, out = run(est, "calibrate")
        self.assertEqual(json.loads(out)["rows"], 0)


if __name__ == "__main__":
    unittest.main()
