"""eTilbudsavis integration for Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import CONF_LANGUAGE, DOMAIN, LEGACY_LANGUAGE, PLATFORMS
from .coordinator import EtilbudsavisCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up eTilbudsavis from a config entry."""
    coordinator = EtilbudsavisCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    coordinator.names = await async_get_translations(
        hass,
        {**entry.data, **entry.options}.get(CONF_LANGUAGE, LEGACY_LANGUAGE),
        "entity",
        [DOMAIN],
    )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(async_update_options))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update."""
    await hass.config_entries.async_reload(entry.entry_id)
