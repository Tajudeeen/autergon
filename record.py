"""Director's private record. BAND is the source of authority for every handoff."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from prepare import render
import reports


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def atomic(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(content.encode() if isinstance(content, str) else content)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()


def filled(obj, *keys):
    require(isinstance(obj, dict) and all(isinstance(obj.get(key), str)
            and obj[key].strip() for key in keys), f"Missing text in {keys}")


def validate_plan(plan, handles):
    require(isinstance(plan, dict) and plan, "Need a nonempty requirement map")
    for rid, item in plan.items():
        filled(item, "owner", "requirement", "check")
        require(rid.strip() and item["owner"] in handles, "Unknown owner or empty ID")
        deps = item.get("depends")
        require(isinstance(deps, list) and all(d in plan for d in deps), "Invalid dependency")
    done = set()
    while len(done) < len(plan):
        ready = {rid for rid, item in plan.items() if set(item["depends"]) <= done}
        require(ready - done, "Circular dependency")
        done |= ready


def initialize(root, repo, task, plan, roster, seconds, cap, previous=None, *, track):
    require(track in ("toy", "exposure"), "Unknown track")
    render(roster)
    seats = {name: s["handle"] for name, s in roster.items()}
    validate_plan(plan, seats.values())
    repo = Path(repo).resolve()
    require(Path(git(repo, "rev-parse", "--show-toplevel")).resolve() == repo,
            "Use the result repository root")
    require(not root.resolve().is_relative_to(repo), "Keep run records outside the result repo")
    require(task.strip() and seconds > 0 and cap >= 0, "Supply task, time limit and spend cap")
    locks = {}
    prior_revision = None
    stage = 1
    if previous:
        prior = read(previous)
        require(prior["phase"] == "accepted" and prior["repo"] == str(repo)
                and prior["seats"] == seats and prior["track"] == track
                and prior["roster_hash"] == digest(dump(roster).encode()), "Previous stage must be accepted by this team")
        stage = prior["stage"] + 1
        require(stage <= 4, "No further stages")
        locks = prior["locks"]
        prior_revision = prior["revision"]
        verify_tree(repo, prior_revision, locks)
    require(not (repo / f"stage-{stage}").exists(), "Start before creating this stage")
    now = int(time.time())
    state = dict(repo=str(repo), stage=stage, track=track, locks=locks, seats=seats,
                 prior_revision=prior_revision, roster_hash=digest(dump(roster).encode()),
                 started=now, deadline=now + seconds, cap=cap, spent=0, phase="building",
                 revision=None, attempts=0, history=[], task_hash=digest(task.encode()),
                 plan_hash=digest(dump(plan).encode()))
    root.mkdir(mode=0o700)
    (root / "evidence").mkdir()
    atomic(root / "TASK.md", task)
    atomic(root / "PLAN.json", dump(plan))
    save(root, state)


def verify_tree(repo, rev, locks):
    require(isinstance(rev, str) and re.fullmatch(r"[0-9a-f]{40}", rev) and git(repo, "rev-parse", "HEAD") == rev,
            "Candidate must be the full current commit")
    require(not git(repo, "status", "--porcelain", "--untracked-files=all"), "Dirty checkout")
    for name, tree in locks.items():
        require(git(repo, "rev-parse", f"{rev}:{name}") == tree, "Frozen stage changed")


def stage_tree(state, rev):
    repo = state["repo"]
    verify_tree(repo, rev, state["locks"])
    prior = state["prior_revision"]
    if prior:
        # A revert can restore the tree while still violating the stage freeze.
        git(repo, "merge-base", "--is-ancestor", prior, rev)
        changed = git(repo, "rev-list", "--full-history", "--max-count=1",
                      f"{prior}..{rev}", "--", *state["locks"])
        require(not changed, "Frozen stage history contains later edits")
    name = f"stage-{state['stage']}"
    stages = {p for p in git(repo, "ls-tree", "--name-only", rev).splitlines()
              if p.startswith("stage-")}
    require(stages == set(state["locks"]) | {name}, "Unexpected stage folders")
    files = git(repo, "ls-tree", "-r", rev).splitlines()
    require(all(line.startswith(("100644 ", "100755 ")) for line in files),
            "No symlinks or nested repositories")
    names = {path for line in files if (path := line.split("\t")[-1]).startswith(name + "/")}
    require({f"{name}/Dockerfile", f"{name}/RUN.md"} < names, "Incomplete stage")
    return name, git(repo, "rev-parse", f"{rev}:{name}")


def read(root):
    state = json.loads((root / "STATE.json").read_text())
    for name, key in (("PLAN.json", "plan_hash"), ("TASK.md", "task_hash")):
        require(digest((root / name).read_bytes()) == state[key], "Task or plan changed")
    for row in state["history"]:
        for field in ("artifact", "report_hash"):
            if field in row:
                key = row[field]
                require(re.fullmatch("[0-9a-f]{64}", key), "Invalid evidence digest")
                data = (root / "evidence" / key).read_bytes()
                require(digest(data) == key, "Evidence changed")
    return state


def save(root, state):
    # One atomic authoritative write. Other files are rebuildable views.
    state["owner"] = state["seats"][{"building": "fabricator", "review": "acceptance-engineer",
        "diagnosis": "recovery-engineer" if "recovery-engineer" in state["seats"]
        else "director"}.get(state["phase"], "director")]
    atomic(root / "STATE.json", dump(state))
    views(root, state)


def views(root, state):
    for name, kinds in (("DECISIONS", None), ("FAILURES", {"reject", "stop"}),
                        ("CHECKPOINTS", {"accept"})):
        lines = "".join(dump(r) for r in state["history"] if not kinds or r["kind"] in kinds)
        atomic(root / (name + ".jsonl"), lines)
    if state["phase"] in ("accepted", "partial", "failed"):
        last = state["history"][-1]
        result = {k: state[k] for k in ("phase", "track", "stage", "revision", "prior_revision",
                                                 "attempts", "spent", "locks")}
        result.update(elapsed_seconds=last["timestamp"] - state["started"],
                      report=last, evidence=[r["artifact"] for r in state["history"]])
        atomic(root / "RESULT.json", dump(result))


def transition(state, event, plan, now):
    kind, phase = event["kind"], state["phase"]
    rev, seats = state["revision"], state["seats"]
    require(phase in ("building", "review", "diagnosis"), "Already final")
    cost = event.get("spent")
    require(type(cost) is int and cost >= state["spent"], "Supply cumulative spend in micro-USD")
    if kind != "stop":
        require(now < state["deadline"] and cost <= state["cap"] and
                (not state["cap"] or cost < state["cap"]), "Budget exhausted, record stop")
    actor = event["seat"]
    require(actor in seats.values(), "Unknown seat")
    if kind == "candidate":
        require(phase == "building" and actor in (seats["fabricator"], seats.get("recovery-engineer")),
                "Candidate must be submitted by an implementer during build")
        filled(event, "revision", "command", "observed", "exceptions")
        new = event["revision"]
        stage_tree(state, new)
        if rev:
            git(state["repo"], "merge-base", "--is-ancestor", rev, new)
            if state["history"][-1]["kind"] == "repair":
                require(new != rev, "A repair requires a new commit")
        state.update(revision=new, phase="review", attempts=state["attempts"] + 1)
    elif kind in ("accept", "reject"):
        require(phase == "review" and actor == seats["acceptance-engineer"]
                and event.get("revision") == rev, "Need independent review of this candidate")
        filled(event, "command", "expected", "observed", "exceptions")
        passed, total = event.get("passed"), event.get("total")
        require(type(passed) is int and type(total) is int and 0 <= passed <= total,
                "Invalid check counts")
        checks = event.get("checks")
        require(isinstance(checks, dict) and checks and set(checks) <= set(plan)
                and all(v in ("pass", "fail", "unchecked") for v in checks.values()),
                "Report outcomes by requirement")
        if kind == "accept":
            require(set(checks) == set(plan) and set(checks.values()) == {"pass"}
                    and passed == total > 0 and event["exceptions"] == "none",
                    "Incomplete review cannot be accepted")
            name, tree = stage_tree(state, rev)
            state["locks"][name] = tree
            state["phase"] = "accepted"
        else:
            filled(event, "requirement", "action")
            require(checks.get(event["requirement"]) in ("fail", "unchecked"),
                    "Identify the failing or unchecked requirement")
            state["phase"] = "diagnosis"
    elif kind in ("retry", "repair", "replan"):
        require(phase == "diagnosis" and actor == state["owner"], "Diagnosis required")
        filled(event, "hypothesis", "action", "classification", "observed")
        require(event["classification"] in ("environment", "specification", "implementation"),
                "Classify the failure")
        failure = state["history"][-1]
        require(event.get("requirement") == failure["requirement"] and
                event.get("revision") == rev, "Tie diagnosis to the rejected requirement and commit")
        prior = [e for e in state["history"] if e["kind"] in ("retry", "repair", "replan")
                 and e["requirement"] == failure["requirement"]]
        require(all(e["kind"] != kind for e in prior) or kind == "replan", "Replan required")
        require(not any(e["kind"] == "replan" for e in prior) or kind == "replan",
                "Further failures require replanning")
        if kind == "retry":
            require(event["classification"] == "environment", "Only retry transient failures")
        if kind == "replan":
            require(all(e["hypothesis"].strip().casefold() != event["hypothesis"].strip().casefold()
                        for e in prior), "Replan requires a different hypothesis")
        state["phase"] = "building"
    elif kind == "stop":
        require(actor == seats["director"], "Only Director records a final stop")
        filled(event, "exceptions", "observed")
        state["phase"] = "partial" if state["locks"] else "failed"
    else:
        raise ValueError("Unknown action")
    state["spent"] = cost


def record(root, event, evidence, *, report=None, kickoff=None):
    filled(event, "id", "kind", "seat")
    require(not {"timestamp", "artifact", "report_hash", "harness"} & event.keys(), "Reserved record fields")
    require(evidence.strip(), "Empty evidence")
    with (root / ".director.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = read(root)
        row = dict(event, artifact=digest(evidence))
        if report is not None:
            require(row["kind"] in ("accept", "reject") and report.strip(), "Unexpected report")
            row["report_hash"] = digest(report)
        for old in state["history"]:
            if old["id"] == row["id"]:
                original = {k: v for k, v in old.items() if k not in ("timestamp", "harness")}
                require(original == row, "Conflicting handoff ID")
                views(root, state)
                return state
        row["timestamp"] = int(time.time())
        plan = json.loads((root / "PLAN.json").read_text())
        transition(state, row, plan, row["timestamp"])
        if row["kind"] == "accept":
            require(row["artifact"] != state["history"][-1]["artifact"] and evidence != report,
                    "Supply separate independent check evidence")
            row["harness"] = reports.validate(report, state, row["timestamp"], kickoff)
        if report is not None:
            atomic(root / "evidence" / row["report_hash"], report)
        atomic(root / "evidence" / row["artifact"], evidence)
        state["history"].append(row)
        save(root, state)
        return state


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    sub = cli.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    for key in ("repo", "task", "plan", "roster"):
        init.add_argument(key, type=Path)
    init.add_argument("--seconds", type=int, required=True)
    init.add_argument("--cap-microusd", type=int, required=True)
    init.add_argument("--track", choices=("toy", "exposure"), required=True)
    init.add_argument("--previous", type=Path)
    add = sub.add_parser("record")
    add.add_argument("event", type=Path)
    add.add_argument("evidence", type=Path)
    add.add_argument("--report", type=Path)
    add.add_argument("--kickoff", type=Path)
    sub.add_parser("status")
    args = cli.parse_args()
    try:
        if args.action == "init":
            initialize(args.root, args.repo, args.task.read_text(), json.loads(args.plan.read_text()),
                       json.loads(args.roster.read_text()), args.seconds, args.cap_microusd, args.previous, track=args.track)
        elif args.action == "record":
            record(args.root, json.loads(args.event.read_text()), args.evidence.read_bytes(),
                   report=args.report.read_bytes() if args.report else None, kickoff=args.kickoff)
        state = read(args.root)
        print(dump({k: state[k] for k in ("stage", "phase", "owner", "revision", "attempts",
                                          "spent", "cap", "deadline")}), end="")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
