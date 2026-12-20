import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import prepare


class Setup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.out = self.home / "practice"
        self.kickoff = self.home / "kickoff"
        spec = self.kickoff / "challenges/toy/spec"
        spec.mkdir(parents=True)
        (spec / "stage-1.md").write_text("practice only")
        self.answers = ["", "test-model", "fixture", ""] * 4

    def test_daemon_readiness(self):
        with patch("prepare.status_output") as status:
            for message, expected in [
                ("daemon running (v0.6.3)", True),
                ("daemon not running", False),
                ("daemon running (v0.6.3)\nwarning: cli is v0.6.2", False),
                ("", False),
            ]:
                status.return_value = message
                self.assertEqual(prepare.band_running(), expected)

    def test_missing_binaries_and_timeouts(self):
        for err in [FileNotFoundError(), subprocess.TimeoutExpired("band", 10)]:
            with patch("prepare.subprocess.run", side_effect=err):
                self.assertFalse(prepare.band_running())

    def test_room_preparation_is_local(self):
        with patch("builtins.input", side_effect=self.answers), patch("builtins.print"):
            prepare.team(self.kickoff, self.out)
        self.assertEqual(len(list((self.out / "mandates").glob("*.md"))), 4)
        roster = json.loads((self.out / "roster.json").read_text())
        self.assertEqual(roster["director"]["handle"], "@director")
        dispatch = (self.out / "dispatch.txt").read_text()
        self.assertIn("900 seconds, 0 micro-USD", dispatch)
        self.assertIn("practice only", dispatch)
        self.assertFalse((self.out / "room.json").exists())
        self.assertFalse((self.out / "run").exists())
        self.assertEqual(self.out.stat().st_mode & 0o077, 0)
        with self.assertRaisesRegex(ValueError, "already exists"):
            prepare.team(self.kickoff, self.out)

    def test_duplicate_seat_leaves_nothing(self):
        self.answers[4] = "@DIRECTOR"
        with patch("builtins.input", side_effect=self.answers), patch("builtins.print"):
            with self.assertRaisesRegex(ValueError, "distinct"):
                prepare.team(self.kickoff, self.out)
        self.assertFalse(self.out.exists())

    def test_shell_syntax(self):
        subprocess.run(["bash", "-n", prepare.ROOT / "setup.sh"], check=True)

    def test_missing_setup_blocks_practice(self):
        proc = subprocess.run(["bash", prepare.ROOT / "setup.sh", "practice"],
                              env={**os.environ, "HOME": str(self.home)}, capture_output=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((self.home / "autergon-work").exists())

    @unittest.skipIf(os.geteuid() == 0 or os.uname().machine != "x86_64",
                     "Installer is for non-root x86-64 desktops")
    def test_setup_sequence_with_stubbed_host(self):
        fake = self.home / "bin"
        fake.mkdir()
        commands = {
            "git": """case "$1" in
                clone) mkdir -p "$5/.git" ;;
                -C) if [ "$3" = remote ]; then echo https://github.com/band-ai/starfield-buildathon-2026.git; fi ;;
            esac""",
            "python3.12": """if [ "$2" = venv ]; then
                mkdir -p "$3/bin"
                cp "$0" "$3/bin/python"
            fi""",
            "opencode": "exit 0",
            "band": "exit 0",
            "band-desktop": "exit 0",
        }
        for name, body in commands.items():
            path = fake / name
            path.write_text('#!/bin/bash\n echo "$0 $*" >> "$HOME/calls"\n' + body + '\n')
            path.chmod(0o700)
        env = {"PATH": str(fake) + ":/usr/bin:/bin", "HOME": str(self.home)}
        for _ in range(2):
            result = subprocess.run(["bash", prepare.ROOT / "setup.sh"], env=env,
                                    text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
        calls = (self.home / "calls").read_text()
        self.assertEqual(calls.count("git clone"), 1)
        self.assertEqual(calls.count("-m venv"), 1)
        self.assertIn("-m playwright install chromium", calls)
        self.assertNotIn("auth login", calls)
        self.assertNotIn("prepare.py team", calls)
