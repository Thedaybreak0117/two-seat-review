#!/usr/bin/env python3
"""check_votes.py — mechanically verify that review verdicts were collected.

A verdict counts as collected only when its file exists, is non-empty, and
contains the vote marker (default: a line starting with "Vote:"). An empty
file, a missing file, or a file without the marker is NOT collected — note
it and re-run that seat; do not paper over it in the integration.

Usage:
  python3 check_votes.py <verdict-file> [<verdict-file> ...]
  python3 check_votes.py --dir <output-dir>     # verdict-*.md in the dir
  python3 check_votes.py --marker "Vote:" <verdict-file> ...

Options:
  --form long   Weaker check for long-form verdicts that were not asked to
                use the marker: non-empty and containing a conclusion word
                (Approve / Reject / Conclusion / 可 / 不可 / 結論). Prefer
                the default strict form for new briefs.

Exit codes: 0 = all collected / 1 = some not collected / 2 = usage error.
This script is read-only; it never modifies verdict files.
"""
import argparse
import re
import sys
from pathlib import Path

LONG_MARKERS = ("Approve", "Reject", "Conclusion", "可", "不可", "結論")
DIR_PATTERNS = ("verdict-*.md", "*-vote.md", "seat-*.md")


def check(path: Path, marker: str, form: str = "strict") -> str:
    if not path.is_file():
        return "MISSING"
    data = path.read_bytes()
    if len(data) == 0:
        return "EMPTY"
    text = data.decode("utf-8", errors="replace")
    pattern = re.compile(r"^" + re.escape(marker), re.MULTILINE)
    if pattern.search(text):
        return "OK"
    if form == "long" and any(m in text for m in LONG_MARKERS):
        return "OK"
    return "NO_MARKER"


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Verify verdict files exist, are non-empty, and carry the vote marker.")
    ap.add_argument("files", nargs="*", help="verdict file paths")
    ap.add_argument("--dir", help="output directory (verdict files are picked up automatically)")
    ap.add_argument("--marker", default="Vote:",
                    help="vote marker a verdict must contain at line start (default: 'Vote:')")
    ap.add_argument("--form", choices=["strict", "long"], default="strict",
                    help="long = weaker conclusion-word check for long-form verdicts")
    args = ap.parse_args()

    paths = [Path(f) for f in args.files]
    if args.dir:
        d = Path(args.dir)
        seen = set()
        for pat in DIR_PATTERNS:
            for p in sorted(d.glob(pat)):
                if ".stderr" not in p.name and p not in seen:
                    seen.add(p)
                    paths.append(p)
    if not paths:
        print("no verdict files given", file=sys.stderr)
        return 2

    fail = 0
    for p in paths:
        status = check(p, marker=args.marker, form=args.form)
        if status != "OK":
            fail = 1
        print(f"{status:10s} {p}")
    if fail:
        print("some verdicts are not collected; re-run the missing seats "
              "before integrating.", file=sys.stderr)
        return 1
    print(f"all {len(paths)} verdict(s) collected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
