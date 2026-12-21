"""Names, language, device and entity IDs of the eTilbudsavis integration."""

import pytest
from homeassistant.config_entries import SOURCE_RECONFIGURE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er

from custom_components.etilbudsavis.const import (
    CONF_CATALOGS,
    CONF_FEATURES,
    CONF_LANGUAGE,
    CONF_SEARCH_TERMS,
    DOMAIN,
)
from tests.helpers import make_entry, offer, setup


def names(hass, entry):
    registry = er.async_get(hass)
    return {
        e.unique_id.removeprefix(f"{entry.entry_id}_"): hass.states.get(
            e.entity_id
        ).attributes["friendly_name"]
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        if not e.disabled  # the best price sensor is off by default
    }


def entry_with(hass, language):
    entry = make_entry(hass, ["kaffe"], catalogs=["Netto"], **{CONF_LANGUAGE: language})
    return entry


async def test_an_entry_without_a_language_keeps_its_danish_names(hass, api):
    api.offers["kaffe"] = [offer("Netto", 20)]
    entry = make_entry(
        hass, ["kaffe"], catalogs=["Netto"]
    )  # before the language choice
    await setup(hass, entry)

    assert names(hass, entry) == {
        "kaffe": "Tilbud - Kaffe",
        "catalog_netto": "Tilbudsavis - Netto",
    }


async def test_english_names(hass, api):
    api.offers["kaffe"] = [offer("Netto", 20)]
    entry = entry_with(hass, "en")
    await setup(hass, entry)

    assert names(hass, entry) == {
        "kaffe": "Offers - Kaffe",
        "catalog_netto": "Catalog - Netto",
    }


async def test_the_names_and_entity_ids_are_the_same_as_before(hass, api):
    """No device is added, so nothing is prefixed and no ID changes."""
    api.offers["kaffe"] = [offer("Netto", 20)]
    entry = make_entry(hass, ["kaffe"], catalogs=["Netto"])
    await setup(hass, entry)

    assert (
        hass.states.get("sensor.tilbud_kaffe").attributes["friendly_name"]
        == "Tilbud - Kaffe"
    )
    assert (
        hass.states.get("sensor.tilbudsavis_netto").attributes["friendly_name"]
        == "Tilbudsavis - Netto"
    )


async def test_reconfigure_changes_the_language_but_not_the_entity_ids(hass, api):
    api.offers["kaffe"] = [offer("Netto", 20)]
    entry = make_entry(hass, ["kaffe"], catalogs=["Netto"])
    await setup(hass, entry)
    ids = {
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    }

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_LANGUAGE: "en"}
    )
    await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_LANGUAGE] == "en"
    assert {
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    } == ids
    assert names(hass, entry)["kaffe"] == "Offers - Kaffe"


@pytest.mark.parametrize(
    ("home_assistant", "expected"), [("da", "da"), ("en-GB", "en"), ("de", "en")]
)
async def test_setup_preselects_the_language_of_home_assistant(
    hass, home_assistant, expected
):
    hass.config.language = home_assistant
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    default = next(
        k.default() for k in result["data_schema"].schema if k == CONF_LANGUAGE
    )
    assert default == expected


async def test_setup_stores_the_chosen_language(hass, api):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_FEATURES: ["search"], CONF_LANGUAGE: "da"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SEARCH_TERMS: "kaffe"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_LANGUAGE] == "da"
    assert result["data"][CONF_SEARCH_TERMS] == ["kaffe"]
    assert result["data"][CONF_CATALOGS] == []
