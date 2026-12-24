"""The screen of the NSPanels page for the custom firmware: what taps on places make of the settings (ADR 0045)."""

import shutil
import subprocess
from pathlib import Path

import pytest

from custom_components.nspanel_easy import schema

BUNDLE = Path(schema.__file__).parent / "frontend/nspanel-easy-panel.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_screen() -> None:
    script = Path(__file__).with_name("frontend_screen.js")
    run = subprocess.run(["node", script, BUNDLE], capture_output=True, text=True, check=False, timeout=60)
    assert run.returncode == 0, run.stderr


def test_empty_places_are_kept() -> None:
    pages = [{"label": "", "buttons": [{}, {"entity": "light.a"}]}]
    assert schema.SETTINGS_SCHEMA({"button_pages": pages}) == {"button_pages": pages}
    with pytest.raises(schema.vol.Invalid):
        schema.SETTINGS_SCHEMA({"button_pages": [{"buttons": [{"name": "no entity"}]}]})
