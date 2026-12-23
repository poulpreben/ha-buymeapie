"""Test every config flow, including recovery from each error."""

from unittest.mock import patch

import pytest

from custom_components.buymeapie.const import DEFAULT_API_BASE_URL, DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from .conftest import DATA, LOGIN

ERRORS = pytest.mark.parametrize(
    ("failure", "error"),
    [
        ({"status": 401}, "invalid_auth"),
        ({"status": 500}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
        ({"text": "not json"}, "cannot_connect"),
        ({"exc": RuntimeError()}, "unknown"),
    ],
)


@pytest.fixture(autouse=True)
def _setup_entry():
    """Only the flows are under test here."""
    with patch("custom_components.buymeapie.async_setup_entry", return_value=True):
        yield


async def test_user_flow(hass, api) -> None:
    """A valid login creates an entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == LOGIN
    assert result["data"] == DATA
    assert result["result"].unique_id == LOGIN


@ERRORS
async def test_user_flow_errors(hass, api, failure, error) -> None:
    """Each error is shown, after which the flow can still finish."""
    api(fail="bauth", **failure)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=DATA
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    api()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_duplicate_account(hass, api, entry) -> None:
    """The same account can't be added twice."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=DATA
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@ERRORS
async def test_reauth(hass, api, entry, failure, error) -> None:
    """A new PIN can be entered, also after an error."""
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    api(fail="bauth", **failure)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"pin": "9999"}
    )
    assert result["errors"] == {"base": error}
    assert entry.data == DATA
    api()
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"pin": "4321"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {**DATA, "pin": "4321"}


@ERRORS
async def test_reconfigure(hass, api, entry, failure, error) -> None:
    """The PIN and API URL can be changed, also after an error."""
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    new = {"pin": "4321", "api_url": DEFAULT_API_BASE_URL + "/"}
    api(fail="bauth", **failure)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], new)
    assert result["errors"] == {"base": error}
    api()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], new)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {**DATA, **new}
