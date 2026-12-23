"""Todo platform for Buy Me a Pie integration."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import BuyMeAPieApiError, BuyMeAPieAuthError
from .const import DOMAIN
from .coordinator import BuyMeAPieConfigEntry, BuyMeAPieCoordinator

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BuyMeAPieConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Buy Me a Pie todo entities from a config entry."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _sync_lists() -> None:
        """Add entities for new lists and remove those of deleted lists."""
        if not coordinator.last_update_success:
            return
        current = set(coordinator.data.lists)
        if current == known:
            return
        registry = er.async_get(hass)
        unique_ids = {f"{entry.entry_id}_{list_id}" for list_id in current}
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
            if entity.unique_id not in unique_ids:
                registry.async_remove(entity.entity_id)
        async_add_entities(
            BuyMeAPieTodoListEntity(coordinator, list_id) for list_id in current - known
        )
        known.clear()
        known.update(current)

    _sync_lists()
    entry.async_on_unload(coordinator.async_add_listener(_sync_lists))


class BuyMeAPieTodoListEntity(CoordinatorEntity[BuyMeAPieCoordinator], TodoListEntity):
    """A Buy Me a Pie shopping list as a Home Assistant todo entity."""

    _attr_has_entity_name = True
    _attr_translation_key = "shopping_list"
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(self, coordinator: BuyMeAPieCoordinator, list_id: str) -> None:
        """Initialize the todo list entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._list_id = list_id
        self._attr_name = coordinator.data.lists[list_id].name
        self._attr_unique_id = f"{entry.entry_id}_{list_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Buy Me a Pie",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://buymeapie.com",
        )

    @property
    def available(self) -> bool:
        """Return whether the list could be fetched and still exists."""
        return super().available and self._list_id in self.coordinator.data.lists

    @property
    def todo_items(self) -> list[TodoItem] | None:
        """Return the todo items for this list."""
        shopping_list = self.coordinator.data.lists.get(self._list_id)
        if shopping_list is None:
            return None
        return [
            TodoItem(
                uid=item["id"],
                summary=item.get("title", ""),
                description=item.get("amount", ""),
                status=(
                    TodoItemStatus.COMPLETED
                    if item.get("is_purchased", False)
                    else TodoItemStatus.NEEDS_ACTION
                ),
            )
            for item in shopping_list.items
        ]

    @contextmanager
    def _api_errors(self) -> Generator[None]:
        """Turn API failures into errors Home Assistant shows to the user."""
        try:
            yield
        except BuyMeAPieAuthError as err:
            self.coordinator.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except BuyMeAPieApiError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="action_failed",
                translation_placeholders={"error": str(err)},
            ) from err

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Create a todo item, reusing the category from previous usage."""
        title = item.summary or ""
        match = self.coordinator.data.unique_items.get(title.lower(), {})
        with self._api_errors():
            await self.coordinator.api.add_item(
                list_id=self._list_id,
                title=title,
                amount=item.description,
                group_id=match.get("group_id"),
            )
        await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Update an existing todo item."""
        assert item.uid is not None
        with self._api_errors():
            await self.coordinator.api.update_item(
                list_id=self._list_id,
                item_id=item.uid,
                title=item.summary,
                amount=item.description,
                is_purchased=(
                    None
                    if item.status is None
                    else item.status == TodoItemStatus.COMPLETED
                ),
            )
        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Delete todo items."""
        try:
            with self._api_errors():
                for uid in uids:
                    await self.coordinator.api.delete_item(
                        list_id=self._list_id, item_id=uid
                    )
        finally:
            # Some items may be gone even if a later one failed
            await self.coordinator.async_request_refresh()
