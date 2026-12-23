"""DataUpdateCoordinator for Buy Me a Pie."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BuyMeAPieApi, BuyMeAPieApiError, BuyMeAPieAuthError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

type BuyMeAPieConfigEntry = ConfigEntry[BuyMeAPieCoordinator]


@dataclass
class ShoppingList:
    """A shopping list and its items, newest first."""

    name: str
    items: list[dict[str, Any]]


@dataclass
class BuyMeAPieData:
    """Everything fetched from one account."""

    lists: dict[str, ShoppingList]
    unique_items: dict[str, dict[str, Any]]  # lowercase title -> dictionary entry


class BuyMeAPieCoordinator(DataUpdateCoordinator[BuyMeAPieData]):
    """Coordinator to fetch Buy Me a Pie lists and items."""

    config_entry: BuyMeAPieConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: BuyMeAPieConfigEntry,
        api: BuyMeAPieApi,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.api = api

    async def _async_update_data(self) -> BuyMeAPieData:
        """Fetch all lists and their items from the API."""
        try:
            unique_items = await self.api.get_unique_items()
            lists = {
                info["id"]: ShoppingList(
                    name=info["name"],
                    items=sorted(
                        (
                            item
                            for item in await self.api.get_items(info["id"])
                            if not item.get("deleted", False)
                        ),
                        key=lambda item: item.get("updated_at", 0),
                        reverse=True,
                    ),
                )
                for info in await self.api.get_lists()
            }
        except BuyMeAPieAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except BuyMeAPieApiError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        # The API may have duplicates like "Agurk" and "agurk"; keep the most used
        unique_lookup: dict[str, dict[str, Any]] = {}
        for item in unique_items:
            if item.get("deleted", False):
                continue
            key = item["title"].lower()
            existing = unique_lookup.get(key)
            if existing is None or item.get("use_count", 0) > existing.get(
                "use_count", 0
            ):
                unique_lookup[key] = item

        return BuyMeAPieData(lists=lists, unique_items=unique_lookup)
