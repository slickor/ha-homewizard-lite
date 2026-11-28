import asyncio
import base64
import hashlib
import logging

import aiohttp

from .const import LOGIN_URL, PLUGS_URL

_LOGGER = logging.getLogger(__name__)
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=15)


class HomeWizardLiteAuthError(Exception):
    """Fehler bei der Anmeldung."""


class HomeWizardLiteApi:
    """Asynchroner Client für die HomeWizard Lite Cloud API."""

    def __init__(self, session: aiohttp.ClientSession, username: str, password: str) -> None:
        self._session = session
        self._username = username
        self._password_hash = hashlib.sha1(password.encode("utf-8")).hexdigest()
        self._session_token: str | None = None
        self._login_lock = asyncio.Lock()

    def _basic_auth_header(self) -> str:
        credentials = f"{self._username}:{self._password_hash}".encode("utf-8")
        return f"Basic {base64.b64encode(credentials).decode('ascii')}"

    async def _perform_login(self) -> str:
        headers = {
            "Authorization": self._basic_auth_header(),
            "Connection": "close",
        }

        async with self._session.get(
            LOGIN_URL, headers=headers, timeout=REQUEST_TIMEOUT
        ) as resp:
            if resp.status in (401, 403):
                raise HomeWizardLiteAuthError("Login fehlgeschlagen")
            resp.raise_for_status()
            data = await resp.json(content_type=None)
            if data.get("status") != "ok" or "session" not in data:
                raise HomeWizardLiteAuthError(data.get("errorMessage", "Login fehlgeschlagen"))
            self._session_token = data["session"]
            return self._session_token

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

    async def async_get_plugs(self) -> list[dict]:
        """Alle Smartplugs und angelernten Geräte abrufen."""
        token = await self._ensure_token()
        headers = {"X-Session-Token": token, "Connection": "close"}

        async with self._session.get(
            PLUGS_URL, headers=headers, timeout=REQUEST_TIMEOUT
        ) as resp:
            if resp.status in (401, 403):
                token = await self._refresh_token(token)
                headers["X-Session-Token"] = token
                async with self._session.get(
                    PLUGS_URL, headers=headers, timeout=REQUEST_TIMEOUT
                ) as retry_resp:
                    retry_resp.raise_for_status()
                    return await retry_resp.json(content_type=None)
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def async_switch(self, plug_id: str, device_id: str, turn_on: bool) -> None:
        """Schaltbefehl an ein Gerät senden."""
        token = await self._ensure_token()
        url = f"{PLUGS_URL}/{plug_id}/devices/{device_id}/action"
        payload = {"action": "On" if turn_on else "Off"}
        headers = {
            "X-Session-Token": token,
            "Content-Type": "application/json",
            "Connection": "close",
        }

        async with self._session.post(
            url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT
        ) as resp:
            if resp.status in (401, 403):
                token = await self._refresh_token(token)
                headers["X-Session-Token"] = token
                async with self._session.post(
                    url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT
                ) as retry_resp:
                    retry_resp.raise_for_status()
                    return
            resp.raise_for_status()
