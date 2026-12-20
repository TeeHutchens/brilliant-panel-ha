"""Numbers backed by kiosk.env: brightness levels and the screensaver's timing.

The screensaver numbers show the panel's own default (``ha-kiosk-display.sh``,
``native/Screensaver.qml``) until they are set, so the device page says what the panel does.
"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import BrilliantKioskConfigEntry
from .coordinator import BrilliantKioskCoordinator
from .entity import BrilliantKioskEntity

PARALLEL_UPDATES = 1


#: Backlight levels run 0-15 on the panel.
MAX_LEVEL = 15
SECONDS_PER_MINUTE = 60


@dataclass(frozen=True, kw_only=True)
class BrilliantNumberDescription(NumberEntityDescription):
    """Number tied to one kiosk.env key.

    ``env_default`` is what the panel uses while the key is unset (None: show unknown).
    ``scale`` is kiosk.env units per shown unit (60 for minutes shown, seconds stored).
    """

    env_key: str
    env_default: str | None = None
    scale: int = 1


def _level(key: str, env_key: str, env_default: str | None = None) -> BrilliantNumberDescription:
    """A 0-15 backlight level slider."""
    return BrilliantNumberDescription(
        key=key,
        translation_key=key,
        env_key=env_key,
        env_default=env_default,
        entity_category=EntityCategory.CONFIG,
        native_min_value=0,
        native_max_value=MAX_LEVEL,
        native_step=1,
        mode=NumberMode.SLIDER,
    )


NUMBERS: tuple[BrilliantNumberDescription, ...] = (
    _level("dim_level", "DIM_LEVEL"),
    _level("min_level", "MIN_LEVEL"),
    # The screensaver (defaults from ha-kiosk-display.sh and native/Screensaver.qml).
    _level("photo_level", "PHOTO_LEVEL", "12"),
    BrilliantNumberDescription(
        key="screensaver_after",
        translation_key="screensaver_after",
        env_key="IDLE_DIM_SECS",
        env_default="300",
        scale=SECONDS_PER_MINUTE,
        entity_category=EntityCategory.CONFIG,
        native_min_value=1,
        native_max_value=60,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        mode=NumberMode.BOX,
    ),
    BrilliantNumberDescription(
        key="photo_secs",
        translation_key="photo_secs",
        env_key="PHOTO_SECS",
        env_default="15",
        entity_category=EntityCategory.CONFIG,
        native_min_value=5,
        native_max_value=600,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        mode=NumberMode.BOX,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BrilliantKioskConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the numbers."""
    coordinator = entry.runtime_data
    async_add_entities(BrilliantNumber(coordinator, description) for description in NUMBERS)


class BrilliantNumber(BrilliantKioskEntity, NumberEntity):
    """A kiosk.env level (0-15)."""

    entity_description: BrilliantNumberDescription

    def __init__(
        self, coordinator: BrilliantKioskCoordinator, description: BrilliantNumberDescription
    ) -> None:
        """Initialise."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        """The configured value (or the panel's default), if numeric, in the shown unit."""
        d = self.entity_description
        raw = self.coordinator.data.env.get(d.env_key) or d.env_default
        try:
            return float(raw) / d.scale if raw else None
        except ValueError:
            return None

    async def async_set_native_value(self, value: float) -> None:
        """Write the value (in kiosk.env's unit) and restart the display service."""
        d = self.entity_description
        await self.coordinator.async_set_settings({d.env_key: str(int(value * d.scale))})
