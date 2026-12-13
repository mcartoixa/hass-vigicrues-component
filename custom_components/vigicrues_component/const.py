"""Constants of the Vigicrues Integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "vigicrues_component"

VIGICRUES_URL = "https://www.vigicrues.gouv.fr"
"""Root URL of the Vigicrues web site and services."""

REQUEST_SPACING: Final = 3.0
"""Minimum time between two requests to Vigicrues, in seconds.

Vigicrues answers HTTP 429 (too many requests) after a burst of about 10 requests.
"""

SUBENTRY_TYPE_STATION: Final = "station"
"""Subentry of a hydrometric station."""
CONF_STATION: Final = "station"
"""Station subentry: code of the hydrometric station, e.g. `"E540031001"`."""

CONF_OBSERVATION_INTERVAL: Final = "observation_interval"
"""Option: time between two updates of the observations of each station, in minutes."""
DEFAULT_OBSERVATION_INTERVAL: Final = 15
MIN_OBSERVATION_INTERVAL: Final = 5
"""Vigicrues publishes an observation every 5 minutes at best."""
MAX_OBSERVATION_INTERVAL: Final = 60

OBSERVATION_MAX_AGE: Final = timedelta(hours=6)
"""Age of the latest observation after which station sensors are unavailable."""

VIGILANCE_INTERVAL: Final = timedelta(minutes=60)
"""Time between two updates of the vigilance: bulletins change a few times a day."""
