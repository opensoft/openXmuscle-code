import unittest
from unittest.mock import Mock, patch

from openxmuscle import execute, worker


def reader_fixture():
    events = []
    steps = []
    for operation, reason in (("reserve", "reserved"), ("deliver", "delivered"),
                              ("accept_result", "accepted")):
        request = dict(operation=operation, operation_id=operation,
                       payload={"attempt": {"attempt": "j1", "job": "j"}})
        events.append({"request": request})
        decision = dict(operation_id=operation, reason=reason, outcome="allow")
        steps.append(dict(decision=decision, replayed=False, accepted_results=int(reason == "accepted")))
    reader = Mock()
    reader.Difference = ValueError
    reader.collect.return_value = [({"events": events, "variant": "transfer"}, {})]
    reader.run.return_value = {"steps": steps}
    return reader, events, steps


class ManagedTests(unittest.TestCase):
    def test_confirmed_transfer(self):
        reader, _, _ = reader_fixture()
        report = execute("foundry", "R12/transfer", foundry=reader)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["executions"], 1)
        self.assertEqual(report["result"], execute("independent", "normal")["result"])
        self.assertEqual(reader.compare.call_count, 2)

    def test_disagreement_stops_before_work(self):
        reader, _, _ = reader_fixture()
        reader.compare.side_effect = [None, reader.Difference()]
        with patch.object(worker, "simulate") as task, self.assertRaises(RuntimeError):
            execute("foundry", "R12/transfer", foundry=reader)
        task.assert_not_called()

    def test_missing_acceptance_withholds_result(self):
        reader, _, steps = reader_fixture()
        steps[2]["decision"]["outcome"] = "deny"
        report = execute("foundry", "R12/transfer", foundry=reader)
        self.assertEqual(report["status"], "withheld")
        self.assertEqual(report["executions"], 1)
        self.assertIsNone(report["result"])

    def test_replayed_delivery_does_not_execute(self):
        reader, _, steps = reader_fixture()
        steps[1]["replayed"] = True
        report = execute("foundry", "R12/transfer", foundry=reader)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["executions"], 0)
        self.assertIsNone(report["result"])

    def test_no_cross_attempt_observations(self):
        for pos in (1, 2):
            reader, events, _ = reader_fixture()
            events[pos]["request"]["payload"]["attempt"]["job"] = "another"
            with self.assertRaises(RuntimeError):
                execute("foundry", "R12/transfer", foundry=reader)

    def test_uncorrelated_step(self):
        reader, _, steps = reader_fixture()
        steps[1]["decision"]["operation_id"] = "other"
        with self.assertRaises(RuntimeError):
            execute("foundry", "R12/transfer", foundry=reader)

    def test_no_second_delivery(self):
        reader, events, steps = reader_fixture()
        events.append(events[1])
        steps.append(steps[1])
        with self.assertRaises(RuntimeError):
            execute("foundry", "R12/transfer", foundry=reader)

    def test_case_selection(self):
        reader, _, _ = reader_fixture()
        for name in ("R12/unknown", "../R12/transfer", "R12/", "R12/transfer/extra"):
            with self.assertRaises(ValueError):
                execute("foundry", name, foundry=reader)
