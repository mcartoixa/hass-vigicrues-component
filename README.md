# Vigicrues Integration for Home Assistant

[Home Assistant](https://www.home-assistant.io/) integration for [Vigicrues](https://www.vigicrues.gouv.fr/),
the French flood vigilance service: water heights and flow rates observed at the hydrometric
stations, and flood vigilance levels and bulletins of their river sections. Built on the
[`vigicrues-client`](https://pypi.org/project/vigicrues-client/) library.

This project is not affiliated with Vigicrues. It reads the services and pages of the Vigicrues web
site, which are not documented as a public API: they may change without notice.

## Installation

Not released yet: installation through [HACS](https://hacs.xyz/) will be documented with the first
release.

## Development

Home Assistant runs on Linux only: development happens in the [development container](https://containers.dev/)
of `.devcontainer/`. Prerequisites: [Docker](https://www.docker.com/), [Visual Studio Code](https://code.visualstudio.com/)
with the [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)
extension, and an SSH key for GitHub loaded in the SSH agent of the host.

Opening this folder in the container clones the repository with SSH into a Docker volume
(`~/src`, the workspace), then creates the virtual environment. The folder of the host stays
available in `~/mnt`. The container comes with Python, [uv](https://docs.astral.sh/uv/), which manages
the virtual environment (`.venv/`) and the dependencies, and
[Claude Code](https://code.claude.com/docs), whose configuration is kept in a Docker volume. The
host user's Claude Code instructions (`~/.claude/CLAUDE.md`) are shared with the container: create
the file first if it does not exist, or Docker creates a directory in its place.

```bash
# Create .venv with the Python version from .python-version and install the latest allowed dependencies
uv sync --upgrade

# Static checks: lint, formatting, types (configured in pyproject.toml)
uv run ruff check
uv run ruff format --check
uv run mypy

# Tests (tests marked `live` call the real Vigicrues service and only run with `-m live`)
uv run pytest
```
