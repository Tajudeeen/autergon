# autergon

Autergon is a reusable BAND Desktop software factory by [Tajudeeen](https://github.com/Tajudeeen) for Dark Factory 2026. The target track is Exposure.

This repository holds the factory inputs. No scored room, generated service or performance result is claimed here. Keep the [official kickoff](https://github.com/band-ai/starfield-buildathon-2026), practice checkout, run records and fresh result repository separate.

## Setting up from scratch

On Windows with Ubuntu, start with the [WSL2 setup guide](SETUP.md). The installer prepares a private workspace, checks the local runtime and leaves authentication and room creation to the account owner.

## Manual setup

Use Python 3.12 or newer. From this directory, with the [official environment](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md#prepare) activated, run

```sh
python -m unittest discover -s tests -v
python prepare.py check ../starfield-buildathon-2026
```

The local checks return a nonzero exit code for missing prerequisites. Confirm Desktop identities, authenticated models, permissions, budget limits and direct replies in BAND separately.

Create four OpenCode seats named Director, Fabricator, Acceptance Engineer and Recovery Engineer. Copy `roster.example.json` to a private `roster.json` and enter actual @handles, model IDs, providers and any applicable effort levels. Never enter keys. Generate the exact seat instructions in a fresh directory.

```sh
python prepare.py mandates roster.json ../practice-mandates
```

Load only each rendered file into its corresponding seat. Keep the human plan, research and practice memory outside the run. The templates alone are incomplete. The optional three-seat mode delegates diagnosis to the Director if Recovery Engineer proves unreliable in practice. Never change a running team's roster.

## Rehearse before dispatch

[Follow the factory guide](FACTORY.md) for environment setup, the practice room, record format and release checks. With a completed private roster, this creates an isolated practice workspace with the first official toy assignment. The example permits zero paid spend.

```sh
python prepare.py practice ../starfield-buildathon-2026 roster.json ../practice-01 --seconds 900
```

The command does not send messages or trigger a run. The Director uses [record.py](record.py) to preserve the evidence behind each decision. The [tests](tests/) use disposable local Git repositories and synthetic records. They cannot establish real collaboration or contest eligibility.

## What the checks prove

Before accepting a stage, the recorder validates the isolated report from the trusted organizer checkout against the candidate revision and preserves a separate independent review log. To include the organizer compatibility test, set `AUTERGON_KICKOFF` to the absolute path of that checkout before running the tests. This test uses synthetic report metadata.

The [blind review exercise](REHEARSAL.md) compares two reviewers against identical practice inputs. It is separate from the planned live toy build. No agent performance measurements have been collected.
