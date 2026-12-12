"""Unit tests for HomeWizardLiteApi."""

from __future__ import annotations

import asyncio
import base64
import hashlib
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from custom_components.homewizard_lite.api import (
    REQUEST_TIMEOUT,
    HomeWizardLiteApi,
    HomeWizardLiteAuthError,
)
from custom_components.homewizard_lite.const import LOGIN_URL, PLUGS_URL


def _make_response(status: int = 200, json_data=None, raise_error: Exception | None = None):
    """Create an async context manager mock for an aiohttp response."""
    resp = MagicMock()
    resp.status = status
    resp.json = AsyncMock(return_value=json_data)
    if raise_error is not None:
        resp.raise_for_status = MagicMock(side_effect=raise_error)
    else:
        resp.raise_for_status = MagicMock()

    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=None)
    return cm


async def test_async_login_success() -> None:
    """Login uses BasicAuth header with SHA1 password hash, Connection: close, and caches token."""
    session = MagicMock()
    session.get.return_value = _make_response(
        200, {"status": "ok", "session": "token-123"}
    )

    api = HomeWizardLiteApi(session, "user@example.com", "secret-pw")
    token = await api.async_login()

    assert token == "token-123"
    assert api._session_token == "token-123"

    session.get.assert_called_once()
    args, kwargs = session.get.call_args
    assert args[0] == LOGIN_URL
    expected_hash = hashlib.sha1(b"secret-pw").hexdigest()
    expected_b64 = base64.b64encode(f"user@example.com:{expected_hash}".encode()).decode("ascii")
    assert kwargs["headers"] == {
        "Authorization": f"Basic {expected_b64}",
        "Connection": "close",
    }
    assert kwargs["timeout"] == REQUEST_TIMEOUT


async def test_async_login_invalid_credentials() -> None:
    """Login raises HomeWizardLiteAuthError when status is not ok or session missing."""
    session = MagicMock()
    session.get.return_value = _make_response(
        200, {"status": "failed", "errorMessage": "Invalid credentials"}
    )

    api = HomeWizardLiteApi(session, "user@example.com", "wrong")
    with pytest.raises(HomeWizardLiteAuthError, match="Invalid credentials"):
        await api.async_login()


@pytest.mark.parametrize("status_code", [401, 403])
async def test_async_login_http_auth_status(status_code: int) -> None:
    """Login raises HomeWizardLiteAuthError on HTTP 401/403."""
    session = MagicMock()
    session.get.return_value = _make_response(status_code)

    api = HomeWizardLiteApi(session, "user@example.com", "wrong")
    with pytest.raises(HomeWizardLiteAuthError):
        await api.async_login()


async def test_async_login_http_server_error() -> None:
    """Login raises ClientResponseError on HTTP 5xx."""
    err = aiohttp.ClientResponseError(
        request_info=MagicMock(), history=(), status=502, message="Bad Gateway"
    )
    session = MagicMock()
    session.get.return_value = _make_response(502, raise_error=err)

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    with pytest.raises(aiohttp.ClientResponseError):
        await api.async_login()


async def test_async_login_retries_once_on_server_disconnected() -> None:
    """Login retries once on ServerDisconnectedError and succeeds."""
    disconnect_cm = MagicMock()
    disconnect_cm.__aenter__ = AsyncMock(
        side_effect=aiohttp.ServerDisconnectedError("closed")
    )
    disconnect_cm.__aexit__ = AsyncMock(return_value=None)

    session = MagicMock()
    session.get.side_effect = [
        disconnect_cm,
        _make_response(200, {"status": "ok", "session": "recovered-token"}),
    ]

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    token = await api.async_login()

    assert token == "recovered-token"
    assert session.get.call_count == 2


async def test_async_get_plugs_caches_session_token() -> None:
    """Subsequent async_get_plugs calls reuse the cached session token without re-login."""
    session = MagicMock()
    plugs_payload = [{"id": "plug1", "devices": [{"id": "dev1", "name": "Lamp"}]}]
    session.get.side_effect = [
        _make_response(200, {"status": "ok", "session": "cached-token"}),
        _make_response(200, plugs_payload),
        _make_response(200, plugs_payload),
    ]

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    first = await api.async_get_plugs()
    second = await api.async_get_plugs()

    assert first == plugs_payload
    assert second == plugs_payload
    assert session.get.call_count == 3
    for call in session.get.call_args_list[1:]:
        assert call.args[0] == PLUGS_URL
        assert call.kwargs["headers"] == {
            "X-Session-Token": "cached-token",
            "Connection": "close",
        }
        assert call.kwargs["timeout"] == REQUEST_TIMEOUT


async def test_concurrent_calls_only_login_once() -> None:
    """Concurrent requests without a cached token share a single login call."""
    session = MagicMock()
    plugs_payload = [{"id": "plug1", "devices": []}]

    def _side_effect(url, **kwargs):
        if url == LOGIN_URL:
            return _make_response(200, {"status": "ok", "session": "shared-token"})
        return _make_response(200, plugs_payload)

    session.get.side_effect = _side_effect

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    res1, res2 = await asyncio.gather(api.async_get_plugs(), api.async_get_plugs())

    assert res1 == plugs_payload
    assert res2 == plugs_payload
    login_calls = [c for c in session.get.call_args_list if c.args[0] == LOGIN_URL]
    assert len(login_calls) == 1


