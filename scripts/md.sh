#!/usr/bin/env bash
# mdbook, or mdbook out of the flake's devShell when it is not on PATH.
# Every other script calls this so a laptop and CI take the same path.
#
# Two fallbacks, and the second one exists because its absence produced an
# intermittent red build: `nix` is on PATH in an interactive shell and often is not in
# a non-interactive one (a cron job, an editor's build task, an agent's subprocess), so
# the build failed with "exec: nix: not found" depending on who started it. Locating the
# standard profile paths makes the script independent of the caller's PATH; failing with
# a sentence that says what to install makes the remaining case diagnosable.
set -euo pipefail

if command -v mdbook >/dev/null 2>&1; then
  exec mdbook "$@"
fi

for candidate in /nix/var/nix/profiles/default/bin/nix "$HOME/.nix-profile/bin/nix"; do
  if [ -x "$candidate" ]; then
    exec "$candidate" --extra-experimental-features 'nix-command flakes' develop --command mdbook "$@"
  fi
done

if command -v nix >/dev/null 2>&1; then
  exec nix --extra-experimental-features 'nix-command flakes' develop --command mdbook "$@"
fi

cat >&2 <<'MSG'
md.sh: neither mdbook nor nix is available.

  Install mdBook 0.5 or newer, or install Nix so `nix develop` can supply it:

    nix develop --command bash scripts/build.sh

MSG
exit 127
