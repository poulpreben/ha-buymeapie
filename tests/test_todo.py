"""Test the todo entity."""

import pytest

from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.exceptions import HomeAssistantError

ENTITY = "todo.user_example_com_groceries"
ACTIONS = [
    ("add_item", {"item": "milk", "description": "1 l"}, "add"),
    ("update_item", {"item": "i1", "status": "completed"}, "update"),
    ("remove_item", {"item": "i1"}, "delete"),
]


async def _call(hass, service, data, **kwargs):
    return await hass.services.async_call(
        "todo", service, data, target={"entity_id": ENTITY}, blocking=True, **kwargs
    )


async def test_items(hass, loaded) -> None:
    """Items are listed newest first, without deleted ones."""
    result = await _call(hass, "get_items", {}, return_response=True)
    assert [(i["summary"], i["status"]) for i in result[ENTITY]["items"]] == [
        ("Bread", "completed"),
        ("Milk", "needs_action"),
    ]


async def test_entity_without_list(hass, loaded) -> None:
    """An entity whose list vanished has no items."""
    entity = hass.data["todo"].get_entity(ENTITY)
    entity.coordinator.data.lists.clear()
    assert not entity.available
    assert entity.todo_items is None


@pytest.mark.parametrize(
    ("service", "data", "sent"),
    [
        (
            *ACTIONS[0][:2],
            {"title": "milk", "is_purchased": False, "amount": "1 l", "group_id": 5},
        ),
        (*ACTIONS[1][:2], {"title": "Milk", "amount": "2 l", "is_purchased": True}),
        (*ACTIONS[2][:2], None),
    ],
)
async def test_actions(hass, api, loaded, service, data, sent) -> None:
    """Actions reach the API; new items reuse the most used category."""
    mock = api()
    await _call(hass, service, data)
    assert mock.mock_calls[0][2] == sent
    assert len(mock.mock_calls) > 1  # refreshed afterwards


@pytest.mark.parametrize(("service", "data", "route"), ACTIONS)
async def test_action_errors(hass, api, loaded, service, data, route) -> None:
    """Failures are raised, and a rejected PIN starts a reauth flow."""
    api(fail=route, status=500)
    with pytest.raises(HomeAssistantError) as err:
        await _call(hass, service, data)
    assert err.value.translation_key == "action_failed"
    assert not hass.config_entries.flow.async_progress()

    api(fail=route, status=401)
    with pytest.raises(HomeAssistantError) as err:
        await _call(hass, service, data)
    assert err.value.translation_key == "invalid_auth"
    await hass.async_block_till_done()
    assert [
        f["context"]["source"] for f in hass.config_entries.flow.async_progress()
    ] == [SOURCE_REAUTH]
