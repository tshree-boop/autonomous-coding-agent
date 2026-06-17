"""aca — a miniature autonomous software-development agent.

Given a GitHub issue and a repository, the agent retrieves the relevant code,
plans a fix, edits files, runs the test suite inside a sandbox, and loops on
the results until the tests pass — then opens a pull request.
"""

__version__ = "0.1.0"
