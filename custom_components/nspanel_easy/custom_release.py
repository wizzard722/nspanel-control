"""The display file (TFT) of the custom firmware, served by Home Assistant (firmware ADR 0019, 0037).

Panels download their TFT from Home Assistant instead of GitHub: faster over the local network, and a panel needs
no internet. The integration fetches the TFT of the pinned firmware release from GitHub once, keeps it under
``.storage``, and serves it without login (a panel cannot log in; the file is public anyway).
"""

from __future__ import annotations

import logging
import re
import time
from http import HTTPStatus
from pathlib import Path

from aiohttp import ClientError, ClientTimeout, web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .versions import parse_firmware_version

_LOGGER = logging.getLogger(__name__)

# The firmware release the integration pins: a tag such as "v0.11.0", or "main" before the first release.
CUSTOM_REF = "v0.13.19"
SOURCE_URL = "https://raw.githubusercontent.com/wizzard722/nspanel-custom-firmware/{ref}/hmi/nspanel_custom.tft"
VIEW_URL = "/api/nspanel_easy/custom/{ref}/nspanel_custom.tft"
REF_RE = re.compile(r"^(main|v\d+\.\d+\.\d+)$")
MAIN_MAX_AGE_S = 3600  # "main" moves; a tag never does
DOWNLOAD_TIMEOUT_S = 300


def tft_path(hass: HomeAssistant, ref: str) -> Path:
    return Path(hass.config.path(".storage", "nspanel_easy_tft", f"{ref}.tft"))


def _fresh(path: Path, ref: str) -> bool:
    if not path.is_file() or path.stat().st_size == 0:
        return False
    return ref != "main" or time.time() - path.stat().st_mtime < MAIN_MAX_AGE_S


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_bytes(data)
    partial.replace(path)


async def async_fetch(hass: HomeAssistant, ref: str) -> Path | None:
    """The TFT of a release on disk, downloaded when missing (or older than an hour for main)."""
    if not REF_RE.match(ref):
        return None
    path = tft_path(hass, ref)
    if await hass.async_add_executor_job(_fresh, path, ref):
        return path
    session = async_get_clientsession(hass)
    try:
        async with session.get(SOURCE_URL.format(ref=ref), timeout=ClientTimeout(total=DOWNLOAD_TIMEOUT_S)) as response:
            response.raise_for_status()
            data = await response.read()
    except (ClientError, TimeoutError) as err:
        _LOGGER.warning("Custom firmware TFT %s could not be downloaded: %s", ref, err)
        return path if await hass.async_add_executor_job(path.is_file) else None
    await hass.async_add_executor_job(_write, path, data)
    return path


def fits(sw_version: str | None, ref: str = CUSTOM_REF) -> bool:
    """Whether the display file is of the panel's firmware version (they share one number, firmware ADR 0037).

    With another version the display can stay dark: firmware before 0.11.0 talks at 115200 baud, newer files at 921600.
    """
    # A tag always parses, so an unknown firmware version (None) never equals it.
    return ref == "main" or parse_firmware_version(sw_version) == parse_firmware_version(ref.lstrip("v"))


def tft_url(hass: HomeAssistant, ref: str = CUSTOM_REF) -> str | None:
    """The URL a panel downloads the TFT from: Home Assistant's own address on the local network."""
    try:
        base = get_url(hass, allow_external=False, allow_cloud=False)
    except NoURLAvailableError:
        return None
    return base + VIEW_URL.format(ref=ref)


class CustomTftView(HomeAssistantView):
    """Serves the TFT to the panels."""

    url = VIEW_URL
    name = "api:nspanel_easy:custom_tft"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, ref: str) -> web.StreamResponse:
        path = await async_fetch(self.hass, ref)
        if path is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        return web.FileResponse(path, headers={"Content-Type": "application/octet-stream"})


def async_setup_release(hass: HomeAssistant) -> None:
    hass.http.register_view(CustomTftView(hass))
