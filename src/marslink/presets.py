"""Ready-made mission presets for demos and tests."""

from des import hours, minutes
from marslink.mission import MB, MissionConfig

PRESETS: dict[str, tuple[str, MissionConfig]] = {
    "nominal": ("a typical day, 1% frame loss", MissionConfig()),
    "noise": ("heavy interference, 10% frame loss", MissionConfig(loss=0.10)),
    "solar-flare": (
        "solar flare: no contact with Earth from hour 6 to hour 9",
        MissionConfig(flares=((hours(6), hours(9)),)),
    ),
    "small-memory": (
        "memory failure: 60 MB in the rover and 40 MB in the orbiter",
        MissionConfig(rover_memory=60 * MB, orbiter_memory=40 * MB),
    ),
    "stop-and-wait": ("a send window of 1 bundle", MissionConfig(window=1)),
    "far-mars": (
        "Mars at its greatest distance, 22 min",
        MissionConfig(earth_delay=minutes(22)),
    ),
}
