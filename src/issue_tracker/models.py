"""Issue data model for the MCP Issue Tracker.

Mirrors the code-report Issue schema so both projects can read/write
the same JSON files in ``<SPACE_DIR>/issues/<branch>/<issue_id>.json``.
This is an independent copy — no shared package dependency.
"""

import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class Severity(str, Enum):
    """Issue severity level."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class IssueCategory(str, Enum):
    """Issue category — maps to which reviewer found it."""

    SECURITY = "security"
    REFACTORING = "refactoring"
    TESTING = "testing"
    ARCHITECTURE = "architecture"
    PERFORMANCE = "performance"
    DOCUMENTATION = "documentation"


class IssueStatus(str, Enum):
    """Lifecycle status of an issue."""

    OPEN = "open"
    FIXED = "fixed"
    IGNORED = "ignored"


class Issue(BaseModel):
    """A single finding from an AI reviewer.

    Fields match the code-report ``Issue`` model so the same JSON files
    are interoperable between the MCP server and code-report.
    """

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex[:12],
        description="Unique issue identifier",
    )
    title: str = Field(description="Short summary of the issue")
    description: str = Field(description="Detailed explanation of the problem")
    file_path: str | None = Field(default=None, description="Relative path to the affected file")
    line_start: int | None = Field(default=None, description="Starting line number (1-based)")
    line_end: int | None = Field(default=None, description="Ending line number (1-based)")
    severity: Severity = Field(default=Severity.MEDIUM, description="Issue severity")
    category: IssueCategory = Field(description="Issue category")
    reviewer: str = Field(description="Which reviewer produced this finding")
    suggestion: str | None = Field(default=None, description="Suggested fix or improvement")
    status: IssueStatus = Field(
        default=IssueStatus.OPEN,
        description="Lifecycle status: open, fixed, or ignored",
    )
    notes: str | None = Field(
        default=None,
        description="User-editable notes / context for this issue",
    )
    branch: str | None = Field(
        default=None,
        description="Git branch the issue was found on (used for partitioning)",
    )
    report_id: str | None = Field(
        default=None,
        description="ID of the analysis report that produced this issue",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When the issue was first found",
    )
    updated_at: datetime | None = Field(
        default=None,
        description="When the issue status or notes were last changed",
    )
