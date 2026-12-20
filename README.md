# autergon

Autergon is a reusable BAND Desktop software factory by [Tajudeeen](https://github.com/Tajudeeen) for Dark Factory 2026. The target track is Exposure.

This repository holds the factory inputs. No scored room, generated service or performance result is claimed here. Keep the [official kickoff](https://github.com/band-ai/starfield-buildathon-2026), practice checkout, run records and fresh result repository separate.

## Start here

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
