# Personal MCP server plan

## Goal

A personal MCP server that gives AI assistants controlled access to my own systems.

MCP (Model Context Protocol) is the standard that lets AI apps such as Claude Desktop, Claude Code and ChatGPT call outside tools. The AI app already has the model. It connects to this server, reads the list of tools, and decides when to call them. This server has no AI in it. It exposes tools, checks what each call is allowed to do, runs it, and returns the result.

With it, I can ask an assistant things like "how did my repos do this week?" or "is my archive workflow still running?" and it answers from my real data.

This is also a portfolio piece aimed at integration, backend and automation roles. Connecting AI to existing systems safely is an integration problem, and MCP is in use at my current work. It should show:
- designing tools that an AI uses correctly
- keeping access read-only and limited by default
- logging what the AI asked for
- testing
- in version 2, running it as a remote service with proper login

## How it fits together

```
AI app (Claude Desktop, Claude Code, later ChatGPT)
        │  MCP connection (stdio locally, HTTP when remote)
        ▼
personal-mcp server (Python)
        │
        ├── stats module   -> stats-archiver database (Postgres on Neon), read-only
        └── github module  -> GitHub REST API, read-only
```

It's one server, split into modules. Each module registers its own tools, resources and prompts, and they share config, logging and limits. Adding a new source later means adding a module, not a new server.

## Version 1: local and read-only

### Stats module

