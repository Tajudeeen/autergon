# First practice on Windows and Ubuntu

Use the Ubuntu terminal for the factory, OpenCode and BAND Desktop so the agents see the same paths. Docker Desktop runs on Windows. This route depends on Linux GUI support in WSL2. BAND documents Ubuntu packages. Compatibility with WSLg still needs a real launch on your machine. Keep all practice work separate from the scored run.

## 1. Check Windows

In PowerShell run `wsl.exe -l -v`. Confirm your Ubuntu distribution reports version 2. For this setup use Ubuntu 24.04 on x86-64 with Python 3.12. If you need another distribution, install it alongside the existing one with `wsl.exe --install -d Ubuntu-24.04`. Avoid resetting an existing distribution.

Install or open [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/). Select the WSL 2 engine and Linux containers. Under **Settings → Resources → WSL Integration** enable the Ubuntu distribution you will use and apply. See [Docker's instructions](https://docs.docker.com/desktop/features/wsl/). Do not install a second Docker daemon inside Ubuntu.

## 2. Prepare Ubuntu

In Ubuntu run `docker info --format '{{.OSType}}'`. Expect `linux`. Check `echo "$DISPLAY $WAYLAND_DISPLAY"`. If both values are empty, follow [Microsoft's WSLg instructions](https://learn.microsoft.com/windows/wsl/tutorials/gui-apps) before attempting a desktop launch.

For a new checkout run the following in Ubuntu. If you already cloned the project, use that checkout instead. Skip installing npm from apt if your Linux Node installation already provides it.

```bash
sudo apt update
sudo apt install git curl python3-venv npm
cd ~
git clone https://github.com/Tajudeeen/autergon.git
cd ~/autergon
bash setup.sh
```

Run the script as your usual user. It clones the organizer checkout into `~/autergon-work`, creates a virtual environment, installs the pinned harness packages, installs OpenCode locally if missing, runs the factory tests and requests Chromium. For missing BAND tools it downloads both official Ubuntu packages and uses sudo for the package installation. Review the package manager's proposed changes. It leaves your existing checkout and practice records intact. If the browser needs system libraries, run `~/autergon-work/venv/bin/python -m playwright install-deps chromium` and repeat the check.

## 3. Connect your accounts

Run `bash setup.sh login` to sign in to your own model provider through OpenCode. Skip login if your chosen model is already accessible. Use only a confirmed free model for this first practice. The recorder cannot enforce provider billing. Do not paste credentials into the roster, room, or chat.

Run `bash setup.sh desktop` to launch [BAND Desktop](https://docs.band.ai/band-desktop/install). Sign in, enable OpenCode and deselect the default Express team. If the wizard cannot find the runtime, choose Locate and select `~/autergon-work/tools/node_modules/.bin/opencode` or the absolute path of your existing Linux installation.

Leave the app open. In another Ubuntu terminal, run the following from the factory checkout.

```bash
cd ~/autergon
band doctor
bash setup.sh check
```

Confirm the daemon, account and runtime in BAND. The script checks the daemon and CLI version warning. It does not authenticate for you. If a check fails, share only the failed check names and any redacted error message. Never send full diagnostic logs containing personal data.

## 4. Configure four seats

Open **Agents → New agent**. Choose OpenCode on This Device and confirm the model, provider and reasoning effort. Set up each seat using its name and description below. Leave the working directory at the managed default initially. Do not start a task yet. Confirm each handle and allow the four seats to contact each other.

| Name | Description | Instructions file |
| --- | --- | --- |
| Director | Assigns obligations, tracks limits and reports the final decision. | director.md |
| Fabricator | Implements the assigned changes and publishes the candidate revision. | fabricator.md |
| Acceptance Engineer | Checks the exact candidate independently and records a verdict. | acceptance-engineer.md |
| Recovery Engineer | Reproduces failures and proposes bounded repairs. | recovery-engineer.md |

Run `bash setup.sh practice` in Ubuntu. Enter the actual handles, model IDs, provider names and effort settings. Accept a default handle only if it matches the one BAND shows. This generates a 15-minute, zero-paid-spend practice assignment. It does not send the assignment. Existing practice directories are never overwritten.

Set all four working directories to the absolute path printed for `toy-result`. Link each matching file from the printed mandates folder in the seat's Instructions tab. Review permissions in a dedicated practice environment, without access to personal data or unrelated repositories. Confirm each identity and runtime using `band doctor` and BAND's agent details. If any model or identity differs, fix the setup before practice.

## 5. Open the practice room

Create a new practice room with the four seats. Verify a direct mention and reply in both directions. When ready, send the full contents of `~/autergon-work/practice-01/dispatch.txt` to the Director in that room only. Keep the original history and raw reports. Stop after this practice for an independent review. The scored run needs a fresh room and result repository.

See the [factory guide](FACTORY.md) for the review procedure and the [participant guide](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md) for the competition rules.
