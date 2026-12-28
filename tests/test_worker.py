import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from openxmuscle import execute, worker


def cli(*args, raw=b""):
    return subprocess.run(
        [sys.executable, "-I", "-B", "-m", "openxmuscle", *args],
        input=raw, capture_output=True, check=False, timeout=20,
    )


class WorkerTests(unittest.TestCase):
    def test_worker_decisions(self):
        cases = worker.simulate()["cases"]
        self.assertEqual(len(cases), 43)
        self.assertEqual(list(cases.values()).count("invalid"), 5)
        self.assertEqual(cases["fresh"], "send:first")
        self.assertEqual(cases["stalled"], "suspend:uncertain")
        self.assertEqual(cases["late-writer"], "stop:stale-generation")
        self.assertEqual(cases["accepted"], "reconcile:original-reference")
        self.assertEqual(cases["machine"], "request:human")
        self.assertEqual(cases["verified"], "verify:complete")

    def test_worker_request(self):
        _, request, _ = next(worker.vectors())
        args = ["--engine", "independent", "--scenario", "normal", "--stdin"]
        result = cli(*args, raw=json.dumps(request).encode())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["result"], worker.evaluate(request))
        self.assertEqual(worker.evaluate(request)["effects"], 0)

    def test_invalid_request_fails_closed(self):
        _, request, _ = next(worker.vectors())
        for change in ({"table": "tracking"}, {"edition": True}, {"digest": "stale"},
                       {"extra": 0}, {"state": request["state"] | {"writer": 1}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                worker.evaluate(request | change)

    def test_bad_stdin_is_not_reflected(self):
        for raw in (b'{"secret":0,"secret":1}', b"null", b"[]", b"secret", b"\xff"):
            result = cli("--engine", "independent", "--scenario", "normal", "--stdin", raw=raw)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(result.stdout)
            self.assertNotIn(b"secret", result.stderr)

    def test_data_integrity(self):
        with patch.object(Path, "read_bytes", return_value=b"{}"):
            with self.assertRaises(RuntimeError):
                worker.simulate()


class IndependentTests(unittest.TestCase):
    def test_independent_installation(self):
        result = cli("--engine", "independent", "--scenario", "normal")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["result"], worker.simulate())

    def test_selection_is_explicit(self):
        for args in ([], ["--scenario", "normal"], ["--engine", "foundry", "--scenario", "R12/transfer"],
                     ["--engine", "independent", "--scenario", "R12/transfer"]):
            result = cli(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(result.stdout)
        with self.assertRaises(ValueError):
            execute("other", "normal")
        with self.assertRaises(ValueError):
            execute("foundry", "normal")

    def test_retries(self):
        for case, count, operations in (("duplicate", 2, ["send", "send"]), ("lost", 1, ["send", "lookup"])):
            report = execute("independent", case)
            self.assertEqual(report["evidence"], dict(submissions=count, effects=1, operations=operations))
            self.assertEqual(report["executions"], 1)
            self.assertEqual(report["result"], worker.simulate())

    def test_stale_worker_never_executes(self):
        for case in ("fenced", "rejected"):
            report = execute("independent", case)
            self.assertEqual(report["status"], "blocked")
            self.assertIsNone(report["result"])
            self.assertEqual(report["executions"], 0)

    def test_uncertain_effect_is_not_retried(self):
        for case in ("stale", "uncertain"):
            report = execute("independent", case)
            self.assertEqual(report["status"], "uncertain")
            self.assertEqual(report["evidence"]["operations"], ["send", "lookup"])
            self.assertEqual(report["executions"], 1)
            self.assertIsNone(report["result"])
