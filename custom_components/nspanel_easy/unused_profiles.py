"""Profiles no panel uses, and profiles of an automation that was taken over before (ADR 0052). Pure functions."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .settings import merge_settings

Profiles = Mapping[str, Mapping[str, Any]]


def _automations(profile: Mapping[str, Any]) -> dict[str, Any]:
    return (profile.get("blueprint") or {}).get("automations") or {}


def _word(name: str) -> str:
    """ "NSPanel: Keuken" and "NSPanel Keuken" are the same name."""
    return "".join(c for c in name.casefold() if c.isalnum())


def taken_as(profiles: Profiles, automation_id: str) -> str | None:
    """The name of the profile that holds this automation's settings, if it was taken over before."""
    return next((p["name"] for p in profiles.values() if automation_id in _automations(p)), None)


def same_import(profiles: Profiles, group: list[dict[str, Any]]) -> str | None:
    """The profile an earlier take-over made of these automations, when nothing changed since."""
    for profile_id, profile in profiles.items():
        kept = _automations(profile)
        if profile["settings"] == group[0]["settings"] and all(
            a["automation_id"] in kept and kept[a["automation_id"]]["inputs"] == a["inputs"] for a in group
        ):
            return profile_id
    return None


def free_name(profiles: Profiles, name: str) -> str:
    """The name, with a number when another profile has it: two equal names can't be told apart in a list."""
    names = {p["name"] for p in profiles.values()}
    result, n = name, 1
    while result in names:
        n += 1
        result = f"{name[: 64 - len(f' ({n})')]} ({n})"
    return result


def unused(profiles: Profiles, used: Iterable[str]) -> list[dict[str, Any]]:
    """Every profile without a panel, and what is lost with it.

    "same_as" is a profile that stays and has all of it, so this one can go. Otherwise "like" is one with the same name
    and "differs" the settings in which the two differ; empty when only the kept blueprint inputs differ.
    """
    in_use = set(used)
    settings = {pid: merge_settings(p["settings"], {}) for pid, p in profiles.items()}
    # What stays first: used by a panel, then linked to a room, then the newest
    order = sorted(
        reversed(list(profiles)), key=lambda pid: (pid in in_use, bool(profiles[pid].get("areas"))), reverse=True
    )
    kept: list[str] = []
    result = []
    for pid in order:
        profile = profiles[pid]
        if pid in in_use:
            kept.append(pid)
            continue
        areas = list(profile.get("areas") or [])
        inputs = _automations(profile)
        same_as = None
        if not areas:
            same_as = next(
                (
                    k
                    for k in kept
                    if settings[k] == settings[pid] and inputs.items() <= _automations(profiles[k]).items()
                ),
                None,
            )
        like = None
        if same_as is None:
            like = next((k for k in kept if _word(profiles[k]["name"]) == _word(profile["name"])), None)
            kept.append(pid)
        result.append(
            {
                "profile_id": pid,
                "name": profile["name"],
                "areas": areas,
                "same_as": same_as,
                "like": like,
                "differs": sorted(
                    key
                    for key in {*settings[pid], *settings[like]}
                    if settings[pid].get(key) != settings[like].get(key)
                )
                if like
                else [],
            }
        )
    return sorted(result, key=lambda p: str(p["name"]).casefold())
