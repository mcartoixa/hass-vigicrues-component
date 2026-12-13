# Vigicrues for Home Assistant
[![GitHub Actions](https://img.shields.io/github/actions/workflow/status/mcartoixa/hass-vigicrues-component/build.yml?branch=main)](https://github.com/mcartoixa/hass-vigicrues-component/actions/workflows/build.yml)
[![Validation](https://img.shields.io/github/actions/workflow/status/mcartoixa/hass-vigicrues-component/validate.yml?branch=main&label=validate)](https://github.com/mcartoixa/hass-vigicrues-component/actions/workflows/validate.yml)
[![Codecov](https://img.shields.io/codecov/c/gh/mcartoixa/hass-vigicrues-component)](https://app.codecov.io/gh/mcartoixa/hass-vigicrues-component)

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
(`~/src`, the workspace). The virtual environment is not created yet: run a build or
`uv sync --upgrade` first, also for the editor's Python extensions. The folder of the host stays
available in `~/mnt`. The container comes with Python, [uv](https://docs.astral.sh/uv/), which manages
the virtual environment (`.venv/`) and the dependencies, and
[Claude Code](https://code.claude.com/docs), whose configuration is kept in a Docker volume. The
host user's Claude Code instructions (`~/.claude/CLAUDE.md`) are shared with the container: create
the file first if it does not exist, or Docker creates a directory in its place.

### Build

```bash
./build.sh [analyze|build|clean|compile|package|rebuild|release|test|test-live] [--log] [--help]
```

| Target | Content |
|---|---|
| `clean` | Removes the virtual environment (`.venv/`, recreated right away) and the build outputs (`tmp/`) |
| `compile` | Formatting, lint and type checks |
| `test` | `compile`, then the tests with coverage (JUnit, Cobertura and HTML reports in `tmp/`) |
| `test-live` | The tests that call the real Vigicrues service (marked `live`, excluded from `test`); also run weekly and on demand by the `test-live` GitHub workflow |
| `analyze` | Lines of code (`tmp/cloc-results.xml`) |
| `package` | Zip of the integration's folder in `tmp/out/bin/` (`vigicrues_component.zip`), to attach to the GitHub release |
| `build` (default) | `compile`, `test` and `analyze` |
| `rebuild` | `clean`, then `build` |
| `release` | `rebuild`, then `package` |

The build first updates `.venv` to the latest allowed dependencies (`uv sync --upgrade`), then runs
the target with [Invoke](https://www.pyinvoke.org/) (`tasks.py`). The output is also written to
`build.log`.

### Individual commands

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

## Credits

The icon is [`waves-arrow-up`](https://pictogrammers.com/library/mdi/icon/waves-arrow-up/) from
[Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers, under the
[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), in blue (`#1565C0`).
