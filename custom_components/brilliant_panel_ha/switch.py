"""Switches backed by kiosk.env: the screensaver's on/off settings.

Each shows the panel's own default (``ha-kiosk-display.sh``, ``native/Screensaver.qml``) until it
is set. Writing one also clears any override for the same key (``set_env``), so a switch here and
the built-in MQTT switch of the same name can't disagree.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import BrilliantKioskConfigEntry
from .coordinator import BrilliantKioskCoordinator
from .entity import BrilliantKioskEntity

PARALLEL_UPDATES = 1

#: Values native/Screensaver.qml reads as "off" (SCREENSAVER_WEATHER).
OFF_VALUES = frozenset({"0", "off", "false", "no"})
ON, OFF = "1", "0"


@dataclass(frozen=True, kw_only=True)
class BrilliantSwitchDescription(SwitchEntityDescription):
    """Switch tied to one kiosk.env key that is on unless set to an off value."""

    env_key: str
    #: ha-kiosk-display.sh shows photos only for exactly "1" (unset means 1), so for SCREENSAVER
    #: anything else is off.
    only_one_is_on: bool = False


SWITCHES: tuple[BrilliantSwitchDescription, ...] = tuple(
    BrilliantSwitchDescription(
        key=key,
        translation_key=key,
        env_key=env_key,
        only_one_is_on=strict,
        entity_category=EntityCategory.CONFIG,
    )
    for key, env_key, strict in (
        # Photos when idle; off, the screen only dims.
        ("screensaver", "SCREENSAVER", True),
        # The clock's weather and rain note over the photos.
        ("screensaver_weather", "SCREENSAVER_WEATHER", False),
    )
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BrilliantKioskConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switches."""
    coordinator = entry.runtime_data
    async_add_entities(BrilliantSwitch(coordinator, description) for description in SWITCHES)


class BrilliantSwitch(BrilliantKioskEntity, SwitchEntity):
    """A kiosk.env on/off setting (on by default, as on the panel)."""

    entity_description: BrilliantSwitchDescription

    def __init__(
        self, coordinator: BrilliantKioskCoordinator, description: BrilliantSwitchDescription
    ) -> None:
        """Initialise."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        """On as the panel reads it: unset is on (the panel's default)."""
        raw = self.coordinator.data.env.get(self.entity_description.env_key, "")
        value = raw.strip().strip("'\"").lower()
        if self.entity_description.only_one_is_on:
            return value in {"", ON}
        return value not in OFF_VALUES

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the setting on and restart the display service."""
        await self.coordinator.async_set_settings({self.entity_description.env_key: ON})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the setting off and restart the display service."""
        await self.coordinator.async_set_settings({self.entity_description.env_key: OFF})
