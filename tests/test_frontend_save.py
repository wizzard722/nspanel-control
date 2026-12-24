"""What the NSPanels page sends when a card becomes a panel's own setting."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from custom_components.nspanel_easy import schema

BUNDLE = Path(schema.__file__).parent / "frontend/nspanel-easy-panel.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_own_card_without_profile_settings_passes_the_schema() -> None:
    """The page stores the values the card shows, as the setting and not as the text of the form."""
    script = Path(__file__).with_name("frontend_save.js")
    run = subprocess.run(["node", script, BUNDLE], capture_output=True, text=True, check=True, timeout=60)
    cards = json.loads(run.stdout)
    assert {"custom", "home_display", "display", "system"} <= set(cards)
    for card, settings in cards.items():
        assert schema.SETTINGS_SCHEMA(settings) == settings, card
    assert cards["custom"]["custom_thermostat_relay"] == 0
    assert cards["custom"]["custom_theme"] == "graphite"
