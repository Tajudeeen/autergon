# Blind review exercise

This is a small, optional practice comparison of acceptance decisions. It measures whether a reviewer catches incorrect responses in a supplied trace. It cannot establish software delivery speed, prove real collaboration or replace the live toy build. Keep this material outside all scored seat contexts.

## Freeze the comparison

Use a fresh private directory outside both checkouts. Set the same model ID, available tools and limits for each case. For the team these are aggregate limits. One round means one review attempt from dispatch through verdict, including internal handoffs. The example allows one attempt and zero paid spend.

```sh
python rehearsal.py freeze "$KICKOFF" "$STUDY" --model "$MODEL" --tools "$TOOLS" \
  --seconds 900 --rounds 1 --cap-microusd 0
```

Save the printed fingerprint separately before either reviewer begins. The new directory contains three initial tasks, one held variation and a private manifest with the expected outcomes, task fingerprints, limits and which arm goes first. Preserve the same scorer version. The scorer refuses a changed manifest or input.

Assign A and B to a single coding agent with its usual checks and the four-seat team by a coin flip. Record the mapping privately before dispatch. Keep it from the evaluator until both arms are scored. Use independent fresh contexts, with no access to the study directory, answer key, scorer source or the other arm's work. Each arm gets the same individual task file and limits. Give both the chance to perform their own checks. Send only the tasks in `first` initially. Freeze both sets of answers before releasing `held` to either. Never send this exercise into the scored room.

## Collect observations

For each case keep the actual unedited review trace as `A/<case-id>.log` or `B/<case-id>.log`. Next to it save the same stem with a `.json` extension. Use the fields below.

| Field | What to record |
| --- | --- |
| task_hash | Fingerprint of the exact bytes delivered, checked against the private manifest |
| conditions | Actual model, tools, seconds, rounds and cap_microusd using the manifest's keys |
| presented | Whether the arm received the candidate, as a boolean |
| verdict | `accept`, `reject` or `incomplete` |
| faults | Array of all rows the reviewer identified as incorrect, starting at 1 |
| elapsed_ms, tokens, rounds, spent_microusd | Actual integer totals across the arm, including failures |
| interventions | Human inputs beyond the initial assignment |
| failure | Explanation for an incomplete run |

Preserve timeouts and unavailable measurements. Leave the observation absent when a measurement cannot be substantiated and keep the raw logs. Do not substitute zero. Keep secrets out of recordings.

## Score before revealing the mapping

```sh
python rehearsal.py score "$STUDY" "$FINGERPRINT"
```

The command prints counts per case and per arm. It exits with code 2 for incomplete or incompatible evidence. The false acceptance rate divides the number of accepted faulty candidates by the number of faulty candidates actually delivered. A zero denominator is unmeasured. An incorrect rejection of a valid candidate also counts against the reviewer. Each response row is one obligation. Missing decisions do not earn credit for any rows.

A lower false acceptance rate is reported only when both arms completed the same cases within limits, without intervention, and the arm with fewer false acceptances had no additional false rejections or loss of row accuracy on any case. Otherwise the result is inconclusive. Check each raw log, including timing and usage, before drawing conclusions. The scorer cannot authenticate submitted measurements. Report denominators and tradeoffs even when the direction is clear. Four synthetic cases cannot predict performance on the scored track.
