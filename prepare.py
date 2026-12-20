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
    team = "Team contacts\n" + "\n".join(f"{role} = {seat['handle']}" for role, seat in roster.items())
    return {name: body + "\n" + team + "\n" for name, body in mandates.items()}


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


def status_output(command):
    try:
        result = subprocess.run(command, text=True, capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return (result.stdout + result.stderr).casefold() if result.returncode == 0 else ""


def band_running():
    output = status_output(["band", "daemon", "status"])
    return any(line.strip().startswith("daemon running") for line in output.splitlines()) and (
        "warning: cli" not in output)


def preflight(kickoff):
    python = sys.executable
    yield "Python 3.12+", sys.version_info >= (3, 12)
    yield "Git", probe(["git", "--version"])
    yield "OpenCode CLI", probe(["opencode", "--version"])
    yield "BAND daemon and matching CLI", band_running()
    yield "Docker Linux daemon", "linux" in status_output(
        ["docker", "info", "--format", "{{.OSType}}"]).splitlines()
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


def practice(kickoff, roster_path, out, seconds, cap):
    """Prepare a single unscored dispatch without starting or messaging a seat."""
    require_paths = (ROOT, kickoff)
    if any(out.resolve().is_relative_to(p) for p in require_paths):
        raise ValueError("Use a new practice directory outside the factory and kickoff")
    if seconds <= 0 or cap < 0:
        raise ValueError("Set positive seconds and a nonnegative spending limit")
    roster = json.loads(roster_path.read_text())
    render(roster)
    spec = (kickoff / "challenges/toy/spec/stage-1.md").read_text()
    if not spec.strip():
        raise ValueError("Missing practice specification")
    out.mkdir(mode=0o700)
    repo = out / "toy-result"
    subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
    write_mandates(roster, out / "mandates")
    (out / "roster.json").write_text(json.dumps(roster, indent=2))
    (out / "dispatch.txt").write_text(f"""Unscored practice. Coordinate the configured team in this room.
Build only the first toy stage from the complete specification below.
Kickoff checkout: {kickoff}
Shared result repository: {repo}
Output: {repo / 'stage-1'}
Private record utility: {ROOT / 'record.py'}
Roster: {out / 'roster.json'}
Private record destination: {out / 'run'}
Team limits: {seconds} seconds, {cap} micro-USD. Zero spend permits only free work.
Account for setup time and spend before initializing the record.
Use direct complete handoffs. Derive independent checks and run the official
toy stage 1 harness in isolated mode. Keep raw reports outside the result repository.
Report the exact revision, results, exceptions, time and usage in the room.

{spec}""")


def team(kickoff, out):
    """Collect non-secret seat metadata for the first local rehearsal."""
    if out.exists() or out.is_symlink():
        raise ValueError("Practice workspace already exists. No changes made.")
    print("Enter only public seat details from BAND. Never enter keys or tokens.")
    roster = {}
    for role in ROLES:
        print(role.replace("-", " ").title())
        handle = input(f"Actual handle [@{role}] ").strip() or "@" + role
        model = input("Exact model ID ").strip()
        provider = input("Provider name ").strip()
        effort = input("Reasoning effort (blank if unused) ").strip()
        roster[role] = dict(handle=handle, model=model, provider=provider, effort=effort)
    render(roster)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "roster.json"
        path.write_text(json.dumps(roster))
        practice(kickoff, path, out, 900, 0)
    print(f"Shared working directory: {out / 'toy-result'}")
    print(f"Link the matching instruction file to each seat in {out / 'mandates'}")
    print(f"Practice only. Verify handles and zero-cost model access before using {out / 'dispatch.txt'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check").add_argument("kickoff", type=Path)
    seats = sub.add_parser("team")
    seats.add_argument("kickoff", type=Path)
    seats.add_argument("out", type=Path)
    build = sub.add_parser("mandates")
    build.add_argument("roster", type=Path)
    build.add_argument("out", type=Path)
    toy = sub.add_parser("practice")
    for key in ("kickoff", "roster", "out"):
        toy.add_argument(key, type=Path)
    toy.add_argument("--seconds", type=int, required=True)
    toy.add_argument("--cap-microusd", type=int, default=0)
    args = parser.parse_args()
    if args.command == "check":
        checks = list(preflight(args.kickoff.resolve()))
        for label, ok in checks:
            print("PASS" if ok else "BLOCKED", label)
        print("MANUAL  Verify BAND identities, model access, reciprocal replies and toy review.")
        return int(not all(ok for _, ok in checks))
    try:
        if args.command == "team":
            team(args.kickoff.resolve(), args.out.absolute())
            return 0
        if args.command == "practice":
            practice(args.kickoff.resolve(), args.roster, args.out.resolve(),
                     args.seconds, args.cap_microusd)
            print("Prepared private practice inputs. No room or model was started.")
            return 0
        write_mandates(json.loads(args.roster.read_text()), args.out)
    except (ValueError, OSError, EOFError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print("Prepared generic mandates. Confirm each against its actual BAND seat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
