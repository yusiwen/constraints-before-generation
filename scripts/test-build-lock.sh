#!/usr/bin/env bash
# Prove the build lock actually serialises, and that a killed build does not leave it
# stuck. A lock nobody has tested is a comment with a syscall in it.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 - <<'PY'
import subprocess
import sys
import time

HOLD = [sys.executable, "scripts/hold-lock.py", "--"]
problems = []

# 1. Two holders, the second must wait for the first.
started = time.monotonic()
first = subprocess.Popen(HOLD + ["sleep", "1.0"])
time.sleep(0.15)
second = subprocess.run(HOLD + ["sleep", "1.0"], capture_output=True, text=True)
first.wait()
elapsed = time.monotonic() - started

if second.returncode != 0:
    problems.append(f"the waiting holder exited {second.returncode}")
if "waiting" not in second.stderr:
    problems.append("the waiting holder said nothing, so a hang would look like silence")
if elapsed < 1.8:
    problems.append(f"two 1s holders finished in {elapsed:.2f}s: they ran concurrently")

# 2. A killed holder must release the lock (flock is released by the kernel).
victim = subprocess.Popen(HOLD + ["sleep", "10"])
time.sleep(0.3)
victim.kill()
victim.wait()
reacquire_start = time.monotonic()
after = subprocess.run(HOLD + ["true"], capture_output=True, text=True)
reacquire = time.monotonic() - reacquire_start

if after.returncode != 0:
    problems.append("the lock could not be reacquired after the holder was killed")
if reacquire > 1.0:
    problems.append(f"reacquiring after a kill took {reacquire:.2f}s: the lock is stuck")

if problems:
    for p in problems:
        print(f"  [FAIL] build lock: {p}", file=sys.stderr)
    sys.exit(1)
print(f"build lock: two holders serialised in {elapsed:.2f}s, a killed holder released in {reacquire:.2f}s")
PY
