import asyncio
import base64
import hashlib
import logging
from typing import Any

import aiohttp

from .const import LOGIN_URL, PLUGS_URL

_LOGGER = logging.getLogger(__name__)
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=15)
DISCONNECT_RETRY_DELAY = 0.2
SWITCH_COMMAND_DELAY = 0.2


class HomeWizardLiteAuthError(Exception):
    """Fehler bei der Anmeldung."""


class _HomeWizardLiteUnauthorizedError(Exception):
    """Interner Marker für abgelaufenes oder ungültiges Session-Token."""


class HomeWizardLiteApi:
    """Asynchroner Client für die HomeWizard Lite Cloud API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        username: str,
        password: str,
        verify_ssl: bool = True,
        switch_delay: float = SWITCH_COMMAND_DELAY,
    ) -> None:
        self._session = session
        self._username = username
        self._password_hash = hashlib.sha1(password.encode("utf-8")).hexdigest()
        self._verify_ssl = verify_ssl
        self.switch_delay = switch_delay
        self._session_token: str | None = None
        self._login_lock = asyncio.Lock()
        self._plug_locks: dict[str, asyncio.Lock] = {}

    def _basic_auth_header(self) -> str:
        credentials = f"{self._username}:{self._password_hash}".encode("utf-8")
        return f"Basic {base64.b64encode(credentials).decode('ascii')}"

    async def _perform_login(self) -> str:
        headers = {
            "Authorization": self._basic_auth_header(),
            "Connection": "close",
        }

        kwargs: dict[str, Any] = {"headers": headers, "timeout": REQUEST_TIMEOUT}
        if not self._verify_ssl:
            kwargs["ssl"] = False

        for attempt in range(2):
            try:
                async with self._session.get(LOGIN_URL, **kwargs) as resp:
                    if resp.status in (401, 403):
                        raise HomeWizardLiteAuthError("Login fehlgeschlagen")
                    resp.raise_for_status()
                    data = await resp.json(content_type=None)
                    if data.get("status") != "ok" or "session" not in data:
                        raise HomeWizardLiteAuthError(
                            data.get("errorMessage", "Login fehlgeschlagen")
                        )
                    self._session_token = data["session"]
                    return self._session_token
            except aiohttp.ServerDisconnectedError:
                if attempt == 0:
                    _LOGGER.debug("Cloud disconnected abruptly during login; retrying once")
                    await asyncio.sleep(DISCONNECT_RETRY_DELAY)
                    continue
                raise

    async def async_login(self) -> str:
        """Session-Token bei der HomeWizard Cloud anfordern."""
        async with self._login_lock:
            return await self._perform_login()

    async def _ensure_token(self) -> str:
        if self._session_token:
            return self._session_token
        async with self._login_lock:
            if not self._session_token:
                return await self._perform_login()
            return self._session_token

    async def _refresh_token(self, failed_token: str) -> str:
        async with self._login_lock:
            if self._session_token and self._session_token != failed_token:
                return self._session_token
            return await self._perform_login()

    async def _send_request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        json_payload: dict[str, Any] | None = None,
    ) -> Any:
        """Send a single HTTP request with one retry on abrupt cloud disconnect."""
        request_fn = self._session.get if method == "GET" else self._session.post
        kwargs: dict[str, Any] = {"headers": headers, "timeout": REQUEST_TIMEOUT}
        if json_payload is not None:
            kwargs["json"] = json_payload
        if not self._verify_ssl:
            kwargs["ssl"] = False

        for attempt in range(2):
            try:
                async with request_fn(url, **kwargs) as resp:
                    if resp.status in (401, 403):
                        raise _HomeWizardLiteUnauthorizedError()
                    resp.raise_for_status()
                    if method == "GET":
                        return await resp.json(content_type=None)
                    return None
            except aiohttp.ServerDisconnectedError:
                if attempt == 0:
                    _LOGGER.debug("Cloud disconnected abruptly on %s %s; retrying once", method, url)
                    await asyncio.sleep(DISCONNECT_RETRY_DELAY)
                    continue
                raise

    async def _request_with_auth_retry(
        self,
        method: str,
        url: str,
        json_payload: dict[str, Any] | None = None,
    ) -> Any:
        """Execute an authenticated request, refreshing the token once on 401/403."""
        token = await self._ensure_token()
        headers = {"X-Session-Token": token, "Connection": "close"}
        if json_payload is not None:
            headers["Content-Type"] = "application/json"

        try:
            return await self._send_request(method, url, headers, json_payload)
        except _HomeWizardLiteUnauthorizedError as err:
            token = await self._refresh_token(token)
            headers["X-Session-Token"] = token
            try:
                return await self._send_request(method, url, headers, json_payload)
            except _HomeWizardLiteUnauthorizedError as retry_err:
                raise HomeWizardLiteAuthError(
                    "Authentifizierung nach Token-Refresh fehlgeschlagen"
                ) from retry_err

    async def async_get_plugs(self) -> list[dict]:
        """Alle Smartplugs und angelernten Geräte abrufen."""
        return await self._request_with_auth_retry("GET", PLUGS_URL)

    async def async_switch(self, plug_id: str, device_id: str, turn_on: bool) -> None:
        """Schaltbefehl an ein Gerät senden (pro Plug serialisiert)."""
        url = f"{PLUGS_URL}/{plug_id}/devices/{device_id}/action"
        payload = {"action": "On" if turn_on else "Off"}
        lock = self._plug_locks.setdefault(plug_id, asyncio.Lock())
        async with lock:
            await self._request_with_auth_retry("POST", url, json_payload=payload)
            if self.switch_delay > 0:
                await asyncio.sleep(self.switch_delay)
