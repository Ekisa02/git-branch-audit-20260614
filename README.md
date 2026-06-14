# git-branch-audit

A lightweight command-line utility to audit local Git branches in a repository. It summarizes each branch's last commit date, upstream tracking branch, merged status, and flags branches considered "stale" based on a configurable age threshold.

This tool is read-only by default and helps developers quickly identify old or inactive branches that may require cleanup or review.

Features

- Lists local branches with last commit date and message
- Shows whether a branch is merged into HEAD
- Detects upstream tracking branch (if any)
- Highlights branches older than a configurable number of days
- Outputs either a human-readable table or JSON for automation

Prerequisites

- Python 3.7+
- Git installed and available on PATH

Installation

Clone the repository or download the single script and place it in your repository folder or a location on your PATH:

1. Clone (optional):

   git clone https://github.com/yourname/git-branch-audit.git
   cd git-branch-audit

2. Or simply download the script:

   wget https://raw.githubusercontent.com/yourname/git-branch-audit/main/git_branch_audit.py

Usage

Run the script from inside any Git repository directory.

Basic usage:

python git_branch_audit.py

Common options:

- --stale-days N     Mark branches older than N days as stale (default: 30)
- --json             Output machine-readable JSON instead of a table
- --exclude NAME     Exclude a branch by name; can be repeated (default excludes: main, master, develop)
- --show-merged      Include branches that are already merged (by default merged branches are still shown; this flag can be used for clarity)
- --quiet            Minimize extra output; useful in scripts

Examples

1. Basic audit with defaults (30 days stale threshold):

python git_branch_audit.py

2. Output JSON and mark stale branches older than 90 days:

python git_branch_audit.py --stale-days 90 --json

3. Exclude a custom branch from stale checks:

python git_branch_audit.py --exclude release/2025.01

Output

By default the script prints a table like:

* master    origin/master   2026-05-20  10d  merged  "Fix build"
* feature/x origin/feature/x 2025-12-01  196d stale   "Add X"

If --json is specified it prints a JSON array of branch objects including fields: name, upstream, last_commit_iso, age_days, merged (boolean), stale (boolean), and subject.

Safety

- This tool is read-only and will not delete or modify branches. It is intended for auditing and reporting.

Development

This project is intentionally small and single-file to make it easy to audit and run. Contributions and suggestions are welcome.

License

MIT License
