"""A fake Buy Me a Pie account, served through Home Assistant's mocked aiohttp session."""

from collections.abc import Callable
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.buymeapie.const import DEFAULT_API_BASE_URL, DOMAIN
from homeassistant.core import HomeAssistant

LOGIN = "user@example.com"
DATA = {"login": LOGIN, "pin": "1234", "api_url": DEFAULT_API_BASE_URL}

LISTS = [{"id": "l1", "name": "Groceries"}, {"id": "l2", "name": "Hardware"}]
ITEMS = [
    {"id": "i1", "title": "Milk", "amount": "2 l", "updated_at": 1},
    {"id": "i2", "title": "Bread", "is_purchased": True, "updated_at": 2},
    {"id": "i3", "title": "Gone", "deleted": True, "updated_at": 3},
]
UNIQUE = [
    {"title": "Milk", "group_id": 5, "use_count": 9},
    {"title": "milk", "group_id": 1, "use_count": 2},
    {"title": "Oat milk", "group_id": 7, "use_count": 4},
    {"title": "Old", "deleted": True},
]


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations: None) -> None:
    """Allow loading custom_components."""


@pytest.fixture
def api(aioclient_mock: AiohttpClientMocker) -> Callable[..., AiohttpClientMocker]:
    """Return a function that (re)defines what the fake server answers."""

    def configure(
        *,
        lists: list[dict[str, Any]] = LISTS,
        fail: str | None = None,
        **failure: Any,
    ) -> AiohttpClientMocker:
        aioclient_mock.clear_requests()
        routes: dict[str, tuple[str, Any]] = {
            "bauth": ("get", {"login": LOGIN}),
            "lists": ("get", lists),
            "unique_items": ("get", UNIQUE),
            "lists/l1/items": ("get", ITEMS),
            "lists/l2/items": ("get", []),
            "lists/l3/items": ("get", []),
            "add": ("post", {}),
            "update": ("put", {}),
            "delete": ("delete", None),
        }
        for name, (method, json) in routes.items():
            path = {
                "add": "lists/l1/items",
                "update": "lists/l1/items/i1",
                "delete": "lists/l1/items/i1",
            }.get(name, name)
            response = {"status": 204} if method == "delete" else {"json": json}
            if fail in (name, "all"):
                response = failure
            aioclient_mock.request(method, f"{DEFAULT_API_BASE_URL}/{path}", **response)
        return aioclient_mock

    configure()
    return configure


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """Return a config entry added to Home Assistant."""
    entry = MockConfigEntry(domain=DOMAIN, title=LOGIN, unique_id=LOGIN, data=DATA)
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def loaded(
    hass: HomeAssistant, api: Callable[..., AiohttpClientMocker], entry: MockConfigEntry
) -> MockConfigEntry:
    """Return a loaded config entry."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture(autouse=True)
def _no_refresh_cooldown():
    """Refresh right after each action instead of debouncing for 10 seconds."""
    with patch(
        "homeassistant.helpers.update_coordinator.REQUEST_REFRESH_DEFAULT_COOLDOWN", 0
    ):
        yield
