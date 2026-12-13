#!/usr/bin/env bash
# Build both language editions. Chinese comes from book.toml; English is the same
# source tree with six overrides, because mdBook has no --config flag and two
# book.toml files would drift. This script is the one place those overrides live.
set -euo pipefail
cd "$(dirname "$0")/.."

MD=scripts/md.sh

python3 scripts/sync-assets.py

# GitHub Pages serves a project site under /<repo>/, so both editions need to know
# their base path. Empty locally: relative links keep working from any directory,
# which is what `python3 -m http.server --directory book` relies on.
BASE="${SITE_BASE:-}"

MDBOOK_OUTPUT__HTML__SITE_URL="$BASE/" "$MD" build

MDBOOK_BOOK__TITLE="Constraints Before Generation" \
MDBOOK_BOOK__DESCRIPTION="Ontologies, Verification, and Exit Criteria for LLM Systems" \
MDBOOK_BOOK__LANGUAGE="en" \
MDBOOK_BOOK__SRC="src/en" \
MDBOOK_BUILD__BUILD_DIR="book/en" \
MDBOOK_OUTPUT__HTML__SITE_URL="$BASE/en/" \
  "$MD" build

# Landing page so opening book/index.html does the obvious thing. The language
# switcher needs /zh/ or /en/ in the path, which book/ root gives it.
cat > book/index.html <<'HTML'
<!DOCTYPE html>
<meta charset="utf-8">
<title>Constraints Before Generation</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<body style="font-family:system-ui,sans-serif;padding:3rem;line-height:1.8">
<h1>约束先于生成</h1>
<p>Constraints Before Generation</p>
<ul>
  <li><a href="zh/">中文版</a></li>
  <li><a href="en/">English edition</a></li>
</ul>
</body>
HTML

echo "built: book/zh (中文) and book/en (English)"
