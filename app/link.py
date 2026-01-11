import logging
from typing import List, Dict, Any

from app.schemas import Location
from app.tcp_server import tcp_hub

logger = logging.getLogger("app.link")


async def push_route_to_uav(route: Dict[str, Any]):
    """
    将前端传来的终点经纬度、高度打包为 JSON（包含 home_wp + user_wp）发送给机载电脑。
    机载端使用 MAVLink2 握手写入航点（参考提供的客户端逻辑）。
    """
    polyline: List[Location] = [
        Location(**p) if isinstance(p, dict) else p
        for p in (route.get("polyline") or [])
    ]
    if not polyline:
        logger.warning("No waypoint to send")
        return
    wp = polyline[-1]
    altitude = route.get("altitude_m", 50.0)

    home = {
        "lat": route.get("home_lat", wp.lat),
        "lng": route.get("home_lng", wp.lng),
        "alt": route.get("home_alt", 50.0),
    }
    payload = {
        "type": "mission",
        "home_wp": home,
        "user_wp": {"lat": wp.lat, "lng": wp.lng, "alt": altitude},
    }

    try:
        import json

        data = (json.dumps(payload) + "\n").encode("utf-8")
        await tcp_hub.send_raw(data)
        logger.info("Sent mission JSON to UAV client: %s", payload)
    except Exception as exc:
        logger.error("Failed to send waypoint to UAV: %s", exc)
