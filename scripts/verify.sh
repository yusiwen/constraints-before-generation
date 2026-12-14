#!/usr/bin/env bash
# The book's only entry point for verification. Non-zero on any failure.
#   bash scripts/verify.sh    gate selftest + gate + both builds + build assertions
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

FAIL=0
FAILED=""

run() {
  local name="$1"; shift
  echo
  echo "== ${name} =="
  if "$@"; then return 0; fi
  echo "[FAIL] ${name}"
  FAIL=1
  FAILED="${FAILED}${name}; "
}

# The selftest runs first: a checker that has quietly stopped being able to fail
# reports success for every step after it.
run "gate selftest"     env -u PYTHONPATH python3 scripts/gate.py --selftest
run "gate"              env -u PYTHONPATH python3 scripts/gate.py --quiet
run "case data"         env -u PYTHONPATH python3 scripts/fetch-case.py --check
run "bad samples"       env -u PYTHONPATH python3 scripts/build-bad-samples.py --check
run "annotation packet" env -u PYTHONPATH python3 scripts/build-annotation.py --check
# The committed runs/ artefacts are a record of one run, not a build output;
# verify writes to tmp/ so a passing check does not dirty the tree.
run "case run"          env -u PYTHONPATH python3 -m cbg.run --quiet --out tmp/verify-run
run "chapter 2 minimal" env -u PYTHONPATH python3 -m cbg.minimal --quiet --out tmp/verify-ch2
run "chapter 5 cost"      env -u PYTHONPATH python3 -m cbg.cost --quiet --out tmp/verify-ch5
run "chapter 6 insertion" env -u PYTHONPATH python3 -m cbg.insertion --quiet --out tmp/verify-ch6
run "chapter 7 gate"     env -u PYTHONPATH python3 -m cbg.builder_gate --quiet --out tmp/verify-ch7
run "chapter 8 arms"    env -u PYTHONPATH python3 -m cbg.entity_eval --quiet --out tmp/verify-ch8
run "chapter 9 graph"   env -u PYTHONPATH python3 -m cbg.graph_query --quiet --out tmp/verify-ch9
run "chapter 10 workshop" env -u PYTHONPATH python3 -m cbg.workshop --quiet --out tmp/verify-ch10
run "chapter 11 extraction" env -u PYTHONPATH python3 -m cbg.extraction --quiet --out tmp/verify-ch11
run "chapter 12 policy"  env -u PYTHONPATH python3 -m cbg.degradation --quiet --out tmp/verify-ch12
run "chapter 13 drift"   env -u PYTHONPATH python3 -m cbg.drift --quiet --out tmp/verify-ch13
run "chapter 14 wiring"  env -u PYTHONPATH python3 -m cbg.wiring --quiet --out tmp/verify-ch14
run "chapter 15 ledger"  env -u PYTHONPATH python3 -m cbg.ledger --quiet --out tmp/verify-ch15
run "chapter 18 operations" env -u PYTHONPATH python3 -m cbg.operations --quiet --out tmp/verify-ch18
run "appendix B expressions" env -u PYTHONPATH python3 -m cbg.expressions --quiet --out tmp/verify-expB
run "appendix C linter"  env -u PYTHONPATH python3 -m cbg.evallint --quiet --out tmp/verify-expC
run "appendix E standards" env -u PYTHONPATH python3 -m cbg.standards --quiet --out tmp/verify-expE
run "chapter 17 attrib"  env -u PYTHONPATH python3 -m cbg.attribution --quiet --out tmp/verify-ch17
run "chapter 19 anti"    env -u PYTHONPATH python3 -m cbg.antipatterns --quiet --out tmp/verify-ch19
run "chapter 20 exit"    env -u PYTHONPATH python3 -m cbg.exit_criteria --quiet --out tmp/verify-ch20
run "pasted code"        python3 scripts/check-pasted-code.py --quiet
run "licences"           python3 scripts/check-licences.py --quiet
run "build lock"        bash scripts/test-build-lock.sh
run "build"             bash scripts/build.sh

echo
echo "== build assertions =="
assert() {
  if eval "$1"; then echo "ok   $2"; else echo "[FAIL] $2"; FAIL=1; FAILED="${FAILED}$2; "; fi
}
assert "test -f book/zh/index.html && test -f book/en/index.html" "both editions built"
assert "grep -q 'theme/lang' book/zh/01-anatomy-of-a-failure/index.html" "zh page loads the switcher"
assert "grep -q 'theme/lang' book/en/01-anatomy-of-a-failure/index.html" "en page loads the switcher"
assert "grep -q '"zh"' theme/lang.js && grep -q '"en"' theme/lang.js" "switcher knows both languages"
assert "grep -q 'CC BY-NC-SA' book/index.html && grep -q 'Apache-2.0' book/index.html" "landing page states both licences"
assert "diff <(ls book/zh/*/index.html | wc -l) <(ls book/en/*/index.html | wc -l)" "same page count in both builds"

# Every page SUMMARY promises must reach disk. A summary entry that mdBook silently drops
# (a top-level link after a list, for instance) leaves an empty directory and a 404 on the
# published site - which is exactly how the appendices went missing until chapter 22 of the
# build log was read. Parse the summary, check the artefact.
missing=""
for lang in zh en; do
  while read -r rel; do
    [ -z "$rel" ] && continue
    page="${rel%.md}"
    page="${page%index}"
    [ -f "book/$lang/${page}index.html" ] || missing="$missing $lang:$rel"
  done < <(grep -o '([^)]*\.md)' "src/$lang/SUMMARY.md" | tr -d '()')
done
assert "[ -z \"$missing\" ]" "every summary page rendered (${missing:-all present})"

echo
if [ "$FAIL" -ne 0 ]; then
  echo "verify: FAILED -> ${FAILED}"
  exit 1
fi
echo "verify: all checks passed"
