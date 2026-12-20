# Running Autergon

This is the setup guide for the factory. A submission needs a separate account of what actually happened. No live seat runs, costs, times, repairs or benchmark wins have been measured in this checkout.

## Prepare the host

Use a Linux shell, including WSL2 on Windows. The recorder uses POSIX file locks. Make sure Docker is running and each BAND Desktop seat can see the same absolute paths, use Git with its own identity and reach its own authenticated OpenCode runtime. Test permission to build containers and run browsers before dispatch. Keep credentials, provider logs and personal files outside the result repository. Limit unattended work to a dedicated workspace. Do not use production data.

From the factory checkout, with Python 3.12 or newer, prepare the [organizer package](https://github.com/band-ai/starfield-buildathon-2026). Skip cloning if it already exists.

```sh
git clone https://github.com/band-ai/starfield-buildathon-2026.git ../starfield-buildathon-2026
python3.12 -m venv ../starfield-buildathon-2026/.venv
. ../starfield-buildathon-2026/.venv/bin/activate
python -m pip install -r ../starfield-buildathon-2026/harness/requirements.txt
python -m playwright install chromium
python prepare.py check ../starfield-buildathon-2026
python -m unittest discover -s tests -v
```

The probe checks installed tools and launches a blank browser. It cannot tell if a seat is signed in, if its sandbox sees the right checkout or if the model has available credit. Confirm these in BAND. Keep the provider's actual spending limit in force. The record utility checks reported totals at handoff time and cannot stop an external process or independently meter billing.

## Rehearsal

1. Check for any active scored room first. Leave it untouched. Use separate practice identities or a clean practice context. Give the seats the display names in the README. Populate a private roster with the handles BAND assigned. Match the harness, provider, exact model ID and effort shown in each seat. Use no credentials in the roster.
2. Generate an unscored workspace with the command below. The example allows 15 minutes and zero paid usage. It creates a new local repository, writes generic mandates, and includes the first official toy specification in a private dispatch. It sends nothing and refuses to overwrite an existing directory.
3. Load one generated mandate per seat. Confirm all seats can answer a direct mention. Send the generated dispatch to the Director in the practice room. Check that the Director sends the complete assignment to each recipient and receives directed replies. Keep the original messages.
4. Look for a clean committed candidate, an independently derived checklist and a fresh verification against that commit. A first-pass success is valid. Never stage disagreements. Follow the service's own start instructions from a clean checkout. Record failed checks as well as successes.

```sh
python prepare.py practice ../starfield-buildathon-2026 roster.json ../practice-01 --seconds 900
```

The Director coordinates. The Fabricator implements. The Acceptance Engineer alone issues verdicts. The Recovery Engineer investigates boundaries during normal work, then diagnoses failures and implements only assigned repairs. If the fourth seat is unreliable in rehearsal, repeat practice with the three core seats and let the Director diagnose. Freeze the chosen roster and limits before the scored run.

## Recording a stage

BAND carries the actual work. The Director alone writes the private records described by its mandate. Use a new record directory for each stage. Before a stage folder exists, save the complete current task as text and the requirement map as JSON. Under each requirement ID include the fields `requirement`, `owner` (exact handle), `depends` (array of IDs) and `check`. Use a fresh, shared result repository root. Keep all evidence outside it.

For example, given these environment variables for the current assignment, the Director runs

```sh
python record.py "$RUN" init "$REPO" "$TASK" "$PLAN" "$ROSTER" --seconds "$SECONDS_LEFT" --cap-microusd "$CAP" --track "$TRACK"
python record.py "$RUN" record "$EVENT" "$RAW_EVIDENCE"
python record.py "$RUN" status
```

Use `toy` for practice and `exposure` only for the real track. For each later stage, append `--previous "$PREVIOUS_RUN"` to the initialization command before copying the prior folder forward. Use the remaining agreed allowance across all seats. A zero cap admits only zero reported spend. Include setup time and costs. Stop when either allowance is exhausted or cannot be established. For a stop, give the last measured spend and disclose any unavailable usage.

Each event is a separate JSON object. Supply `kind`, stable handoff `id`, sender `seat` and cumulative integer `spent` in micro-USD for this stage. Provide the actual command output, logs or room evidence separately. The Director's generated mandate includes the field contract.

| Event | Required details |
| --- | --- |
| candidate | Full current Git revision, command, observed, exceptions |
| accept or reject | Same details plus expected, passed, total and checks keyed by obligation ID with pass, fail or unchecked. Rejection needs requirement and action. |
| retry, repair or replan | Rejected revision and requirement, classification, hypothesis, observed and action |
| stop | Observed blocker and exceptions |

For an acceptance, replace the ordinary record command with the following. The independent check counts belong in the verdict. The recorder extracts the organizer counts separately.

```sh
python record.py "$RUN" record "$EVENT" "$INDEPENDENT_LOG" --report "$OUT/report.json" --kickoff "$KICKOFF"
```

Use the original per-stage report from an unfiltered isolated run started **after** recording the candidate. Supply only the trusted organizer package as the kickoff path. The recorder runs its validator in a separate Python process, verifies the track, revision, timestamps and stage claim, checks cumulative counts and requires the expected next-suite probe outcome. A rejection can include a failed report with `--report`. Keep the original output directory for every attempt. No local report establishes its own authenticity. Run a fresh verification before release.

The recorder checks a clean checkout and rejects symlinks or nested repositories anywhere in the committed tree. It compares frozen folders and checks the history after the prior accepted revision, including edits later reverted. Uncommitted changes that leave no trace in Git still require review of the original room. A repair requires a new descendant commit. A transient environment issue may be retried once. Repeated failures require a new explanation and replanning. Acceptance requires all obligations marked pass, a positive full pass count and exceptions set to `none`. Keep rejected candidates in history. Do not reset, squash or edit prior work.

The authoritative STATE.json is atomically replaced under a writer lock. TASK.md and PLAN.json are checked against their initial digests. Each raw attachment is copied into evidence by content digest. DECISIONS.jsonl, FAILURES.jsonl and CHECKPOINTS.jsonl are derived from the growing history. If interrupted during export, replay the exact same event and evidence to rebuild those views. A conflicting ID fails. RESULT.json records a terminal outcome. For a partial outcome, only the locked earlier trees count. The last attempted revision may be unapproved.

The recorder trusts the Director's transcription. It cannot authenticate a seat, judge the substance of a log, prevent someone rewriting local files or prove a clean independent run. Cross-check the original BAND export, Git history, raw reports and provider usage before making any claim.

## Scored run and review

Follow the [participant guide](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md). Use a fresh room, a fresh result repository, cleared shared memory and the actual frozen mandates. Audit all other standing instructions. Keep this guide and the human planning material out of seat context. Use the organizer's lead dispatch with absolute workspace paths and the generic record utility location and agreed limits. Never relay advice, verdicts or logs into a live stage. Seats open only the active specification and finalize each stage before reading the next.

Require a clean standalone build, a matching isolated stage claim and independent checks of the written requirements. Run one evaluation at a time. Preserve every report in a new directory. Keep the full unmodified room export and each seat's exact mandate. Generate usage with the official tool. Add OpenCode model, provider, effort, elapsed time, tokens and spend from actual logs to the final factory write-up, marking any missing measurements. Verify no credentials, submodules, symlinks or private artifacts would be published.

From the kickoff checkout use the real workspace and fresh result path for the following commands.

```sh
python -m harness usage "$WORKSPACE" --out "$RESULT/usage.json"
python -m harness check "$RESULT" --track exposure
python -m harness run --track exposure --repo "$RESULT" --all --mode isolated
```

Repeat the checks against a fresh clone. Check the original messages against the revisions and the tests that actually ran. A passing offline check alone leaves the service build and the authenticity of the room unverified.

## Measuring value

During practice, freeze expected behavior for a normal task, a boundary and a failure before either implementation. Use the same tasks, available model tier, tools, time and spend limits for individual and team runs. Reserve a variation for validation. Report incorrect acceptances over incorrect candidates actually presented, obligations met over obligations checked, interventions, failures, elapsed time and cost. An empty denominator is unmeasured. Only claim improvement when the error rate falls without lost correctness or exceeded budgets.

For the generated service, compare against the organizer's starting policy under identical preselected local quarters. Preserve invalid runs, audit failures, latency, losses and violations by revision. Keep fresh validation quarters separate and label all results as local estimates. Never infer a hidden score.