@pytest.mark.parametrize("status_code", [401, 403])
async def test_async_get_plugs_reauthenticates_on_auth_error(status_code: int) -> None:
    """async_get_plugs refreshes the token and retries once on 401/403 with timeout."""
    session = MagicMock()
    plugs_payload = [{"id": "plug1", "devices": []}]
    session.get.side_effect = [
        _make_response(status_code),
        _make_response(200, {"status": "ok", "session": "new-token"}),
        _make_response(200, plugs_payload),
    ]

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    api._session_token = "expired-token"

    result = await api.async_get_plugs()

    assert result == plugs_payload
    assert api._session_token == "new-token"
    assert session.get.call_count == 3
    retry_call = session.get.call_args_list[2]
    assert retry_call.kwargs["headers"]["X-Session-Token"] == "new-token"
    assert retry_call.kwargs["timeout"] == REQUEST_TIMEOUT


async def test_async_get_plugs_raises_on_server_error() -> None:
    """Non-auth HTTP errors are propagated via raise_for_status."""
    err = aiohttp.ClientResponseError(
        request_info=MagicMock(), history=(), status=500, message="Server Error"
    )
    session = MagicMock()
    session.get.return_value = _make_response(500, raise_error=err)

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    api._session_token = "valid-token"

    with pytest.raises(aiohttp.ClientResponseError):
        await api.async_get_plugs()


@pytest.mark.parametrize(("turn_on", "expected_action"), [(True, "On"), (False, "Off")])
async def test_async_switch_sends_action(turn_on: bool, expected_action: str) -> None:
    """async_switch posts On/Off action with X-Session-Token and Connection: close."""
    session = MagicMock()
    session.post.return_value = _make_response(200)

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    api._session_token = "tok-1"

    await api.async_switch("plug-42", "dev-7", turn_on)

    session.post.assert_called_once()
    args, kwargs = session.post.call_args
    assert args[0] == f"{PLUGS_URL}/plug-42/devices/dev-7/action"
    assert kwargs["json"] == {"action": expected_action}
    assert kwargs["headers"] == {
        "X-Session-Token": "tok-1",
        "Content-Type": "application/json",
        "Connection": "close",
    }
    assert kwargs["timeout"] == REQUEST_TIMEOUT


async def test_async_switch_reauthenticates_on_401() -> None:
    """async_switch refreshes token and retries POST on 401 with timeout."""
    session = MagicMock()
    session.get.return_value = _make_response(
        200, {"status": "ok", "session": "fresh-token"}
    )
    session.post.side_effect = [
        _make_response(401),
        _make_response(200),
    ]

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    api._session_token = "stale-token"

    await api.async_switch("plug-1", "dev-1", True)

    assert api._session_token == "fresh-token"
    assert session.post.call_count == 2
    retry_call = session.post.call_args_list[1]
    assert retry_call.kwargs["headers"]["X-Session-Token"] == "fresh-token"
    assert retry_call.kwargs["timeout"] == REQUEST_TIMEOUT


async def test_async_switch_retries_once_on_server_disconnected() -> None:
    """ServerDisconnectedError retries once with the same token without re-login."""
    disconnect_cm = MagicMock()
    disconnect_cm.__aenter__ = AsyncMock(
        side_effect=aiohttp.ServerDisconnectedError("closed")
    )
    disconnect_cm.__aexit__ = AsyncMock(return_value=None)

    session = MagicMock()
    session.post.side_effect = [disconnect_cm, _make_response(200)]

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    api._session_token = "tok-1"

    await api.async_switch("plug-1", "dev-1", True)

    assert session.post.call_count == 2
    session.get.assert_not_called()


async def test_async_switch_serializes_commands_per_plug() -> None:
    """Concurrent async_switch calls on the same plug do not overlap."""
    active = 0
    max_active = 0

    class _TrackingCM:
        async def __aenter__(self):
            nonlocal active, max_active
            active += 1
            max_active = max(max_active, active)
            await asyncio.sleep(0.02)
            resp = MagicMock()
            resp.status = 200
            resp.raise_for_status = MagicMock()
            return resp

        async def __aexit__(self, *args):
            nonlocal active
            active -= 1

    session = MagicMock()
    session.post.side_effect = lambda *a, **kw: _TrackingCM()

    api = HomeWizardLiteApi(session, "user@example.com", "pw")
    api._session_token = "tok-1"

    await asyncio.gather(
        api.async_switch("plug-1", "dev-1", True),
        api.async_switch("plug-1", "dev-2", False),
    )

    assert session.post.call_count == 2
    assert max_active == 1


async def test_verify_ssl_false_passes_ssl_false() -> None:
    """When verify_ssl=False, ssl=False is passed to login, get_plugs, and switch."""
    session = MagicMock()
    session.get.side_effect = [
        _make_response(200, {"status": "ok", "session": "tok-insecure"}),
        _make_response(200, []),
    ]
    session.post.return_value = _make_response(200)

    api = HomeWizardLiteApi(session, "user@example.com", "pw", verify_ssl=False)
    await api.async_login()
    await api.async_get_plugs()
    await api.async_switch("plug-1", "dev-1", True)

    assert session.get.call_args_list[0].kwargs["ssl"] is False
    assert session.get.call_args_list[1].kwargs["ssl"] is False
    assert session.post.call_args_list[0].kwargs["ssl"] is False
