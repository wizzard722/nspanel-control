"""Which profiles without a panel can go (ADR 0052)."""

from typing import Any

from custom_components.nspanel_easy.unused_profiles import free_name, unused


def _profile(name: str, date: str = "%d", inputs: str | None = None, **extra: Any) -> dict[str, Any]:
    profile = {"name": name, "settings": {"date_format": date}, **extra}
    if inputs:
        profile["blueprint"] = {"automations": {"a1": {"name": name, "inputs": {"x": inputs}}}}
    return profile


def test_unused() -> None:
    profiles = {
        "old": _profile("NSPanel: Keuken", inputs="1"),
        "edited": _profile("NSPanel: Keuken", "%m", inputs="1"),
        "new": _profile("NSPanel: Keuken", inputs="1"),
        "inputs": _profile("NSPanel: Keuken", inputs="2"),
        "used": _profile("NSPanel Keuken"),
        "plain": _profile("Other"),
        "room": _profile("Zolder", areas=["zolder"]),
    }
    found = {p["profile_id"]: p for p in unused(profiles, {"used"})}
    assert "used" not in found
    assert found["plain"]["same_as"] == "used"
    assert found["old"]["same_as"] == "new"  # of equal ones the newest stays
    # The same settings as the used one, but these are the only ones with their blueprint inputs
    for pid in ("new", "inputs"):
        assert (found[pid]["same_as"], found[pid]["like"], found[pid]["differs"]) == (None, "used", [])
    assert (found["edited"]["same_as"], found["edited"]["differs"]) == (None, ["date_format"])
    assert (found["room"]["same_as"], found["room"]["like"], found["room"]["areas"]) == (None, None, ["zolder"])


def test_what_stays_is_never_ticked_itself() -> None:
    profiles = {str(n): _profile("Same") for n in range(4)}
    found = unused(profiles, set())
    going = {p["profile_id"] for p in found if p["same_as"]}
    assert going == {"0", "1", "2"}
    assert {p["same_as"] for p in found if p["same_as"]} == {"3"}


def test_free_name() -> None:
    profiles = {"a": _profile("Keuken"), "b": _profile("Keuken (2)"), "c": _profile("x" * 64)}
    assert free_name(profiles, "Hal") == "Hal"
    assert free_name(profiles, "Keuken") == "Keuken (3)"
    assert free_name(profiles, "x" * 64) == "x" * 60 + " (2)"
