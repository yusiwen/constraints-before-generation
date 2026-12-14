#!/usr/bin/env python3
"""Run a command while holding an exclusive lock.

Why this exists: `scripts/build.sh` writes into `book/`, and two builds running at
once - a manual one and one started by `scripts/verify.sh`, or two CI jobs on the same
runner - interleave writes into the same directories. Locally that showed up as an
occasional red build that went green on the next run, which is the worst kind of
failure: it teaches everyone to rerun instead of read.

The lock is an `fcntl.flock` on `tmp/.build.lock` rather than a `mkdir` lock, because
the kernel releases it when the process dies. A killed build therefore cannot leave a
stale lock behind, which is the failure mode that makes people stop using locks.

Waiting, not failing, is deliberate: a build that finds the lock held is not in
trouble, it is second in line. The wait is announced once, so a hung build is visible
rather than silent.
"""

from __future__ import annotations

import argparse
import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "tmp" / ".build.lock"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--timeout", type=float, default=900.0, help="seconds to wait for the lock")
    ap.add_argument("cmd", nargs=argparse.REMAINDER, help="command to run, after --")
    args = ap.parse_args()

    cmd = args.cmd[1:] if args.cmd and args.cmd[0] == "--" else args.cmd
    if not cmd:
        print("hold-lock: nothing to run (use: hold-lock.py -- <command>)", file=sys.stderr)
        return 2

    LOCK.parent.mkdir(parents=True, exist_ok=True)
    handle = open(LOCK, "w")
    started = time.monotonic()
    announced = False
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if not announced:
                holder = LOCK.read_text(encoding="utf-8").strip() if LOCK.exists() else ""
                print(
                    f"build lock: held{(' by ' + holder) if holder else ''}; waiting",
                    file=sys.stderr,
                )
                announced = True
            if time.monotonic() - started > args.timeout:
                print(f"build lock: gave up after {args.timeout:.0f}s", file=sys.stderr)
                return 2
            time.sleep(0.2)

    handle.seek(0)
    handle.truncate()
    handle.write(f"pid {os.getpid()} since {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    handle.flush()

    try:
        return subprocess.call(cmd)
    finally:
        fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


if __name__ == "__main__":
    sys.exit(main())
