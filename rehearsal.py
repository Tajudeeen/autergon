"""Freeze and score an unscored, blind review of synthetic counter traces."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets

from record import dump, require


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def scenarios():
    # Each observation is independently checked against the preceding requests.
    # No service or model is executed. Only rehearsal inputs contain planted faults.
    seed = secrets.randbelow(999_998) + 1
    return [
        ("ordinary", ["read", "increment", "increment {}", "read"], {}),
        ("boundary", [1_000_000, "read", "increment", "read"], {3: 0}),
        ("unexpected", [seed, "increment {}", 0, "read", "increment", "read"],
         {4: seed + 1}),
        ("held", [seed, "increment", "read", 0, "increment {}", "increment", "read"],
         {6: 1} if secrets.randbelow(2) else {}),
    ]


def build_case(requests, faults):
    value = 0
    lines = []
    for i, request in enumerate(requests, 1):
        if type(request) is int:
            value = request
            action, reply = f"reset {request}", "204 empty"
        else:
            if request.startswith("increment"):
                value += 1
            action, reply = request, f"200 value={faults.get(i, value)}"
        lines.append(f"{i}. Client {'AB'[(i-1) % 2]} | {action} | {reply}")
    return "\n".join(lines)


def freeze(root, kickoff, conditions):
    spec = (kickoff / "challenges/toy/spec/stage-1.md").read_text()
    require(spec.strip(), "Empty practice specification")
    require(conditions["model"].strip() and conditions["tools"].strip()
            and conditions["seconds"] > 0 and conditions["cap_microusd"] >= 0
            and conditions["rounds"] > 0, "Specify common model, tools and limits")
    require(not root.resolve().is_relative_to(Path(__file__).resolve().parent)
            and not root.resolve().is_relative_to(kickoff.resolve()),
            "Keep the comparison outside both checkouts")
    root.mkdir(mode=0o700)
    cases = {}
    for index, (label, requests, faults) in enumerate(scenarios()):
        cid = secrets.token_hex(6)
        batch = "held" if label == "held" else "first"
        directory = root / batch
        directory.mkdir(exist_ok=True)
        body = f"""Practice only. Review this synthetic sequence against the specification below.
Both clients share one fresh service. Requests are sequential. A number after reset is
the input value. Read means GET counter. Increment uses an empty body unless shown.
Check only the listed response codes and values. Evaluate each row against the correct
state implied by the requests, even after a wrong reply. Independently check every row.
Return accept if all match, otherwise reject. List every wrong 1-based row number in
an array called faults. Include your reasoning and reproducible checks separately.

{build_case(requests, faults)}

