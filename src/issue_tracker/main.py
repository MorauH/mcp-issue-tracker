"""MCP Issue Tracker server for AI code analysis agents.

Reads the ``SPACE_DIR`` environment variable to locate the agentil-agent
space directory.  Issues are stored as JSON files under
``<SPACE_DIR>/issues/<branch>/<issue_id>.json``.

Tools are divided into two subgroups (see mcp-manifest.json):
- **safe**: create_issue, get_issue, list_issues, get_issue_counts, list_branches
- **modifying**: update_issue_status, update_issue_notes, delete_issue
"""

import os
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .models import Issue, IssueCategory, IssueStatus, Severity
from .store import (
    delete_issue as _delete_issue,
    issue_counts as _issue_counts,
    list_branches as _list_branches,
    list_issues as _list_issues,
    load_issue as _load_issue,
    save_issue as _save_issue,
    update_issue_notes as _update_issue_notes,
    update_issue_status as _update_issue_status,
)

_SPACE_DIR_ENV = "SPACE_DIR"

space_dir_str = os.environ.get(_SPACE_DIR_ENV)
if not space_dir_str:
    print(
        f"ERROR: {_SPACE_DIR_ENV} environment variable is not set.\n"
        "mcp-issue-tracker must be launched by agentil-agent which sets this\n"
        "variable to the root directory of the current space.",
        file=sys.stderr,
    )
    sys.exit(1)

space_dir = Path(space_dir_str)
if not space_dir.is_dir():
    print(
        f"ERROR: {_SPACE_DIR_ENV}={space_dir_str!r} is not a valid directory.",
        file=sys.stderr,
    )
    sys.exit(1)

mcp = FastMCP("Issue Tracker")


# ── Safe tools ────────────────────────────────────────────────────────


@mcp.tool()
def create_issue(
    title: str,
    description: str,
    category: str,
    reviewer: str,
    severity: str = "medium",
    file_path: str | None = None,
    line_start: int | None = None,
    line_end: int | None = None,
    suggestion: str | None = None,
    branch: str | None = None,
    report_id: str | None = None,
) -> dict:
    """Create a new issue.

    Args:
        title: Short summary of the issue.
        description: Detailed explanation of the problem.
        category: Issue category (security, refactoring, testing,
            architecture, performance, documentation).
        reviewer: Name of the reviewer that found this issue.
        severity: Severity level (critical, high, medium, low, info).
            Defaults to medium.
        file_path: Relative path to the affected file.
        line_start: Starting line number (1-based).
        line_end: Ending line number (1-based).
        suggestion: Suggested fix or improvement.
        branch: Git branch the issue was found on.
        report_id: ID of the analysis report that produced this issue.

    Returns:
        Dict with the created issue data including the generated ID.
    """
    try:
        sev = Severity(severity)
    except ValueError:
        return {"error": f"Invalid severity: {severity!r}. Must be one of: critical, high, medium, low, info"}

    try:
        cat = IssueCategory(category)
    except ValueError:
        return {"error": f"Invalid category: {category!r}. Must be one of: security, refactoring, testing, architecture, performance, documentation"}

    issue = Issue(
        title=title,
        description=description,
        severity=sev,
        category=cat,
        reviewer=reviewer,
        file_path=file_path,
        line_start=line_start,
        line_end=line_end,
        suggestion=suggestion,
        branch=branch,
        report_id=report_id,
    )

    _save_issue(space_dir, issue)
    return issue.model_dump(mode="json")


@mcp.tool()
def get_issue(issue_id: str, branch: str | None = None) -> dict:
    """Get a single issue by ID.

    Args:
        issue_id: The issue identifier.
        branch: Optional branch to narrow the search.

    Returns:
        Dict with the issue data, or an error message if not found.
    """
    issue = _load_issue(space_dir, issue_id, branch=branch)
    if issue is None:
        return {"error": f"Issue '{issue_id}' not found"}
    return issue.model_dump(mode="json")


@mcp.tool()
def list_issues(
    branch: str | None = None,
    status: str | None = None,
) -> list[dict]:
    """List issues, optionally filtered by branch and/or status.

    Args:
        branch: If given, only return issues from this branch.
        status: If given, only return issues with this status
            (open, fixed, ignored).

    Returns:
        List of issue dicts sorted by creation time (newest first).
    """
    issue_status = None
    if status is not None:
        try:
            issue_status = IssueStatus(status)
        except ValueError:
            return [{"error": f"Invalid status: {status!r}. Must be one of: open, fixed, ignored"}]

    issues = _list_issues(space_dir, branch=branch, status=issue_status)
    return [i.model_dump(mode="json") for i in issues]


@mcp.tool()
def get_issue_counts(branch: str | None = None) -> dict:
    """Get aggregate issue counts.

    Returns counts by status (total, open, fixed, ignored) and by
    severity (critical, high, medium, low, info).  Severity counts
    exclude ignored issues.

    Args:
        branch: If given, only count issues from this branch.

    Returns:
        Dict of count keys to integer values.
    """
    return _issue_counts(space_dir, branch=branch)


@mcp.tool()
def list_branches() -> list[str]:
    """List branches that have issues.

    Returns:
        Sorted list of branch name strings.
    """
    return _list_branches(space_dir)


# ── Modifying tools ──────────────────────────────────────────────────


@mcp.tool()
def update_issue_status(issue_id: str, status: str) -> dict:
    """Update an issue's lifecycle status.

    Args:
        issue_id: The issue identifier.
        status: New status (open, fixed, ignored).

    Returns:
        Dict with the updated issue data, or an error message.
    """
    try:
        new_status = IssueStatus(status)
    except ValueError:
        return {"error": f"Invalid status: {status!r}. Must be one of: open, fixed, ignored"}

    issue = _update_issue_status(space_dir, issue_id, new_status)
    if issue is None:
        return {"error": f"Issue '{issue_id}' not found"}
    return issue.model_dump(mode="json")


@mcp.tool()
def update_issue_notes(issue_id: str, notes: str) -> dict:
    """Update an issue's user notes.

    Args:
        issue_id: The issue identifier.
        notes: New notes text. Pass an empty string to clear notes.

    Returns:
        Dict with the updated issue data, or an error message.
    """
    notes_value = notes if notes else None
    issue = _update_issue_notes(space_dir, issue_id, notes_value)
    if issue is None:
        return {"error": f"Issue '{issue_id}' not found"}
    return issue.model_dump(mode="json")


@mcp.tool()
def delete_issue(issue_id: str, branch: str | None = None) -> dict:
    """Delete an issue.

    Args:
        issue_id: The issue identifier.
        branch: Optional branch to narrow the search.

    Returns:
        Dict confirming deletion or an error message.
    """
    if _delete_issue(space_dir, issue_id, branch=branch):
        return {"deleted": True, "issue_id": issue_id}
    return {"error": f"Issue '{issue_id}' not found"}


# ── Entry point ──────────────────────────────────────────────────────


def arg_main() -> None:
    """Entry point for the ``mcp-issue-tracker`` console script."""
    mcp.run()
