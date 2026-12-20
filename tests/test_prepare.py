import tempfile
import unittest
from pathlib import Path

import prepare


class Mandates(unittest.TestCase):
    def setUp(self):
        self.roster = {name: dict(handle="@" + name, model="unit-test", provider="fixture")
                       for name in prepare.ROLES}

    def test_four(self):
        files = prepare.render(self.roster)
        self.assertEqual(len(files), 4)
        for body in files.values():
            self.assertTrue(body.startswith("Harness: OpenCode\nModel: unit-test\n"))
            self.assertIn("entire task", body)

    def test_three(self):
        del self.roster["recovery-engineer"]
        self.assertEqual(len(prepare.render(self.roster)), 3)
        del self.roster["acceptance-engineer"]
        with self.assertRaises(ValueError):
            prepare.render(self.roster)

    def test_invalid_roster(self):
        for change in (dict(handle="@DIRECTOR"), dict(model=""), dict(provider="a\nb"),
                       dict(extra="unexpected"), dict(model="TBD")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                prepare.render({**self.roster, "fabricator": {**self.roster["fabricator"], **change}})

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as home:
            out = Path(home) / "mandates"
            prepare.write_mandates(self.roster, out)
            with self.assertRaises(ValueError):
                prepare.write_mandates(self.roster, out)

    def test_private_practice_only(self):
        import json
        with tempfile.TemporaryDirectory() as home:
            base = Path(home)
            kickoff = base / "kickoff"
            spec = kickoff / "challenges/toy/spec"
            spec.mkdir(parents=True)
            (spec / "stage-1.md").write_text("practice requirement")
            (spec / "stage-2.md").write_text("unopened material")
            roster = base / "roster.json"
            roster.write_text(json.dumps(self.roster))
            out = base / "practice"
            prepare.practice(kickoff, roster, out, 90, 0)
            dispatch = (out / "dispatch.txt").read_text()
            self.assertIn("practice requirement", dispatch)
            self.assertNotIn("unopened material", dispatch)
            self.assertTrue((out / "toy-result/.git").is_dir())
            self.assertFalse((out / "toy-result/stage-1").exists())
            self.assertFalse((out / "run").exists())
            with self.assertRaises(FileExistsError):
                prepare.practice(kickoff, roster, out, 90, 0)
            with self.assertRaises(ValueError):
                prepare.practice(kickoff, roster, kickoff / "practice", 90, 0)
