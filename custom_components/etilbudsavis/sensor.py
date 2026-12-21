"""Sensor platform for eTilbudsavis."""

from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import EtilbudsavisCoordinator, parse_api_datetime

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up eTilbudsavis sensors."""
    coordinator: EtilbudsavisCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        EtilbudsavisSensor(coordinator, term) for term in coordinator.search_terms
    ]
    entities += [
        EtilbudsavisBestPriceSensor(coordinator, term)
        for term in coordinator.search_terms
    ]
    entities += [
        EtilbudsavisCatalogSensor(coordinator, store)
        for store in coordinator.catalog_stores
    ]
    async_add_entities(entities)


class EtilbudsavisSensor(CoordinatorEntity, SensorEntity):
    """Sensor for a single search term."""

    def __init__(self, coordinator: EtilbudsavisCoordinator, term: str) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self._term = term
        slug = term.lower().replace(" ", "_")
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{slug}"
        self._attr_translation_key = "search"
        self._attr_icon = "mdi:tag-outline"

    @property
    def name(self) -> str:
        """Return the name in the language chosen for this integration."""
        return self.coordinator.names[
            f"component.{DOMAIN}.entity.sensor.search.name"
        ].format(item=self._term.title())

    @property
    def native_value(self) -> int:
        """Return number of offers found."""
        offers = (self.coordinator.data or {}).get("offers", {}).get(self._term, [])
        return len(offers)

    @property
    def native_unit_of_measurement(self) -> str:
        return "tilbud"

    @property
    def extra_state_attributes(self) -> dict:
        """Return offers as attributes."""
        offers = (self.coordinator.data or {}).get("offers", {}).get(self._term, [])
        attrs: dict = {"search_term": self._term, "offers": offers}
        best = (self.coordinator.data or {}).get("best", {}).get(self._term)
        if best:
            attrs["best_offer"] = best
        return attrs

    @property
    def available(self) -> bool:
        offers = (self.coordinator.data or {}).get("offers", {})
        return self.coordinator.last_update_success and self._term in offers


class EtilbudsavisBestPriceSensor(CoordinatorEntity, SensorEntity):
    """Price of the best offer for a search term (disabled by default).

    The state is always in kroner, also when the best offer is picked by unit
    price, so it can be compared with a number in an automation.
    """

    _attr_entity_registry_enabled_default = False
    _attr_native_unit_of_measurement = "kr"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:cash"
    _attr_translation_key = "best_price"

    def __init__(self, coordinator: EtilbudsavisCoordinator, term: str) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self._term = term
        slug = term.lower().replace(" ", "_")
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{slug}_best_price"

    @property
    def name(self) -> str:
        """Return the name in the language chosen for this integration."""
        return self.coordinator.names[
            f"component.{DOMAIN}.entity.sensor.best_price.name"
        ].format(item=self._term.title())

    @property
    def _best(self) -> dict:
        return (self.coordinator.data or {}).get("best", {}).get(self._term, {})

    @property
    def native_value(self) -> float | None:
        """Return the price, or None when there are no offers."""
        return self._best.get("price")

    @property
    def extra_state_attributes(self) -> dict:
        """Return the offer the price belongs to."""
        return {"search_term": self._term, **self._best}

    @property
    def available(self) -> bool:
        offers = (self.coordinator.data or {}).get("offers", {})
        return self.coordinator.last_update_success and self._term in offers


class EtilbudsavisCatalogSensor(CoordinatorEntity, SensorEntity):
    """Sensor showing when a store last released a catalog."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: EtilbudsavisCoordinator, store: str) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self._store = store
        slug = store.lower().replace(" ", "_")
        self._attr_unique_id = f"{coordinator.entry.entry_id}_catalog_{slug}"
        self._attr_translation_key = "catalog"
        self._attr_icon = "mdi:newspaper-variant-outline"

    @property
    def name(self) -> str:
        """Return the name in the language chosen for this integration."""
        return self.coordinator.names[
            f"component.{DOMAIN}.entity.sensor.catalog.name"
        ].format(item=self._store)

    @property
    def _catalogs(self) -> list:
        return (self.coordinator.data or {}).get("catalogs", {}).get(self._store, [])

    @property
    def native_value(self) -> datetime | None:
        """Return when the newest catalog was published."""
        catalogs = self._catalogs
        return parse_api_datetime(catalogs[0]["published"]) if catalogs else None

    @property
    def extra_state_attributes(self) -> dict:
        """Return the newest catalog, upcoming catalogs and the full list."""
        catalogs = self._catalogs
        now = dt_util.utcnow()
        upcoming = [
            c
            for c in catalogs
            if (start := parse_api_datetime(c["run_from"])) and start > now
        ]
        return {
            "store": self._store,
            "latest": catalogs[0] if catalogs else None,
            "upcoming": upcoming,
            "catalogs": catalogs,
        }

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success
