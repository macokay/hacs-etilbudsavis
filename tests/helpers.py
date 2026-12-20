"""Shared helpers for the tests."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.etilbudsavis.const import (
    API_BASE,
    API_CATALOGS,
    CONF_CANS_ONLY,
    CONF_CATALOGS,
    CONF_MAX_OFFERS,
    CONF_PRICE_PER_KG,
    CONF_PRICE_PER_LITER,
    CONF_RADIUS,
    CONF_SEARCH_TERMS,
    CONF_STORES,
    DOMAIN,
)


def offer(store, price, heading="Vare", unit=None, size=None, pieces=1):
    """Build an offer the way the API returns it."""
    result = {
        "heading": heading,
        "description": "",
        "branding": {"name": store},
        "pricing": {"price": price, "currency": "DKK"},
        "run_from": "2026-12-14T00:00:00+0100",
        "run_till": "2026-12-20T23:59:59+0100",
        "catalog_page": 1,
    }
    if unit:
        result["quantity"] = {
            "unit": {"symbol": unit},
            "size": {"from": size},
            "pieces": {"from": pieces},
        }
    return result


CATALOG = {
    "branding": {"name": "Netto"},
    "label": "Ugeavis - uge 52",
    "publish": "2026-12-18T11:00:00+0000",
    "run_from": "2026-12-19T23:00:00+0000",
    "run_till": "2026-12-31T22:59:59+0000",
    "page_count": 24,
    "offer_count": 100,
    "pdf_url": None,
    "images": {"view": None},
}


class FakeApi:
    """Stands in for the eTilbudsavis API. Change its fields between updates."""

    def __init__(self):
        self.offers = {}
        self.catalogs = [CATALOG]
        self.failing_terms = set()
        self.catalogs_fail = False
        self.all_fail = False

    async def __call__(self, session, url, params):
        if self.all_fail:
            raise UpdateFailed("down")
        if url == API_BASE:
            if params["query"] in self.failing_terms:
                raise UpdateFailed("search failed")
            return self.offers.get(params["query"], [])
        assert url == API_CATALOGS
        if self.catalogs_fail:
            raise UpdateFailed("catalogs failed")
        return self.catalogs if params["types"] == "paged" else []


def make_entry(hass: HomeAssistant, terms, catalogs=(), **extra):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_SEARCH_TERMS: list(terms),
            CONF_CATALOGS: list(catalogs),
            CONF_STORES: [],
            CONF_RADIUS: 25000,
            CONF_CANS_ONLY: False,
            CONF_PRICE_PER_LITER: False,
            CONF_PRICE_PER_KG: False,
            CONF_MAX_OFFERS: 5,
            **extra,
        },
    )
    entry.add_to_hass(hass)
    return entry


async def setup(hass, entry):
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return hass.data.get(DOMAIN, {}).get(entry.entry_id)
