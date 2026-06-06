"""Async client for the local JUNG Smart Visu Server API."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from typing import Any
from urllib.parse import quote

from aiohttp import ClientError, ClientResponse, ClientSession

from .exceptions import (
    JungSvsApiError,
    JungSvsAuthError,
    JungSvsConnectionError,
    JungSvsError,
)
from .models import SvsFunction, merge_state_payload, normalize_functions

_LOGGER = logging.getLogger(__name__)

_NO_JSON = object()
_JSON_NULL = object()
_READ_RETRY_DELAYS = (0.5, 1.2, 2.5)
_WRITE_RETRY_DELAYS = (0.5, 1.2)
_WRITE_METHODS = {"DELETE", "PATCH", "POST", "PUT"}
_TRANSIENT_HTTP_STATUSES = {423, 429, 500, 502, 503, 504}
VENETIAN_TILT_MAX = 75
VENETIAN_TILT_NORMALIZE_DELAY = 0.8


class JungSvsClient:
    """Minimal client for the SV Server local REST/SSE API."""

    def __init__(
        self,
        session: ClientSession,
        host: str,
        username: str,
        password: str,
        *,
        port: int = 80,
        use_ssl: bool = False,
        request_timeout: int = 15,
        venetian_calibration_match: str = "",
        venetian_closed_svs_position: int = 96,
        venetian_ready_svs_position: int = 99,
        venetian_ready_delay: float = 2.0,
        venetian_normalize_delay: float = 3.0,
    ) -> None:
        """Initialize the client."""
        scheme = "https" if use_ssl else "http"
        self._base_url = f"{scheme}://{host}:{port}/rest/svs/v3"
        self._root_url = f"{scheme}://{host}:{port}/"
        self._session = session
        self._username = username
        self._password = password
        self._timeout = request_timeout
        self._xsrf_token: str | None = None
        self._auth_cookie: str | None = None
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._functions: dict[str, SvsFunction] = {}
        self._tilt_action_by_function: dict[str, str | None] = {}
        self._command_lock = asyncio.Lock()
        self._venetian_calibration_match = venetian_calibration_match.strip().lower()
        self._venetian_closed_svs_position = venetian_closed_svs_position
        self._venetian_ready_svs_position = venetian_ready_svs_position
        self._venetian_ready_delay = venetian_ready_delay
        self._venetian_normalize_delay = venetian_normalize_delay

    async def async_login(self) -> None:
        """Authenticate against the SV Server."""
        await self._ensure_xsrf_token()
        username = self._username
        password = self._password
        if not username:
            username = await self.async_get_autologin_username()
            password = ""
        if not username:
            return
        response = await self._request(
            "POST",
            "/users/login",
            params={"username": username, "password": password},
            authenticated=False,
        )
        if response is None:
            return
        self._store_tokens(response)

    async def async_get_autologin_username(self) -> str | None:
        """Return the SV Server autologin user label when access protection is off."""
        payload = await self._request("GET", "/users", authenticated=False)
        if not isinstance(payload, list):
            return None
        for user in payload:
            if not isinstance(user, dict):
                continue
            if user.get("isActive") and user.get("isAutologin"):
                return user.get("label") or user.get("name")
        return None

    async def async_refresh_token(self) -> bool:
        """Refresh the access token if the server exposed a refresh token."""
        if not self._refresh_token:
            return False
        response = await self._request(
            "GET",
            "/users/refresh",
            params={"refreshToken": self._refresh_token},
            authenticated=True,
        )
        if response is None:
            return False
        self._store_tokens(response)
        return True

    async def async_get_functions(self) -> dict[str, SvsFunction]:
        """Fetch and normalize all SV Server functions."""
        payload = await self._request("GET", "/functions", authenticated=True)
        self._functions = normalize_functions(payload)
        _LOGGER.debug("Discovered %s SV Server functions", len(self._functions))
        return self._functions

    async def async_get_history(self) -> dict[str, SvsFunction]:
        """Fetch state history snapshot if available."""
        payload = await self._request("GET", "/history", authenticated=True)
        if isinstance(payload, dict):
            self._functions = merge_state_payload(self._functions, payload)
        return self._functions

    async def async_turn_on(
        self, function_key: str, *, brightness: int | None = None
    ) -> None:
        """Turn on a function that represents a light."""
        function = self._functions.get(function_key)
        if brightness is not None:
            percent = max(1, min(100, round(brightness * 100 / 255)))
            await self.async_function_command(
                function_key,
                "brightness",
                api_state={"value": percent, "typeId": "ApiDimmerState"},
            )
            return
        if function is not None and "brightness" in function.states:
            await self.async_function_command(
                function_key,
                "brightness",
                api_state={"value": 100, "typeId": "ApiDimmerState"},
            )
            return
        await self.async_function_command(
            function_key,
            "switch",
            api_state={"value": True, "typeId": "ApiBooleanState"},
        )

    async def async_turn_off(self, function_key: str) -> None:
        """Turn off a function that represents a light."""
        function = self._functions.get(function_key)
        if function is not None and "brightness" in function.states:
            await self.async_function_command(
                function_key,
                "brightness",
                api_state={"value": 0, "typeId": "ApiDimmerState"},
            )
            return
        await self.async_function_command(
            function_key,
            "switch",
            api_state={"value": False, "typeId": "ApiBooleanState"},
        )

    async def async_function_command(
        self, function_key: str, command: str, *, api_state: Any = _JSON_NULL
    ) -> None:
        """Execute a function command.

        The SV Server frontend calls /functions/{name}/{state} and sends the
        raw Api*State JSON body, for example {"value": true,
        "typeId": "ApiBooleanState"}. Trigger commands use JSON null.
        """
        async with self._command_lock:
            await self._async_function_command_unlocked(
                function_key,
                command,
                api_state=api_state,
            )

    async def _async_function_command_unlocked(
        self, function_key: str, command: str, *, api_state: Any = _JSON_NULL
    ) -> None:
        """Execute a function command while the caller owns the command lock."""
        path = f"/functions/{quote(function_key, safe='')}/{quote(command, safe='')}"
        await self._request("PUT", path, json_data=api_state, authenticated=True)

    async def async_open_cover(self, function_key: str) -> None:
        """Open a cover function."""
        await self.async_function_command(function_key, "up")

    async def async_close_cover(self, function_key: str) -> None:
        """Close a cover function."""
        await self.async_function_command(function_key, "down")

    async def async_stop_cover(self, function_key: str) -> None:
        """Stop a cover function."""
        await self.async_function_command(function_key, "stop")

    async def async_set_cover_position(self, function_key: str, position: int) -> None:
        """Set a cover position using Home Assistant's 0-100 open scale."""
        sv_position = max(0, min(100, round(100 - position)))
        await self.async_function_command(
            function_key,
            "position",
            api_state={"value": sv_position, "typeId": "ApiRollershutterState"},
        )

    async def async_set_cover_tilt_position(
        self, function_key: str, tilt_position: int, *, venetian: bool = False
    ) -> None:
        """Set a venetian blind blade angle using Home Assistant's 0-100 scale."""
        async with self._command_lock:
            await self._async_set_cover_tilt_position_unlocked(
                function_key,
                tilt_position,
                venetian=venetian,
            )

    async def _async_set_cover_tilt_position_unlocked(
        self, function_key: str, tilt_position: int, *, venetian: bool = False
    ) -> None:
        """Set a venetian blind blade angle while the command lock is held."""
        sv_tilt = max(0, min(100, round(tilt_position)))
        function = self._functions.get(function_key)
        if venetian or (function is not None and function.is_venetian_like):
            normalize_from_zero = False
            if (
                function is not None
                and self.is_calibrated_venetian(function)
            ):
                current_tilt = self._cover_svs_tilt(function_key)
                if (
                    abs(current_tilt - sv_tilt) > 1
                    and self._cover_svs_position(function_key)
                    >= self._venetian_ready_svs_position
                ):
                    await self._async_function_command_unlocked(
                        function_key,
                        "position",
                        api_state={
                            "value": self._venetian_ready_svs_position,
                            "typeId": "ApiRollershutterState",
                        },
                    )
                    await asyncio.sleep(self._venetian_ready_delay)
                if sv_tilt == 25 and current_tilt > 1:
                    await self._async_function_command_unlocked(
                        function_key,
                        "bladeangle",
                        api_state={"value": 0, "typeId": "ApiDimmerState"},
                    )
                    await asyncio.sleep(self._venetian_normalize_delay)
                elif sv_tilt == 75 and current_tilt < 99:
                    await self._async_function_command_unlocked(
                        function_key,
                        "bladeangle",
                        api_state={"value": 100, "typeId": "ApiDimmerState"},
                    )
                    await asyncio.sleep(self._venetian_normalize_delay)
                await self._async_function_command_unlocked(
                    function_key,
                    "bladeangle",
                    api_state={"value": sv_tilt, "typeId": "ApiDimmerState"},
                )
                return
            else:
                sv_tilt = min(sv_tilt, VENETIAN_TILT_MAX)
            if await self._async_execute_cover_tilt_action(
                function_key,
                sv_tilt,
                normalize_from_zero=normalize_from_zero,
            ):
                return

        await self._async_function_command_unlocked(
            function_key,
            "bladeangle",
            api_state={"value": sv_tilt, "typeId": "ApiDimmerState"},
        )

    async def _async_execute_cover_tilt_action(
        self,
        function_key: str,
        tilt_position: int,
        *,
        normalize_from_zero: bool = False,
    ) -> bool:
        """Execute blade angle via an SV Server action step when available."""
        action_key = await self._async_find_cover_tilt_action(function_key)
        if action_key is None:
            return False

        path = (
            f"/config/actions/execute/{quote(action_key, safe='')}/function/"
            f"{quote(function_key, safe='')}/bladeangle"
        )
        if normalize_from_zero:
            await self._request(
                "PUT",
                path,
                json_data={"value": 0, "typeId": "ApiDimmerState"},
                authenticated=True,
            )
            await asyncio.sleep(VENETIAN_TILT_NORMALIZE_DELAY)
        await self._request(
            "PUT",
            path,
            json_data={"value": tilt_position, "typeId": "ApiDimmerState"},
            authenticated=True,
        )
        return True

    def _cover_svs_position(self, function_key: str) -> float:
        """Return raw SV cover position, where 100 is closed."""
        function = self._functions.get(function_key)
        if function is None:
            return 0
        value = function.states.get("position")
        if isinstance(value, dict):
            value = value.get("value")
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0

    def is_calibrated_venetian(self, function: SvsFunction) -> bool:
        """Return whether a venetian function should use fixed-stop calibration."""
        if not self._venetian_calibration_match:
            return False
        return (
            function.is_venetian_like
            and self._venetian_calibration_match in function.name.lower()
        )

    def cover_position(self, function: SvsFunction) -> int | None:
        """Return Home Assistant cover position for a function."""
        if self.is_calibrated_venetian(function):
            value = function.state_value("position")
            if value is None:
                return None
            try:
                sv_position = float(value)
            except (TypeError, ValueError):
                return None
            if sv_position >= self._venetian_closed_svs_position:
                return 0
            return max(0, min(100, round(100 - sv_position)))
        return function.cover_position

    def _cover_svs_tilt(self, function_key: str) -> float:
        """Return raw SV blade angle."""
        function = self._functions.get(function_key)
        if function is None:
            return 0
        value = function.states.get("bladeangle")
        if isinstance(value, dict):
            value = value.get("value")
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0

    async def _async_find_cover_tilt_action(self, function_key: str) -> str | None:
        """Find an action that can execute bladeangle for this cover."""
        if function_key in self._tilt_action_by_function:
            return self._tilt_action_by_function[function_key]

        details = await self._request(
            "GET",
            f"/config/functions/details/{quote(function_key, safe='')}",
            authenticated=True,
        )
        fallback_action_key: str | None = None
        for action_key in _action_keys_from_function_details(details):
            action = await self._request(
                "GET",
                f"/config/actions/details/{quote(action_key, safe='')}",
                authenticated=True,
            )
            value = _action_function_state_value(action, function_key, "bladeangle")
            if value is None:
                continue
            if fallback_action_key is None:
                fallback_action_key = action_key
            if 0 < value < 100:
                self._tilt_action_by_function[function_key] = action_key
                return action_key

        self._tilt_action_by_function[function_key] = fallback_action_key
        return fallback_action_key

    async def listen_events(
        self, callback: Callable[[dict[str, SvsFunction]], None]
    ) -> AsyncIterator[None]:
        """Listen for SSE events and push merged state to callback."""
        await self._ensure_authenticated()
        headers = self._headers(authenticated=True)
        url = f"{self._base_url}/events/"
        try:
            async with self._session.get(
                url, headers=headers, timeout=None
            ) as response:
                if response.status == 401 and await self.async_refresh_token():
                    return
                response.raise_for_status()
                async for raw_line in response.content:
                    line = raw_line.decode("utf-8", errors="ignore").strip()
                    if not line.startswith("data:"):
                        continue
                    text = line[5:].strip()
                    if not text:
                        continue
                    try:
                        payload = json.loads(text)
                    except ValueError:
                        _LOGGER.debug("Ignoring non-JSON SVS event: %s", text)
                        continue
                    self._functions = merge_state_payload(self._functions, payload)
                    callback(self._functions)
                    yield None
        except (asyncio.CancelledError, GeneratorExit):
            raise
        except (ClientError, TimeoutError, OSError) as err:
            raise JungSvsConnectionError(str(err)) from err

    async def _ensure_authenticated(self) -> None:
        if self._xsrf_token is None:
            await self.async_login()

    async def _ensure_xsrf_token(self) -> None:
        try:
            async with self._session.get(
                self._root_url,
                timeout=self._timeout,
            ) as response:
                response.raise_for_status()
        except (ClientError, TimeoutError, OSError) as err:
            raise JungSvsConnectionError(str(err)) from err

        cookie = self._session.cookie_jar.filter_cookies(self._root_url).get(
            "XSRF-TOKEN"
        )
        self._xsrf_token = cookie.value if cookie is not None else None

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_data: Any = _NO_JSON,
        authenticated: bool,
        retry: bool = True,
    ) -> Any:
        await self._ensure_xsrf_token_if_needed()
        if authenticated and self._auth_cookie is None and self._access_token is None:
            await self.async_login()
        url = f"{self._base_url}{path}"
        retry_delays = _retry_delays(method, authenticated) if retry else ()
        attempt = 0
        auth_retried = False

        while True:
            try:
                headers = self._headers(authenticated=authenticated)
                request_kwargs: dict[str, Any] = {
                    "params": params,
                    "headers": headers,
                    "timeout": self._timeout,
                }
                if json_data is _JSON_NULL:
                    request_kwargs["data"] = "null"
                    headers["Content-Type"] = "application/json"
                elif json_data is not _NO_JSON:
                    request_kwargs["json"] = json_data

                async with self._session.request(
                    method,
                    url,
                    **request_kwargs,
                ) as response:
                    if response.status == 401 and authenticated and not auth_retried:
                        auth_retried = True
                        refreshed = False
                        if path != "/users/refresh":
                            refreshed = await self.async_refresh_token()
                        if refreshed or await self._async_relogin():
                            continue
                        raise JungSvsAuthError("Authentication expired")
                    if response.status >= 400:
                        error_text = await response.text()
                        if (
                            authenticated
                            and not auth_retried
                            and self._looks_like_expired_session(
                                response.status,
                                error_text,
                            )
                        ):
                            auth_retried = True
                            if await self._async_relogin():
                                continue
                        if _is_transient_response(response.status) and attempt < len(
                            retry_delays
                        ):
                            await self._async_wait_before_retry(
                                method,
                                path,
                                response.status,
                                retry_delays[attempt],
                                error_text,
                            )
                            attempt += 1
                            continue
                        if response.status in {401, 403, 404}:
                            raise JungSvsAuthError(
                                "SV Server rejected the request with HTTP "
                                f"{response.status}"
                            )
                        raise JungSvsApiError(
                            _format_response_error(response.status, error_text)
                        )
                    if response.status == 204:
                        return None
                    self._store_response_cookies(response)
                    text = await response.text()
            except (JungSvsAuthError, JungSvsApiError):
                raise
            except (ClientError, TimeoutError, OSError) as err:
                if attempt < len(retry_delays):
                    await self._async_wait_before_retry(
                        method,
                        path,
                        None,
                        retry_delays[attempt],
                        str(err),
                    )
                    attempt += 1
                    continue
                raise JungSvsConnectionError(str(err)) from err

            if not text:
                return None
            try:
                parsed = json.loads(text)
            except ValueError:
                return text
            if isinstance(parsed, str):
                try:
                    return json.loads(parsed)
                except ValueError:
                    return parsed
            return parsed

    async def _async_wait_before_retry(
        self,
        method: str,
        path: str,
        status: int | None,
        delay: float,
        detail: str,
    ) -> None:
        """Wait before retrying a transient SV Server failure."""
        status_text = f"HTTP {status}" if status is not None else "connection error"
        _LOGGER.debug(
            "Transient SV Server failure on %s %s (%s): %s. Retrying in %.1fs",
            method,
            path,
            status_text,
            detail[:200],
            delay,
        )
        await asyncio.sleep(delay)

    async def _ensure_xsrf_token_if_needed(self) -> None:
        if self._xsrf_token is None:
            await self._ensure_xsrf_token()

    def _headers(self, *, authenticated: bool) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self._xsrf_token:
            headers["X-XSRF-TOKEN"] = self._xsrf_token
        if authenticated and self._auth_cookie:
            headers["Cookie"] = f"svs-auth-token={self._auth_cookie}"
        if authenticated and self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"
        return headers

    def _store_tokens(self, payload: Any) -> None:
        if not isinstance(payload, dict):
            return
        self._access_token = _first_token(
            payload,
            ("token", "accessToken", "access_token"),
        )
        self._refresh_token = _first_token(payload, ("refreshToken", "refresh_token"))

    def _store_response_cookies(self, response: ClientResponse) -> None:
        """Persist auth cookies explicitly.

        Home Assistant's shared aiohttp session may reject cookies from bare IP
        addresses, while the SV Server uses an HttpOnly cookie for the active
        user session. Keeping the auth cookie ourselves makes subsequent API
        calls carry the same session as the JUNG web app.
        """
        auth_cookie = response.cookies.get("svs-auth-token")
        if auth_cookie is not None and auth_cookie.value:
            self._auth_cookie = auth_cookie.value
        xsrf_cookie = response.cookies.get("XSRF-TOKEN")
        if xsrf_cookie is not None and xsrf_cookie.value:
            self._xsrf_token = xsrf_cookie.value

    async def _async_relogin(self) -> bool:
        self._auth_cookie = None
        self._access_token = None
        try:
            await self.async_login()
        except JungSvsError:
            return False
        return self._auth_cookie is not None or self._access_token is not None

    @staticmethod
    def _looks_like_expired_session(status: int, text: str) -> bool:
        if status in {401, 403}:
            return True
        return status == 500 and "executingUser" in text


