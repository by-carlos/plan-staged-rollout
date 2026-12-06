"""The driver's login check: a token saved at Windows user scope reaches the
stage sessions, and only when they would not be logged in without it.

The launcher is faked by replacing `subprocess.run`, so the tests run the same
on every platform and never read a real registry or a real login.

Run: python3 -m unittest discover -s skills/staged-rollout/tests
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prl = load("plan_run_local")

SECRET = "sk-test-do-not-print"
LAUNCHER = ["/fake/claude"]
CONF = {"launcher": "claude"}


def fake_run(logged_in_with):
    """A `subprocess.run` for the launcher: a good version, and a login that
    holds only when the environment carries `logged_in_with` (None: never)."""
    def run(cmd, **kwargs):
        if cmd[1:] == ["--version"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="2.1.300 (Claude Code)\n", stderr="")
        env = kwargs.get("env") or {}
        ok = logged_in_with is not None and env.get(prl.TOKEN_VAR) == logged_in_with
        body = json.dumps({"loggedIn": ok})
        return subprocess.CompletedProcess(cmd, 0 if ok else 1, stdout=body, stderr="")
    return run


class LoginCheck(unittest.TestCase):
    def check(self, env, reader, logged_in_with=None, always_in=False):
        run = (lambda cmd, **kw: subprocess.CompletedProcess(
            cmd, 0, stdout=json.dumps({"loggedIn": True}) if cmd[1:] == ["auth", "status"]
            else "2.1.300 (Claude Code)\n", stderr="")) if always_in else fake_run(logged_in_with)
        with mock.patch.object(prl.shutil, "which", return_value=LAUNCHER[0]), \
                mock.patch.object(prl.subprocess, "run", side_effect=run):
            return prl.check_launcher(CONF, env, token_reader=reader)

    def test_already_logged_in_never_reads_the_token(self):
        reader = mock.Mock(return_value=SECRET)
        problem, _launcher, env, login = self.check({}, reader, always_in=True)
        self.assertIsNone(problem)
        self.assertEqual(login, "session")
        self.assertNotIn(prl.TOKEN_VAR, env)
        reader.assert_not_called()

    def test_user_scope_token_logs_the_stages_in(self):
        base = {"PATH": "x"}
        problem, _launcher, env, login = self.check(base, lambda: SECRET, logged_in_with=SECRET)
        self.assertIsNone(problem)
        self.assertEqual(login, "user-scope")
        self.assertEqual(env[prl.TOKEN_VAR], SECRET)
        self.assertNotIn(prl.TOKEN_VAR, base, "the caller's environment is left alone")

    def test_no_token_anywhere_is_not_logged_in(self):
        problem, _launcher, env, login = self.check({}, lambda: None)
        self.assertEqual(problem[0], "not-logged-in")
        self.assertEqual(login, "none")
        self.assertNotIn(prl.TOKEN_VAR, env)

    def test_a_token_that_does_not_log_in_is_not_used(self):
        problem, _launcher, env, _login = self.check({}, lambda: "stale", logged_in_with=SECRET)
        self.assertEqual(problem[0], "not-logged-in")
        self.assertNotIn(prl.TOKEN_VAR, env)

    def test_a_wrapper_keeps_its_own_login(self):
        reader = mock.Mock(return_value=SECRET)
        problem, _launcher, _env, _login = self.check({"CLAUDE_STAGE_LAUNCHER": "wrap"}, reader,
                                                      logged_in_with=SECRET)
        self.assertEqual(problem[0], "not-logged-in")
        reader.assert_not_called()

    def test_a_token_already_in_the_session_is_not_replaced(self):
        reader = mock.Mock(return_value=SECRET)
        problem, _launcher, _env, _login = self.check({prl.TOKEN_VAR: "other"}, reader,
                                                      logged_in_with=SECRET)
        self.assertEqual(problem[0], "not-logged-in")
        reader.assert_not_called()

    def test_the_token_is_never_printed(self):
        out = io.StringIO()
        with mock.patch.object(prl, "user_scope_token", return_value=SECRET), \
                mock.patch.object(prl.shutil, "which", return_value=LAUNCHER[0]), \
                mock.patch.object(prl.subprocess, "run", side_effect=fake_run(SECRET)), \
                mock.patch.dict(os.environ, {}, clear=True), contextlib.redirect_stdout(out):
            code = prl.cmd_login(mock.Mock())
        self.assertEqual(code, 0)
        self.assertIn("LOGIN: user-scope", out.getvalue())
        self.assertNotIn(SECRET, out.getvalue())

    def test_a_failed_check_prints_no_token_either(self):
        out = io.StringIO()
        with mock.patch.object(prl, "user_scope_token", return_value=SECRET), \
                mock.patch.object(prl.shutil, "which", return_value=LAUNCHER[0]), \
                mock.patch.object(prl.subprocess, "run", side_effect=fake_run(None)), \
                mock.patch.dict(os.environ, {}, clear=True), contextlib.redirect_stdout(out):
            code = prl.cmd_login(mock.Mock())
        self.assertEqual(code, 1)
        self.assertIn("LOGIN: not-logged-in", out.getvalue())
        self.assertNotIn(SECRET, out.getvalue())

    @unittest.skipIf(os.name == "nt", "reads the real registry on Windows")
    def test_other_platforms_read_nothing(self):
        self.assertIsNone(prl.user_scope_token())


if __name__ == "__main__":
    unittest.main()