This module reads the database that [stats-archiver](https://github.com/KimKhangHoang/stats-archiver) fills every day:
- `github_traffic_daily`
- `github_referrers_snapshot`
- `github_paths_snapshot`
- `goatcounter_daily`
- `runs`

It connects as a dedicated Postgres role that can only `SELECT` those tables, with a statement timeout. The role is the real safety boundary. The code's own checks are a second layer.

Tools are purpose-built rather than raw SQL, because they're easier for an AI to use correctly, safer and testable. A first list, to refine once I've used them:
- `list_tracked_repos_and_sites` - what the archive covers, and the date range of the data
- `repo_traffic` - daily views or clones for a repo over a date range, with totals
- `top_referrers` and `top_paths` - the latest 14-day snapshot for a repo, or the snapshot from a given date
- `site_visitors` - daily visitors for a GoatCounter site, optionally for one path, over a date range
- `archive_health` - the latest runs per source and their status, so "is the archiver still working?" has an answer

Limits:
- a maximum date range
- a maximum number of rows returned
- clear error messages the AI can act on, such as "repo not tracked, tracked repos are: ...". Raise these as the SDK's `ToolError`, which passes its message to the AI. Any other exception only shows the AI a generic "Error executing tool ...", and the details go to the server log.

### GitHub module

This module reads my public repos through the GitHub REST API, using a fine-grained token with read-only access to public repositories.

The token can read any public repo on GitHub, not only mine, so the code must limit every call to repos I own.

A first list of tools:
- `list_repos` - name, description, language, last push, stars
- `repo_details` - including the README
- `recent_commits` - for a repo
- `open_issues_and_prs` - for a repo
- `workflow_status` - the latest runs of a repo's workflows. This catches GitHub pausing stats-archiver's schedule after 60 days without activity.

### Resources and prompts

MCP has three building blocks: tools, resources and prompts. Version 1 uses all three, so I learn each one:
- **Resource:** a plain-language description of the stats schema, including the quirks: GitHub days are UTC, GoatCounter days follow the account's time zone, GoatCounter counts visitors not pageviews, and referrers and paths are 14-day snapshots.
- **Prompt:** "weekly stats summary", which asks the assistant to pull the last 7 days for all repos and sites and summarise them.

### Logging

Every tool call is logged as a JSON line: a call id, the tool, the arguments, the duration, the outcome and the size of the result. This shows what the AI asked for and when. Tokens and connection strings never appear in logs.

With the local (stdio) connection, stdout carries the protocol itself. Logs must go to stderr or a file, never stdout, or the connection breaks.

The MCP Inspector shows the server's stderr, but I couldn't find it anywhere in the Claude Code extension for VS Code. Decide in the skeleton milestone whether to also write logs to a file.

## Version 2: remote, with login and one write tool

To be planned in detail when version 1 is done. The likely scope:
- **Remote connection.** Run the server as a web service over MCP's HTTP transport, in Docker, on a host to be chosen. ChatGPT appears to need a remote server, so this is also what lets it connect. Confirm this when planning version 2.
- **Login.** The MCP spec uses OAuth for remote servers. Decide between an identity provider (for example GitHub sign-in or a hosted auth service) and running my own authorisation server. This is the hardest and most job-relevant part.
- **One guarded write tool.** For example, `create_issue` on an allowlisted set of my repos, with a fixed label, a rate limit, and MCP's tool annotations set so clients know it changes something. The point is working through what an AI should be allowed to change, and how.
- **Optional:** Terraform for the hosting and secrets.

## Stack

- Python 3.12
- uv for the virtual environment, dependencies and lockfile
- The official MCP Python SDK (the `mcp` package), version 2, pinned to `>=2.3,<3`. The server class is `MCPServer`. Older v1 examples call it `FastMCP`.
- `psycopg` 3 for Postgres
- `httpx` for GitHub, with `respx` to mock it in tests. The SDK itself now depends on `httpx2`, so decide in the GitHub milestone which one to use, after checking whether `respx` supports `httpx2`.
- `pytest` for tests, `ruff` for linting and formatting
- Standard library `logging` with a JSON formatter
- GitHub Actions for CI
- Docker in version 2

## Testing

- **Unit tests** for each tool's logic: argument checks, limits, and shaping results.
- **Stats module integration tests** against a local Postgres in Docker Compose, using the same schema as stats-archiver and seeded with small known data. Decide in that milestone how to keep the schema in step with stats-archiver: a copied SQL file with a check, or running stats-archiver's migrations directly.
- **GitHub module tests** with respx and trimmed real API responses saved as fixtures. No live calls in tests.
- **Protocol tests** that start the server and call tools through an MCP client session, using the SDK's in-memory or stdio client.
- **Manual testing** with the MCP Inspector, then with Claude Desktop and Claude Code.

## Milestones (version 1)

Each milestone is its own branch and PR.

1. **Spike.**
   - Install the SDK and build a single "hello" tool over stdio.
   - Connect it to the MCP Inspector, Claude Desktop and Claude Code. Claude Desktop is still to do, because it isn't installed yet.
   - Confirm how each client registers a local server, where logs go, and how errors appear to the AI.
   - Create the read-only Postgres role on Neon and the read-only GitHub token.
2. **Skeleton.**
   - `pyproject.toml`, package layout, ruff, pytest and CI.
   - The server entry point and the module registration pattern.
   - Config from environment variables. The SDK doesn't load `.env` itself, so the server has to.
   - Point `.mcp.json` at the real server instead of the spike.
   - JSON tool-call logging to stderr.
3. **Stats module.** The read-only connection, the tools, the schema resource, the limits, and integration tests.
4. **GitHub module.** The client, the tools, and fixture-based tests.
5. **Polish.**
   - The weekly summary prompt.
   - Rewrite tool names and descriptions after real use, wherever the AI picks the wrong tool or the wrong arguments.
   - Protocol tests.
6. **README.** What it does, how to connect it to each client, the tools, the safety model, and a short "what I learned".

## Later, not in version 1 or 2

- **A chat-history module.** On hold. ChatGPT and Claude only offer data exports, with no live API. The AI relay tool's own database could be a cleaner source if that gets built.
- **A guarded read-only SQL tool** over the stats archive, for questions the purpose-built tools don't cover. It would need query checks and a set of test questions.
- **More modules** as other personal data sources come up.

## Out of scope

- Any AI model calls inside the server
- Access to repos or data I don't own
- Write access of any kind in version 1

## Working agreement

- One branch per milestone or feature, with a prefix such as `feat/`, `fix/` or `chore/`.
- Small, single-line conventional commits, made feature by feature.
- Nothing is pushed until I ask. I push, open PRs and merge myself.
- Packages are only installed into the project's `.venv` through uv, never globally with pip.
- No tokens, `.env` files, connection strings or private data in the repo.
