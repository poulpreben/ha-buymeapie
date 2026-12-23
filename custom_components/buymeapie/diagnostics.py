"""Diagnostics support for Buy Me a Pie."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_LOGIN, CONF_PIN
from .coordinator import BuyMeAPieConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: BuyMeAPieConfigEntry
) -> dict[str, Any]:
    """Return diagnostics without credentials, list names or item titles."""
    coordinator = entry.runtime_data
    return {
        "entry_data": async_redact_data(entry.data, {CONF_LOGIN, CONF_PIN}),
        "last_update_success": coordinator.last_update_success,
        "unique_items": len(coordinator.data.unique_items),
        "lists": {
            list_id: {
                "items": len(shopping_list.items),
                "purchased": sum(
                    bool(item.get("is_purchased")) for item in shopping_list.items
                ),
            }
            for list_id, shopping_list in coordinator.data.lists.items()
        },
    }
