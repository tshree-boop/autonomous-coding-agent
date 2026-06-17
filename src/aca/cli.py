"""Command-line entrypoint.

Examples
--------
# Fix a local repo from an issue described inline (no PR):
python -m aca.cli run --repo examples/string_repo \
    --issue "to_int should accept currency-formatted strings like $1,234"

# Fix a real GitHub issue and open a PR:
python -m aca.cli run --repo /path/to/clone --issue-url https://github.com/o/r/issues/12 --open-pr
"""

from __future__ import annotations

import argparse
import sys

from .agent import solve_issue
from .config import Config
from .ingest import issue_from_github, issue_from_text
from .sandbox import DEFAULT_TEST_CMD


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="aca", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Solve an issue against a repository.")
    run.add_argument("--repo", required=True, help="Path to the target repo (a clone).")
    src = run.add_mutually_exclusive_group(required=True)
    src.add_argument("--issue", help="Issue text (title or 'title: body').")
    src.add_argument("--issue-url", help="GitHub issue URL or 'owner/repo#number'.")
    run.add_argument("--test-cmd", default=DEFAULT_TEST_CMD, help="Command to run tests.")
    run.add_argument("--max-iters", type=int, help="Override max correction iterations.")
    run.add_argument("--open-pr", action="store_true", help="Open a PR when green.")
    run.add_argument("--base", default="main", help="Base branch for the PR.")
    run.add_argument(
        "--runner",
        choices=["auto", "docker", "subprocess"],
        default="auto",
        help="Test runner. 'auto' uses Docker when available.",
    )

    args = parser.parse_args(argv)
    config = Config.from_env()
    if args.max_iters:
        config.max_iterations = args.max_iters

    if args.issue_url:
        issue = issue_from_github(args.issue_url, config)
    else:
        title, _, body = args.issue.partition(":")
        issue = issue_from_text(title.strip(), body.strip())

    result = solve_issue(
        issue,
        repo_path=args.repo,
        config=config,
        test_cmd=args.test_cmd,
        open_pr=args.open_pr,
        base_branch=args.base,
        force_runner=args.runner,
    )

    print("\n" + "=" * 60)
    if result.success:
        print(f"SUCCESS in {result.iterations_to_convergence} iteration(s).")
        if result.pr_url:
            print(f"Pull request: {result.pr_url}")
    else:
        print(f"FAILED after {len(result.iterations)} iteration(s).")
    print("=" * 60)
    return 0 if result.success else 1


if __name__ == "__main__":
    sys.exit(main())
