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
