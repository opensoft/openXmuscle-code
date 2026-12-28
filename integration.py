"""Check the installed dependency graph via the public assembly entry point."""

import json
from pathlib import Path
import subprocess
import sys
import unittest


def replay(engine, scenario):
    command = [sys.executable, "-I", "-B", str(Path(__file__).with_name("run.py")),
               "--engine", engine, "--scenario", scenario]
    result = subprocess.run(command, capture_output=True, check=True, timeout=120)
    return json.loads(result.stdout)


class AssemblyTests(unittest.TestCase):
    def test_transfer_matches_independent(self):
        result = replay("foundry", "R12/transfer")
        self.assertEqual(result["result"], replay("independent", "normal")["result"])
        self.assertEqual(result["executions"], 1)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["result"]["cases"]), 43)
        self.assertEqual(result["evidence"]["decisions"], ["reserved", "delivered", "accepted"])

    def test_complete_inventory(self):
        code = Path(__file__).resolve().parent
        sys.path.insert(0, str(code))
        sys.path.insert(0, str(code / "src"))
        from run import load_foundry
        from openxmuscle import execute

        reader = load_foundry()
        observed = set()
        for sample, _ in reader.collect():
            key = sample["case"] + "/" + sample["variant"]
            report = execute("foundry", key, foundry=reader)
            if key == "R12/transfer":
                self.assertEqual(report["executions"], 1)
            else:
                self.assertEqual(report["executions"], 0, key)
                self.assertIsNone(report["result"], key)
            observed.add(key)
        self.assertEqual(len(observed), 90)

    def test_no_delivery(self):
        for scenario in ("R11/recheck", "R13/permit", "C05/permit"):
            with self.subTest(scenario=scenario):
                result = replay("foundry", scenario)
                self.assertEqual(result["status"], "blocked")
                self.assertEqual(result["executions"], 0)
                self.assertIsNone(result["result"])


if __name__ == "__main__":
    unittest.main()
