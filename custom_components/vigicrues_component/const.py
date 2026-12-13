"""Constants of the Vigicrues Integration."""

from typing import Final

DOMAIN: Final = "vigicrues_component"

VIGICRUES_URL = "https://www.vigicrues.gouv.fr"
"""Root URL of the Vigicrues web site and services."""

REQUEST_SPACING: Final = 3.0
"""Minimum time between two requests to Vigicrues, in seconds.

Vigicrues answers HTTP 429 (too many requests) after a burst of about 10 requests.
"""

CONF_OBSERVATION_INTERVAL: Final = "observation_interval"
"""Option: time between two updates of the observations of each station, in minutes."""
DEFAULT_OBSERVATION_INTERVAL: Final = 15
MIN_OBSERVATION_INTERVAL: Final = 5
"""Vigicrues publishes an observation every 5 minutes at best."""
MAX_OBSERVATION_INTERVAL: Final = 60
