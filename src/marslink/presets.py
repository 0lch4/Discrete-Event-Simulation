"""Gotowe warianty misji do demonstracji i testów."""

from des import hours, minutes
from marslink.mission import MB, MissionConfig

PRESETS: dict[str, tuple[str, MissionConfig]] = {
    "nominalny": ("typowa doba, 1% strat ramek", MissionConfig()),
    "szum": ("silne zakłócenia, 10% strat ramek", MissionConfig(loss=0.10)),
    "rozblysk": (
        "rozbłysk słoneczny: brak łączności z Ziemią od 6. do 9. godziny",
        MissionConfig(flares=((hours(6), hours(9)),)),
    ),
    "mala-pamiec": (
        "awaria pamięci: 60 MB w łaziku i 40 MB w orbiterze",
        MissionConfig(rover_memory=60 * MB, orbiter_memory=40 * MB),
    ),
    "stop-and-wait": ("okno nadawcze równe 1 paczce", MissionConfig(window=1)),
    "daleki-mars": (
        "Mars w największej odległości, 22 min",
        MissionConfig(earth_delay=minutes(22)),
    ),
}
