#!/usr/bin/env python3
"""
git_branch_audit.py

A small utility to list local git branches with metadata: last commit date, upstream, merged status and a stale flag.

Run from inside a git repository.
"""

import argparse
import subprocess
import sys
import json
from datetime import datetime, timezone
from typing import List, Dict

DEFAULT_STALE_DAYS = 30
DEFAULT_EXCLUDE = {"main", "master", "develop"}


def run_git(args: List[str]) -> str:
    try:
        out = subprocess.check_output(["git"] + args, stderr=subprocess.PIPE)
        return out.decode("utf-8", errors="replace")
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Git command failed: git {' '.join(args)}\n{e.stderr.decode('utf-8', errors='replace')}")


def ensure_git_repo():
    try:
        run_git(["rev-parse", "--is-inside-work-tree"])  # raises on failure
    except Exception as e:
        print("Error: not a git repository (or git not installed). Run this inside a git repo.")
        sys.exit(2)


def get_current_branch() -> str:
    out = run_git(["rev-parse", "--abbrev-ref", "HEAD"]).strip()
    return out


def get_local_branches() -> List[Dict]:
    # Use for-each-ref to get structured info; include committerdate in ISO8601
    fmt = "%(*REFNAME:short)"  # placeholder not used
    # we'll use a format with separators
    format_string = "%(refname:short)|||%(upstream:short)|||%(committerdate:iso8601)|||%(objectname)|||%(authorname)|||%(subject)"
    out = run_git(["for-each-ref", f"--format={format_string}", "refs/heads"])  # one per line
    branches = []
    if not out.strip():
        return branches
    for line in out.splitlines():
        parts = line.split("|||")
        # Expect exactly 6 parts as per format
        if len(parts) < 6:
            # Skip malformed lines
            continue
        name, upstream, committerdate, sha, author, subject = [p.strip() for p in parts[:6]]
        # Parse committerdate like '2026-05-12 17:03:44 +0200'
        try:
            # Use fromisoformat after replacing space between date/time with 'T' if necessary
            iso = committerdate.strip()
            # Some git versions include timezone as '+0200' which is accepted by fromisoformat only with colon in timezone
            # Try parsing safely with strptime fallback
            dt = None
            try:
                # Try fromisoformat support (Python 3.7+)
                if ' ' in iso and iso.count(' ') >= 1:
                    # Replace first space with T
                    iso2 = iso.replace(' ', 'T', 1)
                else:
                    iso2 = iso
                # Fix timezone like +0200 -> +02:00
                if iso2[-5] in ['+', '-'] and iso2[-3] != ':':
                    iso2 = iso2[:-5] + iso2[-5:-2] + ':' + iso2[-2:]
                dt = datetime.fromisoformat(iso2)
            except Exception:
                # Fallback: try common format
                try:
                    dt = datetime.strptime(iso, "%Y-%m-%d %H:%M:%S %z")
                except Exception:
                    dt = None
            if dt is None:
                # As last resort, store None
                committer_dt = None
            else:
                committer_dt = dt
        except Exception:
            committer_dt = None

        branches.append({
            "name": name,
            "upstream": upstream or None,
            "last_commit_iso": committer_dt.isoformat() if committer_dt else None,
            "last_commit_dt": committer_dt,  # internal use
            "sha": sha,
            "author": author,
            "subject": subject,
        })
    return branches


def get_merged_branch_names() -> set:
    out = run_git(["branch", "--merged", "--format=%(refname:short)"])
    names = {line.strip().lstrip("*").strip() for line in out.splitlines() if line.strip()}
    return names