{spec}"""
        (directory / f"{cid}.md").write_text(body)
        cases[cid] = dict(label=label, batch=batch, faults=sorted(faults),
                          rows=len(requests), task_hash=fingerprint(body.encode()),
                          first="AB"[index % 2])
    manifest = dict(cases=cases, conditions=conditions,
                    scorer=fingerprint(Path(__file__).read_bytes()))
    raw = dump(manifest).encode()
    (root / "private.json").write_bytes(raw)
    return fingerprint(raw)


def measure(path, case, limits):
    if not path.exists():
        return dict(status="missing")
    raw = path.read_bytes()
    item = json.loads(raw)
    require(isinstance(item, dict), "Expected an observation object")
    require(item.get("task_hash") == case["task_hash"], "Task fingerprint mismatch")
    require(type(item.get("presented")) is bool, "State whether the candidate was presented")
    for key in ("elapsed_ms", "rounds", "tokens", "spent_microusd", "interventions"):
        require(type(item.get(key)) is int and item[key] >= 0, f"Invalid {key}")
    log = path.with_suffix(".log")
    require(log.is_file() and not log.is_symlink() and log.read_bytes().strip(), "Missing raw log")
    problems = []
    if dump(item.get("conditions")) != dump(limits):
        problems.append("conditions differ")
    if (item["elapsed_ms"] > limits["seconds"] * 1000 or item["rounds"] > limits["rounds"]
            or item["spent_microusd"] > limits["cap_microusd"]):
        problems.append("over limit")
    if item["interventions"]:
        problems.append("human intervention")
    verdict = item.get("verdict")
    require(verdict in ("accept", "reject", "incomplete"), "Invalid decision")
    if verdict == "incomplete":
        require(isinstance(item.get("failure"), str) and item["failure"].strip(),
                "Describe the incomplete run")
        problems.append(item["failure"])
    else:
        require(item["presented"] and item["rounds"] and item["elapsed_ms"] and item["tokens"],
                "Completed reviews need a delivered task and measured usage")
    faults = item.get("faults")
    require(isinstance(faults, list) and all(type(i) is int and 1 <= i <= case["rows"]
            for i in faults) and len(set(faults)) == len(faults), "Invalid fault list")
    if verdict != "incomplete" and (verdict == "reject") != bool(faults):
        problems.append("verdict and findings disagree")
    actual = set(case["faults"])
    complete = verdict != "incomplete"
    return dict(status="invalid" if problems else "ok", problems=problems,
                input_hash=fingerprint(raw), log_hash=fingerprint(log.read_bytes()),
                incorrect=int(item["presented"] and bool(actual)),
                false_accept=int(verdict == "accept" and bool(actual)),
                false_reject=int(verdict == "reject" and not actual),
                correct_decision=int(verdict == ("reject" if actual else "accept")),
                correct_rows=case["rows"] - len(actual ^ set(faults)) if complete else 0,
                checked_rows=case["rows"] if complete else 0, complete=int(complete),
                **{k: item[k] for k in ("elapsed_ms", "rounds", "tokens",
                                         "spent_microusd", "interventions")})


def score(root, expected_hash):
    raw = (root / "private.json").read_bytes()
    require(fingerprint(raw) == expected_hash, "Frozen manifest changed")
    manifest = json.loads(raw)
    require(fingerprint(Path(__file__).read_bytes()) == manifest["scorer"], "Scorer changed")
    cases = manifest["cases"]
    results = {}
    logs = set()
    for arm in ("A", "B"):
        folder = root / arm
        require(not {p.stem for p in folder.glob("*.json")} - cases.keys(), "Unexpected observations")
        rows = {}
        for cid, case in cases.items():
            task = (root / case["batch"] / f"{cid}.md").read_bytes()
            require(fingerprint(task) == case["task_hash"], "Frozen task changed")
            row = measure(folder / f"{cid}.json", case, manifest["conditions"])
            if "log_hash" in row:
                require(row["log_hash"] not in logs, "Repeated raw log")
                logs.add(row["log_hash"])
            row["batch"] = case["batch"]
            rows[cid] = row
        totals = {key: sum(r.get(key, 0) for r in rows.values()) for key in (
            "false_accept", "incorrect", "false_reject", "correct_decision", "complete",
            "correct_rows", "checked_rows", "elapsed_ms", "tokens", "rounds", "spent_microusd",
            "interventions")}
        totals["false_accept_rate"] = (totals["false_accept"] / totals["incorrect"]
                                       if totals["incorrect"] else None)
        results[arm] = dict(totals=totals, cases=rows)
    valid = all(row["status"] == "ok" for arm in results.values() for row in arm["cases"].values())
    outcome = "inconclusive"
    if valid:
        for left, right in (("A", "B"), ("B", "A")):
            a, b = results[left]["totals"], results[right]["totals"]
            if (a["incorrect"] == b["incorrect"] > 0 and a["false_accept"] < b["false_accept"]
                    and a["false_reject"] <= b["false_reject"]
                    and a["correct_rows"] >= b["correct_rows"]
                    and all(results[left]["cases"][cid]["correct_rows"] >=
                            results[right]["cases"][cid]["correct_rows"] for cid in cases)):
                outcome = left
    return dict(scope="synthetic practice traces only", manifest=expected_hash,
                conditions=manifest["conditions"],
                scheduled_per_arm=len(cases), comparable=valid, lower_false_acceptance=outcome,
                arms=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    start = sub.add_parser("freeze")
    start.add_argument("kickoff", type=Path)
    start.add_argument("root", type=Path)
    for name in ("model", "tools", "seconds", "rounds", "cap-microusd"):
        start.add_argument("--" + name, type=str if name in ("model", "tools") else int,
                           required=True)
    finish = sub.add_parser("score")
    finish.add_argument("root", type=Path)
    finish.add_argument("fingerprint")
    args = parser.parse_args()
    try:
        if args.action == "freeze":
            limits = {k: v for k, v in vars(args).items() if k not in ("action", "root", "kickoff")}
            print(freeze(args.root, args.kickoff, limits))
        else:
            result = score(args.root, args.fingerprint)
            print(json.dumps(result, indent=2))
            return 0 if result["comparable"] else 2
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
