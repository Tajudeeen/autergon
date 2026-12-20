#!/usr/bin/env bash
# Run as your ordinary Linux user, from Ubuntu or a WSL2 Ubuntu terminal.
set -euo pipefail
umask 077
factory=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
work="$HOME/autergon-work"
kickoff="$work/starfield-buildathon-2026"
tools="$work/tools"
python="$work/venv/bin/python"
upstream=https://github.com/band-ai/starfield-buildathon-2026.git
export PATH="$tools/node_modules/.bin:$work/venv/bin:$PATH"

fail() { printf 'STOP  %s\n' "$*" >&2; exit 1; }

check_host() {
    [[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] ||
        fail "Use x86-64 Ubuntu. On Windows, open Ubuntu under WSL2."
    [[ $EUID != 0 ]] || fail "Run as a regular user. Do not run the whole script under sudo."
    [[ "$work" != "$factory" && "$work" != "$factory/"* ]] ||
        fail "Keep the factory clone outside $work."
    [[ ! -L "$work" ]] || fail "Use a real private workspace directory."
}

prepare_tools() {
    local interpreter
    interpreter=$(command -v python3.12 || command -v python3 || true)
    [[ -n "$interpreter" ]] && "$interpreter" -c 'import sys; sys.exit(sys.version_info < (3,12))' ||
        fail "Use Python 3.12 or newer with venv. Ubuntu 24.04 includes Python 3.12."
    command -v git >/dev/null || fail "Install Git in Ubuntu."
    mkdir -p "$work"
    if [[ ! -e "$kickoff" ]]; then
        git clone --depth 1 "$upstream" "$kickoff"
    fi
    [[ -d "$kickoff/.git" && ! -L "$kickoff" ]] ||
        fail "Existing kickoff path is not a checkout. Nothing was overwritten."
    [[ $(git -C "$kickoff" remote get-url origin) == "$upstream" ]] ||
        fail "Unexpected kickoff origin. Leave that checkout untouched."
    [[ -z $(git -C "$kickoff" status --porcelain) ]] ||
        fail "The kickoff checkout contains changes. Preserve them and inspect before setup."
    if [[ ! -x "$python" ]]; then
        "$interpreter" -m venv "$work/venv" || fail "Install python3-venv in Ubuntu, then retry."
    fi
    "$python" -m pip install --disable-pip-version-check -r "$kickoff/harness/requirements.txt"
    if [[ $(command -v opencode || true) == /mnt/* ]]; then
        fail "A Windows OpenCode launcher is on PATH. Use a Linux OpenCode installation in Ubuntu."
    fi
    if ! command -v opencode >/dev/null; then
        command -v npm >/dev/null || fail "Install Linux npm or OpenCode, then retry."
        [[ $(command -v npm) != /mnt/* ]] || fail "Use Linux npm in Ubuntu."
        npm install --no-fund --no-audit --prefix "$tools" @opencode/cli@2.6.5
    fi
    opencode --version
    "$python" -m unittest discover -s "$factory/tests" -q
    "$python" -m playwright install chromium || {
        printf '%s\n' 'Full Chromium download failed. Trying the official headless shell.'
        "$python" -m playwright install --only-shell chromium || return 1
    }
}

install_band() (
    if command -v band-desktop >/dev/null && command -v band >/dev/null; then
        printf '%s\n' 'BAND Desktop and CLI already installed.'
        exit 0
    fi
    [[ -n ${DISPLAY:-} || -n ${WAYLAND_DISPLAY:-} ]] ||
        fail "No Linux GUI detected. Check WSLg or use a Linux desktop."
    for tool in apt curl sudo dpkg-deb; do
        command -v "$tool" >/dev/null || fail "Ubuntu setup requires $tool."
    done
    packages=$(mktemp -d)
    trap 'rm -f -- "$packages/band-amd64.deb" "$packages/jam-amd64.deb"; rmdir -- "$packages"' EXIT
    cd "$packages"
    for name in band jam; do
        file="$name-amd64.deb"
        curl --fail --location --proto '=https' --proto-redir '=https' --retry 2 \
            --output "$file" "https://downloads.band.ai/desktop/latest/linux/$file"
        [[ $(dpkg-deb -f "$file" Architecture) == amd64 ]] || fail "Wrong architecture for $file."
        dpkg-deb -f "$file" Package Version
    done
    sudo apt install ./band-amd64.deb ./jam-amd64.deb
)

check_tools() {
    [[ -x "$python" ]] || fail "Run bash setup.sh first."
    "$python" "$factory/prepare.py" check "$kickoff"
}

check_host
cd "$factory"
case "${1:-install}" in
    install)
        prepare_tools
        install_band
        printf '%s\n' 'Next run bash setup.sh login, then bash setup.sh desktop.'
        ;;
    login) exec opencode auth login ;;
    desktop) exec band-desktop ;;
    check) check_tools ;;
    practice)
        check_tools
        "$python" "$factory/prepare.py" team "$kickoff" "$work/practice-01"
        ;;
    *) fail "Choose install, login, desktop, check or practice." ;;
esac
