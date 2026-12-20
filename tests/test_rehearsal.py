"""Synthetic observations exercise scoring only. They are never recorded as agent trials."""
import json
from pathlib import Path
import tempfile
import unittest

from rehearsal import freeze, score


class ReviewStudy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.kickoff = base / "organizer"
        spec = self.kickoff / "challenges/toy/spec"
        spec.mkdir(parents=True)
        (spec / "stage-1.md").write_text("fixture specification")
        self.root = base / "study"
        self.conditions = dict(model="test", tools="test", seconds=30, cap_microusd=0, rounds=3)
        self.pin = freeze(self.root, self.kickoff, self.conditions)
        self.cases = json.loads((self.root / "private.json").read_text())["cases"]
        self.ids = {case["label"]: cid for cid, case in self.cases.items()}
        for arm in "AB":
            (self.root / arm).mkdir()
            for label in self.ids:
                self.observe(arm, label)

    def observe(self, arm, label, **updates):
        cid = self.ids[label]
        case = self.cases[cid]
        item = dict(task_hash=case["task_hash"], conditions=self.conditions, elapsed_ms=1,
                    tokens=1, interventions=0, rounds=1, spent_microusd=0, presented=True,
                    verdict="reject" if case["faults"] else "accept", faults=case["faults"])
        item.update(updates)
        path = self.root / arm / (cid + ".json")
        path.write_text(json.dumps(item))
        path.with_suffix(".log").write_text(f"test fixture {arm} {cid}")
        return path

    def test_separate_holdout_and_verify_oracle(self):
        self.assertEqual(len(list((self.root / "first").glob("*.md"))), 3)
        self.assertEqual(len(list((self.root / "held").glob("*.md"))), 1)
        for cid, case in self.cases.items():
            # Independently replay the rendered requests to verify the frozen answers.
            lines = (self.root / case["batch"] / (cid + ".md")).read_text().splitlines()
            value, faults, seen = 0, [], 0
            for line in lines:
                if " | " not in line:
                    continue
                seen += 1
                _, action, response = line.split(" | ")
                if action.startswith("reset"):
                    value = int(action.split()[1])
                    self.assertEqual(response, "204 empty")
                else:
                    value += int(action != "read")
                    if response != f"200 value={value}":
                        faults.append(seen)
            self.assertEqual((case["faults"], case["rows"]), (faults, seen))

    def test_no_default_preference(self):
        result = score(self.root, self.pin)
        self.assertTrue(result["comparable"])
        self.assertEqual(result["lower_false_acceptance"], "inconclusive")
        for better, worse in (("A", "B"), ("B", "A")):
            self.observe(better, "boundary")
            self.observe(worse, "boundary", verdict="accept", faults=[])
            result = score(self.root, self.pin)
            self.assertEqual(result["lower_false_acceptance"], better)
            self.assertEqual(result["arms"][worse]["totals"]["false_accept"], 1)

    def test_incomplete_or_missing_blocks_comparison(self):
        self.observe("B", "unexpected", verdict="accept", faults=[])
        path = self.observe("A", "ordinary", verdict="incomplete", failure="timeout", faults=[])
        result = score(self.root, self.pin)
        self.assertFalse(result["comparable"])
        self.assertEqual(result["arms"]["A"]["totals"]["complete"], 3)
        path.unlink()
        result = score(self.root, self.pin)
        self.assertFalse(result["comparable"])
        self.assertEqual(result["lower_false_acceptance"], "inconclusive")

    def test_reject_everything_cannot_win(self):
        self.observe("A", "ordinary", verdict="reject", faults=[1])
        self.observe("B", "boundary", verdict="accept", faults=[])
        self.assertEqual(score(self.root, self.pin)["lower_false_acceptance"], "inconclusive")

    def test_caps_conditions_and_interventions(self):
        for update in (dict(spent_microusd=1), dict(elapsed_ms=30001), dict(rounds=4),
                       dict(interventions=1), dict(conditions={}), dict(verdict="accept")):
            self.observe("A", "unexpected", **update)
            with self.subTest(update=update):
                self.assertFalse(score(self.root, self.pin)["comparable"])

    def test_no_denominator(self):
        for cid, case in self.cases.items():
            if case["faults"]:
                self.observe("A", case["label"], verdict="incomplete", presented=False,
                             failure="not received", faults=[])
        result = score(self.root, self.pin)
        self.assertIsNone(result["arms"]["A"]["totals"]["false_accept_rate"])
        self.assertFalse(result["comparable"])

    def test_task_and_manifest_changes(self):
        with self.assertRaisesRegex(ValueError, "manifest"):
            score(self.root, "changed")
        path = next((self.root / "held").glob("*.md"))
        path.write_text("changed")
        with self.assertRaisesRegex(ValueError, "task changed"):
            score(self.root, self.pin)

    def test_logs_and_invalid_counts(self):
        path = self.observe("A", "ordinary", tokens=False)
        with self.assertRaisesRegex(ValueError, "tokens"):
            score(self.root, self.pin)
        self.observe("A", "ordinary")
        path.with_suffix(".log").write_bytes((self.root / "B" / path.name).with_suffix(".log").read_bytes())
        with self.assertRaisesRegex(ValueError, "Repeated"):
            score(self.root, self.pin)
