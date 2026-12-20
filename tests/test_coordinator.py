"""Best offer, search failures and retry behaviour of the eTilbudsavis coordinator."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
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

SIX_HOURS = timedelta(hours=6)
FIFTEEN_MINUTES = timedelta(minutes=15)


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


@pytest.fixture
def api():
    fake = FakeApi()
    with patch("custom_components.etilbudsavis.coordinator._get_json", fake):
        yield fake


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


async def test_best_offer_is_chosen_among_all_offers(hass, api):
    # The cheapest offer is number 8, outside the five that are listed
    api.offers["kaffe"] = [offer("Netto", 40 - i) for i in range(8)]
    entry = make_entry(hass, ["kaffe"])
    await setup(hass, entry)

    state = hass.states.get("sensor.tilbud_kaffe")
    assert state.state == "5"
    assert len(state.attributes["offers"]) == 5
    assert state.attributes["best_offer"]["price"] == 33


async def test_best_offer_compares_unit_prices_when_enabled(hass, api):
    api.offers["kaffe"] = [
        offer("Netto", 30, "Dyr", "g", 500),  # 60 kr/kg
        offer("Lidl", 50, "Billig", "g", 1000),  # 50 kr/kg, cheapest per kg
        offer("Rema", 20, "Lille pose", "g", 250),  # 80 kr/kg
    ]
    entry = make_entry(hass, ["kaffe"], **{CONF_PRICE_PER_KG: True})
    await setup(hass, entry)

    best = hass.states.get("sensor.tilbud_kaffe").attributes["best_offer"]
    assert best["heading"] == "Billig"
    assert best["price_per_kg"] == 50


def test_best_offer_picks_the_unit_most_offers_share():
    from custom_components.etilbudsavis.coordinator import _best_offer

    liter = {"price": 30, "price_per_liter": 10.0}
    liter_cheaper = {"price": 40, "price_per_liter": 5.0}
    kg = {"price": 10, "price_per_kg": 1.0}
    plain = {"price": 1}

    # Most offers have a liter price, so the kg price is not compared
    assert _best_offer([liter, liter_cheaper, kg, plain]) is liter_cheaper
    # Tie between liter and kg: liter wins
    assert _best_offer([liter, kg]) is liter
    # Kg is the common unit
    assert _best_offer([kg, {"price": 5, "price_per_kg": 0.5}, liter]) == {
        "price": 5,
        "price_per_kg": 0.5,
    }
    # An offer with no unit price never beats one that has it
    assert _best_offer([plain, liter]) is liter
    # Fewer than half of the offers have a unit price: the plain price decides
    cheap = {"price": 2}
    assert _best_offer([cheap, {"price": 3}, {"price": 4}, liter]) is cheap
    # No unit prices at all: the plain price decides
    assert _best_offer([{"price": 9}, {"price": 4}, {"price": 7}]) == {"price": 4}
    assert _best_offer([]) is None


async def test_a_failed_search_is_unavailable_not_zero(hass, api):
    api.offers["kaffe"] = [offer("Netto", 20)]
    api.offers["smør"] = [offer("Netto", 10)]
    api.failing_terms = {"smør"}
    entry = make_entry(hass, ["kaffe", "smør"])
    await setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.tilbud_kaffe").state == "1"
    assert hass.states.get("sensor.tilbud_smor").state == "unavailable"


async def test_a_search_with_no_matches_still_shows_zero(hass, api):
    api.offers["kaffe"] = []
    entry = make_entry(hass, ["kaffe"])
    await setup(hass, entry)

    assert hass.states.get("sensor.tilbud_kaffe").state == "0"


async def test_setup_is_retried_when_everything_fails(hass, api):
    api.all_fail = True
    entry = make_entry(hass, ["kaffe"], catalogs=["Netto"])
    await setup(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_is_retried_when_only_catalogs_are_followed_and_fail(hass, api):
    api.catalogs_fail = True
    entry = make_entry(hass, [], catalogs=["Netto"])
    await setup(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_catalogs_survive_a_later_total_failure(hass, api):
    api.offers["kaffe"] = [offer("Netto", 20)]
    entry = make_entry(hass, ["kaffe"], catalogs=["Netto"])
    coordinator = await setup(hass, entry)
    before = hass.states.get("sensor.tilbudsavis_netto")
    assert before.state == "2026-12-18T11:00:00+00:00"

    api.all_fail = True
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    after = hass.states.get("sensor.tilbudsavis_netto")
    assert after.state == before.state
    assert hass.states.get("sensor.tilbud_kaffe").state == "unavailable"


async def test_retry_after_15_minutes_then_back_to_6_hours(hass, api):
    api.offers["kaffe"] = [offer("Netto", 20)]
    api.offers["smør"] = [offer("Netto", 10)]
    entry = make_entry(hass, ["kaffe", "smør"])
    coordinator = await setup(hass, entry)
    assert coordinator.update_interval == SIX_HOURS

    api.failing_terms = {"smør"}
    await coordinator.async_refresh()
    assert coordinator.update_interval == FIFTEEN_MINUTES

    api.failing_terms = set()
    await coordinator.async_refresh()
    assert coordinator.update_interval == SIX_HOURS
    assert hass.states.get("sensor.tilbud_smor").state == "1"


async def test_a_timeout_counts_as_a_failed_request():
    from custom_components.etilbudsavis.coordinator import _get_json

    class SlowSession:
        def get(self, *args, **kwargs):
            raise TimeoutError

    with pytest.raises(UpdateFailed):
        await _get_json(SlowSession(), "https://example.invalid", {})