async def _response_error(response: ClientResponse) -> str:
    text = await response.text()
    return _format_response_error(response.status, text)


def _format_response_error(status: int, text: str) -> str:
    return f"SV Server API error HTTP {status}: {text[:500]}"


def _is_transient_response(status: int) -> bool:
    return status in _TRANSIENT_HTTP_STATUSES


def _retry_delays(method: str, authenticated: bool) -> tuple[float, ...]:
    if not authenticated:
        return ()
    if method.upper() in _WRITE_METHODS:
        return _WRITE_RETRY_DELAYS
    return _READ_RETRY_DELAYS


def _first_token(payload: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    user = payload.get("user")
    if isinstance(user, dict):
        return _first_token(user, keys)
    return None


def _action_keys_from_function_details(payload: Any) -> list[str]:
    if not isinstance(payload, dict):
        return []
    member_of = (
        payload.get("states", {})
        .get("compMemberOf", {})
        .get("value", [])
    )
    if not isinstance(member_of, list):
        return []
    return [
        str(item)
        for item in member_of
        if isinstance(item, str) and item.startswith("knxcom_action_")
    ]


def _action_function_state_value(
    payload: Any, function_key: str, state: str
) -> float | None:
    if not isinstance(payload, dict):
        return None
    executions = payload.get("states", {}).get("executions", {}).get("value", [])
    if not isinstance(executions, list):
        return None
    for execution in executions:
        if not isinstance(execution, dict):
            continue
        entries = execution.get("entries", [])
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            if entry.get("name") == function_key and entry.get("state") == state:
                value = entry.get("value")
                if isinstance(value, dict):
                    value = value.get("value")
                try:
                    return float(value)
                except (TypeError, ValueError):
                    return 0
    return None
