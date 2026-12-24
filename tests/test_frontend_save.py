"""What the NSPanels page sends when the settings of one panel are saved."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from custom_components.nspanel_easy import schema
from custom_components.nspanel_easy.custom_roompages import PARTS

BUNDLE = Path(schema.__file__).parent / "frontend/nspanel-easy-panel.js"
ALL = list(PARTS)

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")


def _save(cases: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """The settings sent per case; None: every card made the panel's own with nothing set in the profile."""
    script = Path(__file__).with_name("frontend_save.js")
    run = subprocess.run(
        ["node", script, BUNDLE], input=json.dumps(cases), capture_output=True, text=True, check=False, timeout=60
    )
    assert run.returncode == 0, run.stderr
    results: list[dict[str, Any]] = json.loads(run.stdout)
    return results


def test_own_card_without_profile_settings_passes_the_schema() -> None:
    """The page sends the values the card shows, as the setting and not as the text of the form."""
    sent: dict[str, Any] = {}
    for settings in _save(None):
        assert schema.SETTINGS_SCHEMA(settings) == settings
        sent |= settings
    assert sent["custom_thermostat_relay"] == 0
    assert sent["custom_theme"] == "graphite"
    assert sent["chip_font"] == 7


@pytest.mark.parametrize("general", [[], ["energy"], ALL])
@pytest.mark.parametrize("profile", [None, [], ["room"]])
def test_roomcontrol_ticks_stay(general: list[str], profile: list[str] | None) -> None:
    """All parts ticked on a card that was the panel's own already, without this setting."""
    settings = {} if profile is None else {"custom_roomcontrol": profile}
    [sent] = _save(
        [
            {
                "general": general,
                "profile": settings,
                "overrides": {"custom_theme": "polder"},
                "change": {"custom_roomcontrol": [ALL]},
            }
        ]
    )
    if profile is None and general == ALL:
        assert sent.get("custom_roomcontrol") is None  # follows the general choice, which has them all
    else:
        assert sent == {"custom_roomcontrol": ALL}


def test_only_changes_of_own_cards_are_sent() -> None:
    [back, other] = _save(
        [
            {"overrides": {"custom_theme": "polder"}, "change": {"custom_roomcontrol": [["room"], []]}},
            {"overrides": {"custom_theme": "polder"}, "change": {"chip_font": ["8"]}},
        ]
    )
    assert not back.get("custom_roomcontrol")
    assert other == {}  # that card follows the profile
