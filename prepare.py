"""Prepare generic BAND mandates outside the scored checkout and probe local tools."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
ROLES = ("director", "fabricator", "acceptance-engineer", "recovery-engineer")


def render(roster):
    if not isinstance(roster, dict) or set(roster) not in (set(ROLES), set(ROLES[:3])):
        raise ValueError("Use the three core seats with optional recovery-engineer")
    shared = (ROOT / "templates/common.md").read_text()
    handles, mandates = set(), {}
    for role, seat in roster.items():
        if not isinstance(seat, dict) or set(seat) - {"handle", "model", "provider", "effort"}:
            raise ValueError(f"{role}: unexpected seat fields")
        for field in ("handle", "model", "provider", "effort"):
            value = seat.get(field, "")
            if not isinstance(value, str) or not value.isprintable() or value != value.strip():
                raise ValueError(f"{role}: invalid {field}")
            if field != "effort" and value.lower() in ("", "unknown", "tbd", "todo", "none"):
                raise ValueError(f"{role}: supply the actual {field}")
        handle = seat["handle"].casefold()
        if not re.fullmatch(r"@[\w.-]+", handle) or handle in handles:
            raise ValueError(f"{role}: expected a distinct @handle")
        handles.add(handle)
        header = ["Harness: OpenCode", "Model: " + seat["model"]]
        if seat.get("effort"):
            header.append("Effort: " + seat["effort"])
        header.append("Provider: " + seat["provider"])
        body = (ROOT / f"templates/{role}.md").read_text()
        mandates[role + ".md"] = "\n".join(header) + "\n\n" + body + "\n" + shared
    return mandates


def write_mandates(roster, out):
    files = render(roster)
    if out.exists() or out.is_symlink():
        raise ValueError("Choose a new directory. Existing mandates are immutable.")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp) / "mandates"
        folder.mkdir()
        for name, content in files.items():
            (folder / name).write_text(content)
        folder.rename(out)


def probe(command, cwd=None):
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, timeout=35)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def preflight(kickoff):
    python = sys.executable
    yield "Python 3.12+", sys.version_info >= (3, 12)
    yield "Git", probe(["git", "--version"])
    yield "OpenCode CLI", probe(["opencode", "--version"])
    yield "Docker daemon", probe(["docker", "info"])
    yield "Playwright Chromium launch", probe([python, "-c", (
        "from playwright.sync_api import sync_playwright\n"
        "with sync_playwright() as p:\n"
        " b = p.chromium.launch()\n b.close()")])
    req = kickoff / "harness/requirements.txt"
    yield "Harness package versions", req.is_file() and probe([python, "-c", (
        "from importlib.metadata import version\n"
        "for line in open('harness/requirements.txt'):\n"
        " if '==' in line and not line.startswith('#'):\n"
        "  name, pin = line.strip().split('==')\n"
        "  if version(name) != pin: raise SystemExit(1)")], kickoff)
    yield "Official CLI", (kickoff / "harness/__main__.py").is_file() and probe(
        [python, "-m", "harness", "--help"], kickoff)
    yield "Practice materials", (kickoff / "challenges/toy/spec/stage-1.md").is_file() and any(
        (kickoff / "challenges/toy/test").rglob("*.py"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check").add_argument("kickoff", type=Path)
    build = sub.add_parser("mandates")
    build.add_argument("roster", type=Path)
    build.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.command == "check":
        checks = list(preflight(args.kickoff.resolve()))
        for label, ok in checks:
            print("PASS" if ok else "BLOCKED", label)
        print("MANUAL  Verify BAND identities, model access, reciprocal replies and toy review.")
        return int(not all(ok for _, ok in checks))
    try:
        write_mandates(json.loads(args.roster.read_text()), args.out)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print("Prepared generic mandates. Confirm each against its actual BAND seat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
