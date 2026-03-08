# mcp-issue-tracker

MCP server for issue tracking during AI code analysis. Allows agents to create, query, and manage issues stored as JSON files in the agentil-agent space directory.

Designed as a companion to [code-report](../code-report/) — both projects read and write the same issue JSON files under `<SPACE_DIR>/issues/`.

## Storage Layout

```
<SPACE_DIR>/issues/
└── <branch>/                  # Branch name (/ sanitized to __)
    └── <issue_id>.json        # Individual issue file
```

## Tools

### Safe (read + create)

| Tool | Description |
|------|-------------|
| `create_issue` | Create a new issue with title, description, severity, category, etc. |
| `get_issue` | Get a single issue by ID |
| `list_issues` | List issues with optional branch/status filters |
| `get_issue_counts` | Aggregate counts by status and severity |
| `list_branches` | List branches that have issues |

### Modifying

| Tool | Description |
|------|-------------|
| `update_issue_status` | Change an issue's status (open/fixed/ignored) |
| `update_issue_notes` | Set or clear user notes on an issue |
| `delete_issue` | Remove an issue |

## Installation

Install via agentil-agent's MCP management (web UI or API) from the git repository URL. The server is built as a Nix flake package.

## Development

```bash
nix develop   # Python 3.13 + mcp + pydantic
```

## Environment

The server requires the `SPACE_DIR` environment variable, which is automatically set by agentil-agent when launching MCP servers.

## Dependencies

- Python 3.13
- `mcp` — Model Context Protocol server framework
- `pydantic` — Data validation