def summarize(branches: List[Dict], stale_days: int, exclude: set, show_merged: bool) -> List[Dict]:
    now = datetime.now(timezone.utc)
    merged = get_merged_branch_names()
    current = get_current_branch()
    summary = []
    for b in branches:
        name = b["name"]
        if name in exclude:
            b["excluded"] = True
            summary.append({
                "name": name,
                "upstream": b.get("upstream"),
                "last_commit_iso": b.get("last_commit_iso"),
                "age_days": None,
                "merged": name in merged,
                "stale": False,
                "subject": b.get("subject"),
                "current": name == current,
                "excluded": True,
            })
            continue
        dt = b.get("last_commit_dt")
        age_days = None
        if dt:
            if dt.tzinfo is None:
                # assume UTC if no tz
                dt = dt.replace(tzinfo=timezone.utc)
            age = now - dt
            age_days = int(age.total_seconds() / 86400)
        is_merged = name in merged
        is_current = name == current
        is_stale = False
        if age_days is not None and age_days >= stale_days and not is_current:
            is_stale = True
        summary.append({
            "name": name,
            "upstream": b.get("upstream"),
            "last_commit_iso": b.get("last_commit_iso"),
            "age_days": age_days,
            "merged": is_merged,
            "stale": is_stale,
            "subject": b.get("subject"),
            "current": is_current,
            "excluded": False,
        })
    # Optionally we could filter merged branches, but keep them; the flag is informative
    return sorted(summary, key=lambda x: (x["stale"] is False, x["age_days"] if x["age_days"] is not None else 0), reverse=True)


def print_table(summary: List[Dict], quiet: bool = False):
    # Compute simple column widths
    cols = ["BRANCH", "UPSTREAM", "LAST COMMIT", "AGEd", "MERGED", "STALE", "SUBJECT"]
    rows = []
    for s in summary:
        last = s["last_commit_iso"][:10] if s["last_commit_iso"] else "-"
        age = str(s["age_days"]) + "d" if s["age_days"] is not None else "-"
        merged = "yes" if s["merged"] else "no"
        stale = "yes" if s["stale"] else "no"
        upstream = s["upstream"] or "-"
        subj = s["subject"] or ""
        name = s["name"] + ("*" if s.get("current") else "")
        rows.append([name, upstream, last, age, merged, stale, subj])
    # widths
    widths = [max(len(r[i]) for r in ([cols] + rows)) for i in range(len(cols))]
    fmt = "  ".join("{:<%d}" % w for w in widths)
    if not quiet:
        print(fmt.format(*cols))
        print("  ".join("-" * w for w in widths))
    for r in rows:
        print(fmt.format(*r))


def parse_args():
    p = argparse.ArgumentParser(description="Audit local git branches and flag stale ones.")
    p.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS,
                   help=f"Mark branches older than N days as stale (default: {DEFAULT_STALE_DAYS})")
    p.add_argument("--json", action="store_true", dest="as_json",
                   help="Output JSON instead of a table")
    p.add_argument("--exclude", action="append", default=[], help="Branch name to exclude (can repeat)")
    p.add_argument("--show-merged", action="store_true", help="Include merged flag explicitly (default behavior shows merged status)")
    p.add_argument("--quiet", action="store_true", help="Reduce output noise")
    return p.parse_args()


def main():
    args = parse_args()
    ensure_git_repo()
    branches = get_local_branches()
    exclude = set(DEFAULT_EXCLUDE)
    for e in args.exclude:
        if e:
            exclude.add(e)
    summary = summarize(branches, args.stale_days, exclude, args.show_merged)
    # Remove internal last_commit_dt and excluded marker from JSON output if requested
    if args.as_json:
        serial = []
        for s in summary:
            serial.append({
                "name": s["name"],
                "upstream": s["upstream"],
                "last_commit_iso": s["last_commit_iso"],
                "age_days": s["age_days"],
                "merged": s["merged"],
                "stale": s["stale"],
                "subject": s["subject"],
                "current": s["current"],
                "excluded": s.get("excluded", False),
            })
        sys.stdout.write(json.dumps(serial, indent=2))
        sys.stdout.write("\n")
    else:
        print_table(summary, quiet=args.quiet)


if __name__ == "__main__":
    main()
