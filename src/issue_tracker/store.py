"""Issue file I/O for the MCP Issue Tracker.

Reads and writes issue JSON files under ``<SPACE_DIR>/issues/<branch>/``.
This mirrors the storage layout used by code-report's ``issue_store.py``
so both projects operate on the same files without a shared dependency.

Branch names containing ``/`` are sanitized to ``__`` in directory names
(e.g., ``feature/auth`` becomes ``feature__auth``).
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .models import Issue, IssueStatus

logger = logging.getLogger(__name__)

_UNKNOWN_BRANCH = "_unknown"


# ── Path helpers ──────────────────────────────────────────────────────


def _issues_root(space_dir: Path) -> Path:
    """Get the top-level issues directory for a space."""
    return space_dir / "issues"


def _branch_dir(space_dir: Path, branch: str) -> Path:
    """Get the branch subdirectory inside the issues root."""
    safe = branch.replace("/", "__")
    return _issues_root(space_dir) / safe


def _issue_file(space_dir: Path, branch: str, issue_id: str) -> Path:
    """Get the path to a single issue JSON file under its branch."""
    return _branch_dir(space_dir, branch) / f"{issue_id}.json"


def _resolve_branch(issue: Issue) -> str:
    """Return the branch for an issue, falling back to _UNKNOWN_BRANCH."""
    return issue.branch or _UNKNOWN_BRANCH


# ── Read operations ──────────────────────────────────────────────────


def load_issue(
    space_dir: Path,
    issue_id: str,
    *,
    branch: str | None = None,
) -> Issue | None:
    """Load a single issue by ID.

    If *branch* is given, only that subdirectory is checked.  Otherwise
    all branch directories are searched.

    Args:
        space_dir: Root space directory (SPACE_DIR).
        issue_id: The issue identifier.
        branch: Optional branch to narrow the search.

    Returns:
        The loaded Issue, or None if not found.
    """
    if branch is not None:
        file_path = _issue_file(space_dir, branch, issue_id)
        if file_path.is_file():
            return _load_issue_file(file_path)
        return None

    issues_root = _issues_root(space_dir)
    if not issues_root.exists():
        return None

    for sub in issues_root.iterdir():
        if sub.is_dir():
            candidate = sub / f"{issue_id}.json"
            if candidate.is_file():
                return _load_issue_file(candidate)

    # Legacy flat layout
    legacy = issues_root / f"{issue_id}.json"
    if legacy.is_file():
        return _load_issue_file(legacy)

    return None


def list_issues(
    space_dir: Path,
    *,
    branch: str | None = None,
    status: IssueStatus | None = None,
) -> list[Issue]:
    """List issues, optionally filtered by branch and/or status.

    Args:
        space_dir: Root space directory (SPACE_DIR).
        branch: If given, only return issues from this branch.
        status: If given, only return issues with this status.

    Returns:
        List of issues sorted by creation time (newest first).
    """
    issues_root = _issues_root(space_dir)
    if not issues_root.exists():
        return []

    issues: list[Issue] = []

    if branch is not None:
        branch_path = _branch_dir(space_dir, branch)
        if branch_path.exists():
            _collect_from_dir(branch_path, issues, status)
    else:
        for sub in issues_root.iterdir():
            if sub.is_dir():
                _collect_from_dir(sub, issues, status)
        # Legacy flat files
        for f in issues_root.glob("*.json"):
            if f.is_file():
                issue = _load_issue_file(f)
                if issue is not None and (status is None or issue.status == status):
                    issues.append(issue)

    issues.sort(key=lambda i: i.created_at, reverse=True)
    return issues


def list_branches(space_dir: Path) -> list[str]:
    """Return the list of branches that have issues.

    Args:
        space_dir: Root space directory (SPACE_DIR).

    Returns:
        Sorted list of branch name strings.
    """
    issues_root = _issues_root(space_dir)
    if not issues_root.exists():
        return []

    branches: list[str] = []
    for sub in issues_root.iterdir():
        if sub.is_dir() and any(sub.glob("*.json")):
            branches.append(sub.name.replace("__", "/"))

    if any(issues_root.glob("*.json")):
        if _UNKNOWN_BRANCH not in branches:
            branches.append(_UNKNOWN_BRANCH)

    branches.sort()
    return branches


def issue_counts(
    space_dir: Path,
    *,
    branch: str | None = None,
) -> dict[str, int]:
    """Compute aggregate issue counts.

    Returns a dict with keys: total, open, fixed, ignored,
    critical, high, medium, low, info.  Severity counts only
    include non-ignored issues.

    Args:
        space_dir: Root space directory (SPACE_DIR).
        branch: If given, only count issues from this branch.

    Returns:
        Dict of count keys to integer values.
    """
    all_issues = list_issues(space_dir, branch=branch)

    counts: dict[str, int] = {
        "total": len(all_issues),
        "open": 0,
        "fixed": 0,
        "ignored": 0,
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
        "info": 0,
    }

    for issue in all_issues:
        counts[issue.status.value] += 1
        if issue.status != IssueStatus.IGNORED:
            counts[issue.severity.value] += 1

    return counts


# ── Write operations ─────────────────────────────────────────────────


def save_issue(space_dir: Path, issue: Issue) -> Path:
    """Save (create or update) a single issue.

    Args:
        space_dir: Root space directory (SPACE_DIR).
        issue: The issue to persist.

    Returns:
        Path to the saved JSON file.
    """
    branch = _resolve_branch(issue)
    branch_path = _branch_dir(space_dir, branch)
    branch_path.mkdir(parents=True, exist_ok=True)

    file_path = _issue_file(space_dir, branch, issue.id)
    data = issue.model_dump(mode="json")

    with open(file_path, "w") as f:
        json.dump(data, f, indent=2, default=str)

    logger.debug("Saved issue %s (branch=%s)", issue.id, branch)
    return file_path


def update_issue_status(
    space_dir: Path,
    issue_id: str,
    status: IssueStatus,
) -> Issue | None:
    """Update an issue's status.

    Args:
        space_dir: Root space directory (SPACE_DIR).
        issue_id: The issue identifier.
        status: New status value.

    Returns:
        The updated Issue, or None if not found.
    """
    issue = load_issue(space_dir, issue_id)
    if issue is None:
        return None

    issue.status = status
    issue.updated_at = datetime.now(timezone.utc)
    save_issue(space_dir, issue)
    return issue


def update_issue_notes(
    space_dir: Path,
    issue_id: str,
    notes: str | None,
) -> Issue | None:
    """Update an issue's user notes.

    Args:
        space_dir: Root space directory (SPACE_DIR).
        issue_id: The issue identifier.
        notes: New notes text (None to clear).

    Returns:
        The updated Issue, or None if not found.
    """
    issue = load_issue(space_dir, issue_id)
    if issue is None:
        return None

    issue.notes = notes if notes else None
    issue.updated_at = datetime.now(timezone.utc)
    save_issue(space_dir, issue)
    return issue


def delete_issue(
    space_dir: Path,
    issue_id: str,
    *,
    branch: str | None = None,
) -> bool:
    """Delete a single issue.

    Args:
        space_dir: Root space directory (SPACE_DIR).
        issue_id: The issue identifier.
        branch: Optional branch to narrow the search.

    Returns:
        True if the issue was found and deleted.
    """
    if branch is not None:
        file_path = _issue_file(space_dir, branch, issue_id)
        if file_path.is_file():
            file_path.unlink()
            _cleanup_empty_branch_dir(file_path.parent)
            logger.info("Deleted issue %s (branch=%s)", issue_id, branch)
            return True
        return False

    issues_root = _issues_root(space_dir)
    if not issues_root.exists():
        return False

    for sub in issues_root.iterdir():
        if sub.is_dir():
            candidate = sub / f"{issue_id}.json"
            if candidate.is_file():
                candidate.unlink()
                _cleanup_empty_branch_dir(sub)
                logger.info("Deleted issue %s", issue_id)
                return True

    # Legacy flat layout
    legacy = issues_root / f"{issue_id}.json"
    if legacy.is_file():
        legacy.unlink()
        logger.info("Deleted legacy issue %s", issue_id)
        return True

    return False


# ── Internal helpers ──────────────────────────────────────────────────


def _collect_from_dir(
    directory: Path,
    issues: list[Issue],
    status: IssueStatus | None,
) -> None:
    """Load all issue JSON files from *directory* into *issues* list."""
    for f in directory.glob("*.json"):
        issue = _load_issue_file(f)
        if issue is None:
            continue
        if status is not None and issue.status != status:
            continue
        issues.append(issue)


def _load_issue_file(file_path: Path) -> Issue | None:
    """Load a single issue JSON file.

    Returns None on parse errors (logs a warning).
    """
    try:
        with open(file_path) as f:
            data = json.load(f)
        return Issue.model_validate(data)
    except (json.JSONDecodeError, Exception) as exc:
        logger.warning("Failed to load issue from %s: %s", file_path, exc)
        return None


def _cleanup_empty_branch_dir(branch_path: Path) -> None:
    """Remove a branch subdirectory if it is now empty."""
    try:
        if branch_path.is_dir() and not any(branch_path.iterdir()):
            branch_path.rmdir()
            logger.debug("Removed empty branch dir: %s", branch_path)
    except OSError:
        pass
