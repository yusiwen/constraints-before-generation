#!/usr/bin/env bash
# Preview both editions at http://localhost:8080 so the language button has
# somewhere real to go. (A bare `mdbook serve` serves one build from its root,
# where the switcher correctly disables itself.)
set -euo pipefail
cd "$(dirname "$0")/.."

bash scripts/build.sh
echo
echo "preview: http://localhost:${PORT:-8080}/zh/  and  /en/"
exec env -u PYTHONPATH python3 -m http.server "${PORT:-8080}" --directory book
