"""Seed dictionary of supported cities.

MVP shortcut: rather than wiring Google Places at this stage, drivers
pick a city from a fixed list and the backend supplies the lat/lng so
the PostGIS columns on ``trips`` are always populated.

Replace this module with a Places-backed geocoder when the autocomplete
UX lands; the public surface (``CITIES`` dict, ``lookup``, ``names``)
should stay stable so callers don't have to change.

Coordinates are approximate city centres (WGS84, lng/lat to match GeoJSON
ordering used by PostGIS WKT).
"""
from __future__ import annotations

from typing import NamedTuple


class CityCoord(NamedTuple):
    lat: float
    lng: float


# Seeded around the Bhubaneswar <-> Berhampur corridor in Odisha (matches
# the example in the original product plan).
CITIES: dict[str, CityCoord] = {
    "Bhubaneswar": CityCoord(20.2961, 85.8245),
    "Berhampur": CityCoord(19.3149, 84.7941),
    "Cuttack": CityCoord(20.4625, 85.8830),
    "Puri": CityCoord(19.8135, 85.8312),
    "Rourkela": CityCoord(22.2604, 84.8536),
    "Sambalpur": CityCoord(21.4669, 83.9756),
    "Balasore": CityCoord(21.4942, 86.9335),
    "Angul": CityCoord(20.8409, 85.1014),
    "Jeypore": CityCoord(18.8556, 82.5717),
    "Koraput": CityCoord(18.8137, 82.7090),
}


def lookup(name: str) -> CityCoord | None:
    """Case-insensitive lookup. Returns ``None`` for unknown cities."""
    if not name:
        return None
    name = name.strip()
    for canonical, coord in CITIES.items():
        if canonical.lower() == name.lower():
            return coord
    return None


def names() -> list[str]:
    return list(CITIES.keys())


def is_supported(name: str) -> bool:
    return lookup(name) is not None
