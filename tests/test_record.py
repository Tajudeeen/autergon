"""Only local fixtures. No BAND calls, service implementations or scored evidence."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from record import git, initialize, read, record, validate_plan
from prepare import ROLES


class Run(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home = Path(folder.name)
        self.repo = home / "fixture"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "fixture@example.test")
        git(self.repo, "config", "user.name", "Unit Test")
        self.roster = {r: dict(handle="@" + r, model="test", provider="fixture") for r in ROLES}
        self.plan = {"A": dict(owner="@fabricator", requirement="first", check="first check", depends=[]),
                     "B": dict(owner="@fabricator", requirement="second", check="second check", depends=["A"])}
        self.root = home / "run"
        initialize(self.root, self.repo, "fixture", self.plan, self.roster, 60, 100, track='toy')
        self.rev = self.commit()
        self.candidate = dict(id="C1", kind="candidate", seat="@fabricator", revision=self.rev,
                              command="dev check", observed="fixture", exceptions="none", spent=1)
        self.review = dict(id="V1", kind="accept", seat="@acceptance-engineer", revision=self.rev,
                           command="independent check", expected="fixture", observed="fixture",
                           passed=2, total=2, checks={"A": "pass", "B": "pass"}, exceptions="none", spent=2)
        self.reject = dict(self.review, kind="reject", checks={"B": "fail"}, passed=1,
                           requirement="B", action="reproduce")
        self.repair = dict(id="R1", kind="repair", seat="@recovery-engineer", spent=3,
                           classification="implementation", requirement="B", revision=self.rev,
                           hypothesis="first cause",
                           action="repair", observed="reproduced")

    def commit(self, stage=1, content="fixture"):
        folder = self.repo / f"stage-{stage}"
        folder.mkdir(exist_ok=True)
        for name in ("RUN.md", "Dockerfile", "fixture.txt"):
            (folder / name).write_text(content)
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "fixture")
        return git(self.repo, "rev-parse", "HEAD")

    def report(self):
        now = datetime.now(timezone.utc).isoformat()
        return dict(revision=read(self.root)["revision"], track="toy", mode="isolated",
                    started_at=now, finished_at=now, implementation_stage="1", claimed_stage="1",
                    highest_contiguous=1, state="completed", provenance="working-tree",
                    pytest_args=[], overshoot=None, schema_version=2, run_id="a" * 32,
                    stages={"1": "pass"}, probe=dict(suite="2", status="fail"),
                    suite_digest="fixture", checks={"1": dict(passed=2, collected=2,
                    failed=0, errors=0, skipped=0, xfailed=0, deselected=0, leaks=0, fabrications=0,
                    files={"fixture": dict(passed=2, total=2)})})

    def send(self, event):
        if event["kind"] == "accept":
            with patch("reports.official", return_value="2"):
                return record(self.root, event, b"independent checks",
                              report=json.dumps(self.report()).encode())
        return record(self.root, event, b"unit test evidence")

    def test_accept_and_freeze(self):
        self.send(self.candidate)
        self.send(self.review)
        result = json.loads((self.root / "RESULT.json").read_text())
        self.assertEqual(result["phase"], "accepted")
        self.assertEqual(result["revision"], self.rev)
        with self.assertRaises(ValueError):
            self.send(dict(self.candidate, id="late", spent=3))
        next_root = self.root.parent / "next"
        initialize(next_root, self.repo, "next", self.plan, self.roster, 60, 100, self.root, track='toy')
        self.commit(2)
        new = self.commit(content="changed")
        with self.assertRaisesRegex(ValueError, "Frozen"):
            record(next_root, dict(self.candidate, revision=new), b"fixture")

    def test_duplicate_delivery(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(self.send, [self.candidate] * 8))
        self.assertEqual(read(self.root)["attempts"], 1)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.send(dict(self.candidate, observed="new data"))

    def test_reject_incomplete_or_biased_verdict(self):
        self.send(self.candidate)
        for update in (dict(seat="@fabricator"), dict(seat="@director"), dict(revision="a"*40),
                       dict(checks={"A": "pass"}), dict(passed=1), dict(passed=0, total=0),
                       dict(checks={"A": "pass", "B": "unchecked"}), dict(exceptions="skipped"),
                       dict(total=True), dict(command="")):
            with self.subTest(update=update), self.assertRaises(ValueError):
                self.send(dict(self.review, **update))
        self.assertEqual(read(self.root)["phase"], "review")

    def test_reject_repair_reverify(self):
        for event in (self.candidate, self.reject, self.repair):
            self.send(event)
        with self.assertRaisesRegex(ValueError, "new commit"):
            self.send(dict(self.candidate, id="C2", spent=4))
        new = self.commit(content="repaired")
        self.send(dict(self.candidate, id="C2", revision=new, spent=4))
        with self.assertRaises(ValueError):
            self.send(dict(self.review, id="V2", spent=5))
        state = self.send(dict(self.review, id="V2", revision=new, spent=5))
        self.assertEqual(state["attempts"], 2)
        self.assertEqual(len((self.root / "FAILURES.jsonl").read_text().splitlines()), 1)
        self.assertEqual(state["phase"], "accepted")

    def test_repeated_failure_needs_different_hypothesis(self):
        for event in (self.candidate, self.reject, self.repair):
            self.send(event)
        new = self.commit(content="changed")
        self.send(dict(self.candidate, id="C2", revision=new, spent=4))
        self.send(dict(self.reject, id="V2", revision=new, spent=5))
        for kind in ("repair", "replan"):
            with self.assertRaises(ValueError):
                self.send(dict(self.repair, id="R2", kind=kind, revision=new, spent=6))
        self.send(dict(self.repair, id="R2", kind="replan", revision=new, hypothesis="another cause", spent=6))

    def test_time_and_spend(self):
        with self.assertRaises(ValueError):
            self.send(dict(self.candidate, spent=100))
        with patch("record.time.time", return_value=read(self.root)["deadline"]):
            with self.assertRaises(ValueError):
                self.send(self.candidate)
            state = self.send(dict(kind="stop", id="stop", seat="@director",
                                   observed="no time", exceptions="unchecked", spent=0))
            self.assertEqual(state["phase"], "failed")

    def test_dirty_or_stale(self):
        self.send(self.candidate)
        (self.repo / "untracked").touch()
        with self.assertRaisesRegex(ValueError, "Dirty"):
            self.send(self.review)
        (self.repo / "untracked").unlink()
        self.commit(content="new commit")
        with self.assertRaisesRegex(ValueError, "current commit"):
            self.send(self.review)

    def test_corruption_blocks_accept(self):
        self.send(self.candidate)
        next((self.root / "evidence").iterdir()).write_text("modified")
        with self.assertRaisesRegex(ValueError, "Evidence changed"):
            self.send(self.review)

    def test_cycle(self):
        self.plan["A"]["depends"] = ["B"]
        with self.assertRaisesRegex(ValueError, "Circular"):
            validate_plan(self.plan, ["@fabricator"])

    def test_missing_evidence(self):
        with self.assertRaises(ValueError):
            record(self.root, self.candidate, b"")
        (self.root / "TASK.md").write_text("modified")
        with self.assertRaises(ValueError):
            self.send(self.candidate)

    def test_transient_retry_then_stop(self):
        self.send(self.candidate)
        self.send(self.reject)
        retry = dict(self.repair, kind="retry", classification="environment")
        self.send(retry)
        self.send(dict(self.candidate, id="C2", spent=4))
        self.send(dict(self.reject, id="V2", spent=5))
        with self.assertRaisesRegex(ValueError, "Replan"):
            self.send(dict(retry, id="R2", spent=6))

    def test_partial_keeps_previous_checkpoint(self):
        self.send(self.candidate)
        self.send(self.review)
        next_root = self.root.parent / "next"
        initialize(next_root, self.repo, "next", self.plan, self.roster, 60, 0, self.root, track='toy')
        new = self.commit(2)
        record(next_root, dict(self.candidate, revision=new, spent=0), b"fixture")
        state = record(next_root, dict(id="end", kind="stop", seat="@director", spent=0,
                                        exceptions="no review", observed="stop"), b"stop")
        self.assertEqual(state["phase"], "partial")
        self.assertEqual(list(state["locks"]), ["stage-1"])

    def test_out_of_order_folder(self):
        new = self.commit(2)
        with self.assertRaisesRegex(ValueError, "Unexpected stage"):
            self.send(dict(self.candidate, revision=new))

    def test_approval_needs_both_sources(self):
        self.send(self.candidate)
        with self.assertRaisesRegex(ValueError, "isolated"):
            record(self.root, self.review, b"reviewed")
        raw = json.dumps(self.report()).encode()
        for evidence in (raw, b"unit test evidence"):
            with self.assertRaisesRegex(ValueError, "separate independent"):
                record(self.root, self.review, evidence, report=raw)
        with self.assertRaisesRegex(ValueError, "kickoff"):
            record(self.root, self.review, b"reviewed", report=raw)
        self.assertEqual(read(self.root)["phase"], "review")

    def test_report_integrity(self):
        self.send(self.candidate)
        raw = json.dumps(self.report()).encode()
        with patch("reports.official", return_value="2"):
            state = record(self.root, self.review, b"reviewed", report=raw)
        self.assertEqual(record(self.root, self.review, b"reviewed", report=raw), state)
        row = state["history"][-1]
        self.assertEqual(row["harness"]["passed"], 2)
        report = self.root / "evidence" / row["report_hash"]
        self.assertEqual(report.read_bytes(), raw)
        report.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Evidence changed"):
            read(self.root)

    def test_report_rejections(self):
        self.send(self.candidate)
        for change in (dict(revision="f"*40), dict(track="other"), dict(state="interrupted"),
                       dict(mode="host"), dict(pytest_args=["-k", "easy"]), dict(overshoot="2"),
                       dict(claimed_stage=None), dict(implementation_stage="2"),
                       dict(started_at="2000-01-01T00:00:00Z"), dict(stages={"1": "fail"}),
                       dict(probe=None), dict(probe=dict(suite="2", status="error")),
                       dict(probe=dict(suite="2", status="pass")), dict(checks={})):
            raw = json.dumps({**self.report(), **change}).encode()
            with self.subTest(change=change), patch("reports.official", return_value="2"), \
                    self.assertRaises(ValueError):
                record(self.root, self.review, b"reviewed", report=raw)
        for change in (dict(skipped=1), dict(failed=1), dict(passed=1), dict(errors=1),
                       dict(collected=3, passed=3), dict(files={}), dict(leaks=1)):
            report = self.report()
            report["checks"]["1"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                record(self.root, self.review, b"reviewed", report=json.dumps(report).encode())
        self.assertEqual(read(self.root)["phase"], "review")

    def test_next_stage_keeps_roster_and_track(self):
        self.send(self.candidate)
        self.send(self.review)
        for track in ("exposure", "toy"):
            if track == "toy":
                self.roster["director"]["model"] = "other-model"
            with self.assertRaisesRegex(ValueError, "Previous stage"):
                initialize(self.root.parent / "next", self.repo, "next", self.plan, self.roster,
                           60, 0, self.root, track=track)

    @unittest.skipUnless(os.getenv("AUTERGON_KICKOFF"), "optional trusted organizer checkout")
    def test_organizer_validator_with_synthetic_metadata(self):
        # This checks report compatibility, never the service or the Docker runner.
        kickoff = Path(os.environ["AUTERGON_KICKOFF"]).resolve()
        self.send(self.candidate)
        data = self.report()
        with self.assertRaisesRegex(ValueError, "conformance sources"):
            record(self.root, self.review, b"fixture review", report=json.dumps(data).encode(),
                   kickoff=kickoff)
        data["suite_digest"] = subprocess.check_output(
            [sys.executable, "-c", "from harness.provenance import suite_digest; "
             "print(suite_digest('toy', ['1']))"], cwd=kickoff, text=True).strip()
        state = record(self.root, self.review, b"fixture review", report=json.dumps(data).encode(),
                       kickoff=kickoff)
        self.assertEqual(state["phase"], "accepted")

    def test_reverted_change_to_frozen_stage_is_still_a_change(self):
        self.send(self.candidate)
        self.send(self.review)
        next_root = self.root.parent / "next"
        initialize(next_root, self.repo, "next", self.plan, self.roster, 60, 100, self.root,
                   track="toy")
        self.commit(2)
        self.commit(content="changed after the next task arrived")
        restored = self.commit(content="fixture")
        with self.assertRaisesRegex(ValueError, "Frozen stage history"):
            record(next_root, dict(self.candidate, revision=restored), b"fixture")

    def test_non_stage_symlink_is_rejected(self):
        (self.repo / "outside-link").symlink_to("stage-1/fixture.txt")
        new = self.commit(content="updated")
        with self.assertRaisesRegex(ValueError, "symlinks"):
            self.send(dict(self.candidate, revision=new))

    def test_other_files_cannot_substitute_for_source(self):
        (self.repo / "stage-1/fixture.txt").unlink()
        (self.repo / "README.md").write_text("fixture")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "missing source")
        with self.assertRaisesRegex(ValueError, "Incomplete stage"):
            self.send(dict(self.candidate, revision=git(self.repo, "rev-parse", "HEAD")))

    def test_second_stage_with_cumulative_verification(self):
        self.send(self.candidate)
        self.send(self.review)
        next_root = self.root.parent / "next"
        initialize(next_root, self.repo, "next", self.plan, self.roster, 60, 100, self.root,
                   track="toy")
        new = self.commit(stage=2)
        record(next_root, dict(self.candidate, revision=new), b"fixture")
        data = self.report()
        data.update(revision=new, implementation_stage="2", claimed_stage="2", highest_contiguous=2)
        data.pop("probe")
        data["stages"]["2"] = "pass"
        verdict = dict(self.review, revision=new)
        with patch("reports.official", return_value=None):
            with self.assertRaisesRegex(ValueError, "Every applicable suite"):
                record(next_root, verdict, b"review", report=json.dumps(data).encode())
            data["checks"]["2"] = data["checks"]["1"]
            state = record(next_root, verdict, b"review", report=json.dumps(data).encode())
        self.assertEqual(state["prior_revision"], self.rev)
        self.assertEqual(list(state["locks"]), ["stage-1", "stage-2"])
        self.assertEqual(state["history"][-1]["harness"]["total"], 4)
