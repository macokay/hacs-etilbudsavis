"""The sensor with the price of the best offer per search term."""

from homeassistant.helpers import entity_registry as er

from custom_components.etilbudsavis.const import CONF_PRICE_PER_LITER
from tests.helpers import make_entry, offer, setup


def price_id(hass, entry):
    return er.async_get(hass).async_get_entity_id(
        "sensor", "etilbudsavis", f"{entry.entry_id}_kaffe_best_price"
    )


async def enabled(hass, entry):
    """Set up the entry and enable the sensor, which is off by default."""
    await setup(hass, entry)
    entity_id = price_id(hass, entry)
    registry = er.async_get(hass)
    assert registry.async_get(entity_id).disabled
    registry.async_update_entity(entity_id, disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    return entity_id


async def test_the_price_is_taken_among_all_offers(hass, api):
    # More offers than are listed, with the cheapest one last
    api.offers["kaffe"] = [offer("Netto", 40 + i) for i in range(6)] + [
        offer("Lidl", 25, heading="Billig kaffe")
    ]
    entity_id = await enabled(hass, make_entry(hass, ["kaffe"]))

    state = hass.states.get(entity_id)
    assert state.state == "25.0"
    assert state.attributes["unit_of_measurement"] == "kr"
    assert state.attributes["store"] == "Lidl"
    assert state.attributes["heading"] == "Billig kaffe"


async def test_state_stays_in_kroner_when_picked_by_unit_price(hass, api):
    api.offers["kaffe"] = [
        offer("Netto", 20, unit="l", size=0.25),  # 80 kr per liter
        offer("Lidl", 60, unit="l", size=2),  # 30 kr per liter
    ]
    entry = make_entry(hass, ["kaffe"], **{CONF_PRICE_PER_LITER: True})
    entity_id = await enabled(hass, entry)

    state = hass.states.get(entity_id)
    assert state.state == "60.0"
    assert state.attributes["price_per_liter"] == 30.0
    assert state.attributes["unit_of_measurement"] == "kr"


async def test_no_offers_is_unknown(hass, api):
    api.offers["kaffe"] = []
    entity_id = await enabled(hass, make_entry(hass, ["kaffe"]))

    assert hass.states.get(entity_id).state == "unknown"


async def test_a_failed_search_is_unavailable(hass, api):
    api.offers["kaffe"] = [offer("Netto", 20)]
    api.failing_terms = {"kaffe"}
    entry = make_entry(hass, ["kaffe"], catalogs=["Netto"])
    entity_id = await enabled(hass, entry)

    assert hass.states.get(entity_id).state == "unavailable"


async def test_the_entity_id_follows_the_chosen_language(hass, api):
    api.offers["kaffe"] = [offer("Netto", 20)]
    entry = make_entry(hass, ["kaffe"], language="en")
    await setup(hass, entry)

    assert price_id(hass, entry) == "sensor.best_price_kaffe"
