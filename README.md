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

Requires Home Assistant 2026.12 or later. The integration installs from a custom repository of the
[Marketplace](https://www.home-assistant.io/integrations/marketplace/):

1. Go to **Settings** > **Marketplace**, select **Add from link**, enter
   `mcartoixa/hass-vigicrues-component` and select **Add**. The Marketplace asks to connect GitHub
   first if it is not connected yet.
2. Select the repository in the list, select **Install**, check the version, then select **Install**
   again.
3. If Home Assistant needs a restart, a repair under **Settings** > **System** > **Repairs** offers to
   restart it.
4. Set up the integration when the Marketplace opens its setup page, or later under **Settings** >
   **Devices & services**. It has no settings: its single entry holds every station.

## Usage

### Stations

Add each station to the integration's entry with **Add station**, by its code, e.g. `E540031001`: the
code ends the address of the station's page on the Vigicrues web site
(`https://www.vigicrues.gouv.fr/station/E540031001`). The code is checked with Vigicrues.

Each station is a device named after the station and its river, e.g. *Brimeux (Canche)*, with these
sensors:

| Sensor | Unit | Content |
|---|---|---|
| Height | m | Latest water height |
| Flow rate | m³/s | Latest flow rate. Disabled by default, as not every station measures flow rates: enable it in the sensor's settings |
| Vigilance | | Flood vigilance level of the station's river section: green, yellow, orange or red |

Their `observation_time` attribute holds the time of the observation. They are unavailable while
Vigicrues fails, and when the latest observation is more than 6 hours old.

When Vigicrues no longer knows a station, a repair issue says so: remove the station, then add its
replacement if Vigicrues has one.

The vigilance comes from the bulletin of the river section's territory, updated every hour. Vigicrues
does not tell the river section of a station directly: the integration looks it up when it starts, so
the Vigilance sensor appears a moment after the other ones. Some stations are in no river section
(e.g. stations of partners of Vigicrues): they have no Vigilance sensor. The attributes of the
Vigilance sensor, in French as published by Vigicrues:

| Attribute | Content |
|---|---|
| `river_section`, `river_section_name` | Code and name of the river section, e.g. `AP16`, *Canche* |
| `comments` | Comments and forecasts on the river section, paragraphs separated by a blank line. None when no river section of the territory is in vigilance: see the general comment |
| `situation` | Qualification of the situation in the territory. None when no river section of the territory is in vigilance |
| `general_comment` | General comment on the territory |
| `publication_time`, `next_update_time` | Publication time of the bulletin, and time of the next one at the latest |

The texts are not kept in the history (recorder). The sensor is unavailable while Vigicrues fails.

### Options

| Option | Default | Content |
|---|---|---|
| Observation update interval | 15 minutes (5 to 60) | How often to get the latest observations of each station. Vigicrues publishes them every 5 minutes at best. The vigilance is updated every hour, whatever this option |

The integration sends Vigicrues at most one request every 3 seconds, for all the stations together:
with many stations, an update of every station takes longer.

## Removal

- **A station**: delete it from the integration's entry; its device and sensors are removed with it.
- **The integration**: in the Marketplace, open the repository page, select **Uninstall** in the
  three dots menu and confirm; **Delete and uninstall** also removes its entry, devices and sensors.
  Alternatively, delete the integration's entry under **Settings** > **Devices & services**: Home
  Assistant then asks whether to uninstall it.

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

### Release

The version number is written in `custom_components/vigicrues_component/manifest.json`; `main` keeps
the last released one until the next release. The `build` workflow of a tag `v<version>` checks that
the tag matches the version in `manifest.json`. The Marketplace installs the GitHub releases of the
repository, from the sources of their tag; each release also gets the zip built for its tag.

```bash
# 1. Check the parsing of the live Vigicrues service, set the new version in manifest.json, then
#    commit and push to main and wait for the build and validate workflows to pass
./build.sh test-live

# 2. Tag the commit and wait for its build
git tag v0.1.0
git push origin v0.1.0

# 3. Download the zip built for the tag (run ID of its build: `gh run list --workflow build.yml`),
#    then create the GitHub release with notes describing the changes (fails if the tag does not
#    exist, rather than creating it)
gh run download <run-id> --name outputs --dir tmp/release
gh release create v0.1.0 --verify-tag --notes-file notes.md tmp/release/vigicrues_component.zip
```

## Credits

The icon is [`waves-arrow-up`](https://pictogrammers.com/library/mdi/icon/waves-arrow-up/) from
[Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers, under the
[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), in blue (`#1565C0`).
