#!/usr/bin/env bash
# mdbook, or mdbook out of the flake's devShell when it is not on PATH.
# Every other script calls this so a laptop and CI take the same path.
set -euo pipefail

if command -v mdbook >/dev/null 2>&1; then
  exec mdbook "$@"
fi

exec nix --extra-experimental-features 'nix-command flakes' develop --command mdbook "$@"
