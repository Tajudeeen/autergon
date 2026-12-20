"""Check the organizer's per-stage report against a pending independent review."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys


def official(kickoff, report, track, stage):
    """Use the operator's trusted kickoff checkout, never code from the candidate."""
    if not kickoff or not (Path(kickoff) / "harness/report.py").is_file():
        raise ValueError("Supply the trusted kickoff checkout with --kickoff")
    # Isolate imports from the working directory and the caller's PYTHONPATH.
    program = """
import json, sys
sys.path.insert(0, sys.argv[1])
from harness import report as rp
from harness.cli import probe_stage, available_stages
data = json.load(sys.stdin)
track, stage = sys.argv[2:]
errors = rp.validate(data, track)
if list(available_stages(track)) != list(rp.STAGES):
    errors.append("incomplete kickoff package")
if not rp.claims(data["checks"], stage):
    errors.append("suite pass rates do not support this claim")
print(json.dumps([errors, probe_stage(track, stage)]))
"""
    result = subprocess.run([sys.executable, "-I", "-c", program, str(Path(kickoff).resolve()),
                             track, stage], input=json.dumps(report), capture_output=True,
                            text=True, timeout=30)
    if result.returncode:
        raise ValueError("Organizer validator could not verify report. Check kickoff and report format.")
    errors, probe = json.loads(result.stdout)
    if errors:
        raise ValueError("Organizer validator rejected report: " + ", ".join(errors))
    return probe


def validate(raw, state, now, kickoff):
    if not raw:
        raise ValueError("Acceptance requires the original isolated --report")
    data = json.loads(raw)
    stage = str(state["stage"])
    expected = {"track": state["track"], "revision": state["revision"],
                "implementation_stage": stage, "claimed_stage": stage,
                "state": "completed", "mode": "isolated", "pytest_args": [],
                "overshoot": None, "provenance": "working-tree"}
    if not isinstance(data, dict):
        raise ValueError("Expected a per-stage report")
    for key, value in expected.items():
        if key not in data or data[key] != value:
            raise ValueError(f"Invalid or missing report field: {key}")
    try:
        start, end = (datetime.fromisoformat(data[k]) for k in ("started_at", "finished_at"))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Invalid report times") from exc
    if not (start.tzinfo and end.tzinfo and state["history"][-1]["timestamp"]
            <= start.timestamp() <= end.timestamp() < now + 1):
        raise ValueError("Report must cover a fresh run after the candidate was recorded")
    suites = {str(n): "pass" for n in range(1, state["stage"] + 1)}
    checks = data.get("checks")
    if (data.get("stages") != suites or not isinstance(checks, dict)
            or checks.keys() != suites.keys()):
        raise ValueError("Every applicable suite must pass")
    total = 0
    for key, counts in checks.items():
        if not isinstance(counts, dict):
            raise ValueError("Missing counts")
        n = counts.get("collected")
        files = counts.get("files")
        if (type(n) is not int or n <= 0 or type(counts.get("passed")) is not int
                or counts["passed"] != n or not isinstance(files, dict) or not files
                or any(counts.get(k) != 0 for k in ("failed", "skipped", "errors", "deselected",
                                                     "xfailed", "leaks", "fabrications"))):
            raise ValueError(f"Suite {key} has incomplete counts")
        for entry in files.values():
            if (not isinstance(entry, dict) or type(entry.get("total")) is not int
                    or type(entry.get("passed")) is not int or entry["total"] <= 0
                    or entry["passed"] != entry["total"]):
                raise ValueError("Incomplete file results")
        if sum(f["total"] for f in files.values()) != n:
            raise ValueError("File and suite counts disagree")
        total += n
    probe = official(kickoff, data, state["track"], stage)
    if probe:
        result = data.get("probe")
        if (not isinstance(result, dict) or result.get("suite") != probe
                or result.get("status") != "fail"):
            raise ValueError("Missing or inconclusive next-suite probe")
    elif data.get("probe") is not None:
        raise ValueError("Unexpected probe")
    return {"run_id": data["run_id"], "suite_digest": data["suite_digest"],
            "passed": total, "total": total, "track": state["track"], "stage": stage}
