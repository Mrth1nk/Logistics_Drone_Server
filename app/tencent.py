from __future__ import annotations

import math
import pathlib
import sys
from dataclasses import dataclass

from app.config import settings
from app.schemas import Location

# Allow running as script or module by ensuring project root is on sys.path.
ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@dataclass
class TencentMapError(Exception):
    message: str
    status_code: int | None = None


async def plan_route(
    start: Location, end: Location, altitude_m: float | None = None
) -> dict:
    """Always return a straight line between start and end."""
    distance = _haversine_m(start.lat, start.lng, end.lat, end.lng)
    cruise_speed = max(settings.cruise_speed_mps, 0.1)
    duration_s = int(distance / cruise_speed)
    alt = altitude_m if altitude_m is not None else settings.waypoint_alt_m
    return {
        "strategy": "direct",
        "distance_m": int(distance),
        "duration_s": duration_s,
        "polyline": [start, end],
        "altitude_m": alt,
        "steps": [
            {
                "instruction": "直线飞行",
                "road_name": "direct",
                "distance_m": int(distance),
                "duration_s": duration_s,
            }
        ],
        "source_policy": "direct",
    }


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two WGS84 points (meters)."""
    R = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c
