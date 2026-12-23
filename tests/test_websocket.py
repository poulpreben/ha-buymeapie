"""Test the WebSocket commands used by the card."""

import pytest


@pytest.mark.parametrize(
    ("query", "titles"),
    [("milk", ["Milk", "Oat milk"]), ("", ["Milk", "Oat milk"]), ("zzz", [])],
)
async def test_autocomplete(hass, loaded, hass_ws_client, query, titles) -> None:
    """Prefix matches come before substring matches."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "buymeapie/autocomplete", "query": query})
    assert [i["title"] for i in (await client.receive_json())["result"]] == titles


async def test_categories(hass, loaded, hass_ws_client) -> None:
    """Categories map lowercase titles to the most used group."""
    client = await hass_ws_client(hass)
    for extra in ({}, {"entry_id": loaded.entry_id}):
        await client.send_json_auto_id({"type": "buymeapie/categories", **extra})
        assert (await client.receive_json())["result"] == {"milk": 5, "oat milk": 7}


async def test_not_loaded(hass, loaded, hass_ws_client) -> None:
    """Without a loaded account the results are empty."""
    client = await hass_ws_client(hass)
    await hass.config_entries.async_unload(loaded.entry_id)
    for extra in ({}, {"entry_id": loaded.entry_id}):
        await client.send_json_auto_id({"type": "buymeapie/categories", **extra})
        assert (await client.receive_json())["result"] == {}
        await client.send_json_auto_id({"type": "buymeapie/autocomplete", **extra})
        assert (await client.receive_json())["result"] == []
