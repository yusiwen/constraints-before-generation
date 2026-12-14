#!/usr/bin/env bash
# Build both language editions. Chinese comes from book.toml; English is the same
# source tree with six overrides, because mdBook has no --config flag and two
# book.toml files would drift. This script is the one place those overrides live.
set -euo pipefail
cd "$(dirname "$0")/.."

# One build at a time. Two builds write the same directories (book/, and the shared
# src trees via sync-assets), and the symptom was an occasional red build that went
# green on a rerun - the kind of failure that teaches everyone to rerun instead of
# read. Re-exec once under the lock so every line below is serialised, including the
# asset sync.
if [ -z "${CBG_BUILD_LOCKED:-}" ]; then
  exec env CBG_BUILD_LOCKED=1 python3 scripts/hold-lock.py -- bash "$0" "$@"
fi

MD=scripts/md.sh
STAGE=book.staging

# GitHub Pages serves a project site under /<repo>/, so both editions need to know
# their base path. Empty locally: relative links keep working from any directory,
# which is what `python3 -m http.server --directory book` relies on.
BASE="${SITE_BASE:-}"

# Build into a staging directory and swap at the end. A build that dies halfway (a
# broken chapter, a killed process) then leaves the previous book/ intact, instead of
# a half-written site whose remaining pages the gate's assertions would happily pass.
rm -rf "$STAGE"
BUILD_LOG=tmp/build.log
mkdir -p tmp

# mdBook runs through `nix develop` when mdbook is not on PATH, and a nix evaluation
# failure prints one line of diagnostic buried in flake output. Keep the whole log and
# show its tail on failure, so an intermittent red build leaves evidence instead of a
# bare non-zero exit.
if ! python3 scripts/sync-assets.py >> "$BUILD_LOG" 2>&1; then
  echo "build: sync-assets failed; see $BUILD_LOG" >&2; tail -20 "$BUILD_LOG" >&2; exit 1
fi

if ! MDBOOK_OUTPUT__HTML__SITE_URL="$BASE/" "$MD" build --dest-dir "$STAGE/zh" >> "$BUILD_LOG" 2>&1; then
  echo "build: the zh edition failed; last 30 lines of $BUILD_LOG:" >&2
  tail -30 "$BUILD_LOG" >&2
  exit 1
fi

if ! MDBOOK_BOOK__TITLE="Constraints Before Generation" \
MDBOOK_BOOK__DESCRIPTION="Ontologies, Verification, and Exit Criteria for LLM Systems" \
MDBOOK_BOOK__LANGUAGE="en" \
MDBOOK_BOOK__SRC="src/en" \
MDBOOK_OUTPUT__HTML__SITE_URL="$BASE/en/" \
  "$MD" build --dest-dir "$STAGE/en" >> "$BUILD_LOG" 2>&1; then
  echo "build: the en edition failed; last 30 lines of $BUILD_LOG:" >&2
  tail -30 "$BUILD_LOG" >&2
  exit 1
fi

mkdir -p book
rm -rf book/zh book/en
mv "$STAGE/zh" book/zh
mv "$STAGE/en" book/en

# Landing page so opening book/index.html does the obvious thing. The language
# switcher needs /zh/ or /en/ in the path, which book/ root gives it.
cat > book/index.html <<'HTML'
<!DOCTYPE html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>约束先于生成 · Constraints Before Generation</title>
<style>
  body { font-family: system-ui, -apple-system, "Segoe UI", "Noto Sans CJK SC", sans-serif;
         max-width: 46rem; margin: 0 auto; padding: 3rem 1.25rem 4rem; line-height: 1.75; }
  h1 { font-size: 1.9rem; margin: 0 0 .25rem; }
  .sub { color: #666; margin: 0 0 2rem; }
  ul.editions { list-style: none; padding: 0; font-size: 1.15rem; }
  ul.editions li { margin: .4rem 0; }
  footer { margin-top: 3rem; padding-top: 1.25rem; border-top: 1px solid #ddd;
           font-size: .875rem; color: #555; }
  code { background: #f4f4f4; padding: .1rem .3rem; border-radius: 3px; }
</style>
<body>
<h1>约束先于生成</h1>
<p class="sub">大模型应用中的本体、校验与退出条件<br>
<em>Constraints Before Generation: Ontologies, Verification, and Exit Criteria for LLM Systems</em></p>

<p>本体在 LLM 应用里是契约层，不是知识源。推论：本体的价值只能在任务评估里被证明；没有评估的本体是负债。</p>

<ul class="editions">
  <li><a href="zh/">中文版</a></li>
  <li><a href="en/">English edition</a></li>
</ul>

<footer>
<p>书里的每个数字都能用仓库里的命令复算；正文贴出的代码由门禁对着模块逐字节校验。<br>
Every number is recomputable from the repository, and every pasted code block is checked against the module it came from.</p>
<p>正文 <a href="https://github.com/yusiwen/constraints-before-generation">CC BY-NC-SA 4.0</a>；
配套代码 <a href="https://github.com/yusiwen/constraints-before-generation/blob/main/LICENSE">Apache-2.0</a>；
案例数据另计（GLEIF CC0 1.0、OFAC 美国政府作品），见附录 D。<br>
Prose CC BY-NC-SA 4.0 · code Apache-2.0 · data under neither (GLEIF CC0 1.0, OFAC as a work of the U.S. government).</p>
<p><a href="https://github.com/yusiwen/constraints-before-generation">源码与问题追踪 / source and issues</a></p>
</footer>
</body>
HTML

rm -rf "$STAGE"
echo "built: book/zh (中文) and book/en (English)"
