import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

import agentrun

PY = sys.executable


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = agentrun.main(argv)
    return rc, out.getvalue(), err.getvalue()


def call(*cmd, **opts):
    args = ["--json"]
    if "timeout" in opts:
        args += ["--timeout", str(opts["timeout"])]
    if "max_bytes" in opts:
        args += ["--max-bytes", str(opts["max_bytes"])]
    return run(args + ["--", *cmd])


class TestEnvelope(unittest.TestCase):
    def test_success_envelope(self):
        rc, out, _ = call(PY, "-c", "print('hello')")
        self.assertEqual(rc, 0)
        env = json.loads(out)
        self.assertEqual(env["class"], "ok")
        self.assertEqual(env["stdout"], "hello\n")
        self.assertFalse(env["timed_out"])
        self.assertIn("duration_ms", env)

    def test_exit_code_passthrough_and_class(self):
        rc, out, _ = call(PY, "-c", "import sys; sys.exit(3)")
        self.assertEqual(rc, 3)
        self.assertEqual(json.loads(out)["class"], "error")

    def test_usage_class_for_exit_2(self):
        rc, out, _ = call(PY, "-c", "import sys; sys.exit(2)")
        self.assertEqual(rc, 2)
        self.assertEqual(json.loads(out)["class"], "usage")

    def test_missing_command_is_127(self):
        rc, out, _ = call("definitely-not-a-command-xyz")
        self.assertEqual(rc, 127)
        self.assertEqual(json.loads(out)["class"], "not-found")

    def test_stderr_is_captured(self):
        rc, out, _ = call(PY, "-c", "import sys; sys.stderr.write('bad')")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["stderr"], "bad")

    def test_timeout_returns_124_and_kills(self):
        rc, out, _ = call(PY, "-c", "import time; time.sleep(30)",
                          timeout=0.4, max_bytes=500)
        self.assertEqual(rc, 124)
        env = json.loads(out)
        self.assertTrue(env["timed_out"])
        self.assertEqual(env["class"], "timeout")

    def test_stdout_truncated_flag(self):
        rc, out, _ = call(PY, "-c", "print('A' * 500)", max_bytes=32)
        self.assertEqual(rc, 0)
        env = json.loads(out)
        self.assertTrue(env["stdout_truncated"])
        self.assertLessEqual(len(env["stdout"]), 32)
        self.assertEqual(env["stdout_bytes"], 501)

    def test_truncation_keeps_utf8_valid(self):
        rc, out, _ = call(PY, "-c", "print('中文' * 50)", max_bytes=17)
        env = json.loads(out)
        self.assertEqual(rc, 0)
        self.assertTrue(env["stdout_truncated"])
        self.assertIn("中", env["stdout"])


class TestUsage(unittest.TestCase):
    def test_no_command_exits_2(self):
        rc, out, _ = run(["--json", "--"])
        self.assertEqual(rc, 2)
        self.assertEqual(json.loads(out)["class"], "usage")

    def test_tiny_budget_exits_2(self):
        rc, out, _ = run(["--json", "--max-bytes", "4", "--", PY, "-c", "print(1)"])
        self.assertEqual(rc, 2)

    def test_without_json_flag_still_runs(self):
        rc, out, err = run(["--", PY, "-c", "print('plain')"])
        self.assertEqual(rc, 0)
        self.assertIn("plain", out)

    def test_command_after_double_dash_is_not_eaten(self):
        rc, out, _ = call(PY, "-c", "print('--flag stays')")
        self.assertEqual(rc, 0)
        self.assertIn("--flag stays", json.loads(out)["stdout"])


if __name__ == "__main__":
    unittest.main()
