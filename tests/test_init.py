"""Test setup, updates, diagnostics and the card resource."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components import buymeapie
from custom_components.buymeapie.const import DOMAIN
from custom_components.buymeapie.diagnostics import async_get_config_entry_diagnostics
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.helpers import entity_registry as er

GROCERIES = "todo.user_example_com_groceries"
HARDWARE = "todo.user_example_com_hardware"


async def test_load_and_unload(hass, loaded) -> None:
    """The entry loads one entity per list and unloads cleanly."""
    assert loaded.state is ConfigEntryState.LOADED
    assert hass.states.get(GROCERIES).state == "1"
    assert hass.states.get(HARDWARE).state == "0"
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert loaded.state is ConfigEntryState.NOT_LOADED


@pytest.mark.parametrize("path", ["lists", "lists/l1/items", "unique_items"])
async def test_setup_retry(hass, api, entry, path) -> None:
    """Setup is retried while the service is down."""
    api(fail=path, status=500)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize("path", ["lists", "lists/l1/items", "unique_items"])
async def test_setup_auth_failed(hass, api, entry, path) -> None:
    """A rejected PIN asks the user to sign in again."""
    api(fail=path, status=401)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert [
        f["context"]["source"] for f in hass.config_entries.flow.async_progress()
    ] == [SOURCE_REAUTH]


async def test_unavailable_and_recovery(hass, api, loaded, caplog) -> None:
    """A list that can't be fetched is unavailable, not empty, and logged once."""
    api(fail="lists/l1/items", status=500)
    for _ in range(3):
        await loaded.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(GROCERIES).state == "unavailable"
    assert [r.levelname for r in caplog.records].count("ERROR") == 1
    api()
    await loaded.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(GROCERIES).state == "1"


async def test_lists_come_and_go(hass, api, loaded) -> None:
    """Entities follow the lists of the account."""
    hardware = er.async_get(hass).async_get(HARDWARE)
    api(lists=[{"id": "l1", "name": "Groceries"}, {"id": "l3", "name": "Garden"}])
    await loaded.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("todo.user_example_com_garden").state == "0"
    assert hass.states.get(HARDWARE) is None
    assert er.async_get(hass).async_get(HARDWARE) is None
    # and a list that returns gets its old entity id back
    api()
    await loaded.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert er.async_get(hass).async_get(HARDWARE).unique_id == hardware.unique_id


async def test_diagnostics_hold_nothing_private(hass, loaded) -> None:
    """Diagnostics carry counts, not credentials or contents."""
    result = await async_get_config_entry_diagnostics(hass, loaded)
    assert result["lists"] == {
        "l1": {"items": 2, "purchased": 1},
        "l2": {"items": 0, "purchased": 0},
    }
    for private in ("user@example.com", "1234", "Groceries", "Milk"):
        assert private not in json.dumps(result)


def _lovelace(items):
    return SimpleNamespace(
        resources=SimpleNamespace(
            loaded=False,
            async_load=AsyncMock(),
            async_items=lambda: items,
            async_update_item=AsyncMock(),
            async_create_item=AsyncMock(),
        )
    )


async def test_card_resource() -> None:
    """The resource is created once and updated when the version changes."""
    new = f"{buymeapie.CARD_URL}?v={buymeapie.CARD_VERSION}"
    lovelace = _lovelace([{"id": "x", "url": "/other.js"}])
    await buymeapie._register_lovelace_resource(Mock(data={"lovelace": lovelace}), new)
    lovelace.resources.async_create_item.assert_awaited_once()

    lovelace = _lovelace([{"id": "x", "url": f"{buymeapie.CARD_URL}?v=1"}])
    await buymeapie._register_lovelace_resource(Mock(data={"lovelace": lovelace}), new)
    lovelace.resources.async_update_item.assert_awaited_once_with(
        "x", {"url": new, "res_type": "module"}
    )
    lovelace.resources.async_create_item.assert_not_awaited()


@pytest.mark.parametrize(
    "lovelace", [None, SimpleNamespace(resources=None), SimpleNamespace()]
)
async def test_card_fallback(lovelace) -> None:
    """Without a resource collection the card is loaded as extra JS."""
    with patch("homeassistant.components.frontend.add_extra_js_url") as add:
        hass = Mock(data={"lovelace": lovelace})
        await buymeapie._register_lovelace_resource(hass, "/card.js")
    add.assert_called_once_with(hass, "/card.js")


def test_versions_match() -> None:
    """The version is bumped everywhere; the card's cache key depends on it."""
    root = Path(buymeapie.__file__).parent
    version = json.loads((root / "manifest.json").read_text())["version"]
    assert buymeapie.CARD_VERSION == version
    assert f'CARD_VERSION = "{version}"' in (root / "buymeapie-card.js").read_text()
    assert f'version = "{version}"' in (root.parents[1] / "pyproject.toml").read_text()
    assert (root / "strings.json").read_text() == (
        root / "translations/en.json"
    ).read_text()
    assert DOMAIN == root.name
