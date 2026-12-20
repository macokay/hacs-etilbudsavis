"""Best offer, search failures and retry behaviour of the eTilbudsavis coordinator."""

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.etilbudsavis.const import CONF_PRICE_PER_KG
from tests.helpers import make_entry, offer, setup

SIX_HOURS = timedelta(hours=6)
FIFTEEN_MINUTES = timedelta(minutes=15)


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
