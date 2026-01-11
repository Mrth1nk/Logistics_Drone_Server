import pathlib
import sys
import logging
from typing import Optional

# Ensure project root is importable BEFORE app.* imports (so `python app/main.py` works)
ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.schemas import RouteRequest, RouteResponse, Location
from app.tencent import TencentMapError, plan_route
from app.tcp_server import tcp_hub

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")

# FastAPI service: exposes HTTP endpoints for health, getting UAV position, and sending a straight-line route as a mission.
app = FastAPI(title="Logistics Drone Routing", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/uav/position")
async def uav_position():
    """Return last UAV position parsed from TCP client JSON."""
    pos = tcp_hub.get_last_position()
    valid = bool(pos and pos.get("lat") and pos.get("lng"))
    message = None
    if not valid:
        message = "无人机位置未知，可能在室内或未连接"
    return {"position": pos, "valid": valid, "message": message}


@app.on_event("startup")
async def start_tcp_hub():
    try:
        await tcp_hub.start()
    except Exception as exc:
        logger.error("Failed to start TCP hub: %s", exc)


@app.on_event("shutdown")
async def stop_tcp_hub():
    try:
        await tcp_hub.stop()
    except Exception as exc:
        logger.error("Failed to stop TCP hub: %s", exc)


@app.get("/route")
async def create_route_get(
    start_lat: float = Query(..., alias="start_lat"),
    start_lng: float = Query(..., alias="start_lng"),
    end_lat: float = Query(..., alias="end_lat"),
    end_lng: float = Query(..., alias="end_lng"),
    altitude_m: Optional[float] = Query(50),
):
    """Convenient GET for browser/curl testing (direct line)."""
    payload = RouteRequest(
        start={"lat": start_lat, "lng": start_lng},
        end={"lat": end_lat, "lng": end_lng},
        altitude_m=altitude_m or 50,
    )
    try:
        result = await plan_route(payload.start, payload.end, payload.altitude_m)
    except TencentMapError as exc:
        logger.error("Route planning failed: %s", exc.message)
        raise HTTPException(status_code=502, detail=exc.message)
    return result


@app.post("/route", response_model=RouteResponse)
async def create_route(payload: RouteRequest):
    # Override start with latest UAV position (no debug fallback by default)
    pos = tcp_hub.get_last_position()
    if not pos or not pos.get("lat") or not pos.get("lng"):
        # 调试：如需使用固定调试坐标，请去掉下一行注释
        # pos = {"lat": settings.debug_uav_lat, "lng": settings.debug_uav_lng, "alt": 0.0} if settings.debug_uav_lat and settings.debug_uav_lng else None
        if not pos:
            raise HTTPException(status_code=400, detail="无人机位置未知或处于室内，无法规划路径")
    start_override = {"lat": pos["lat"], "lng": pos["lng"], "alt": pos.get("alt", 0.0)}

    try:
        start_loc = start_override if isinstance(start_override, Location) else Location(**start_override)
        end_loc = payload.end if isinstance(payload.end, Location) else Location(**payload.end)
        result = await plan_route(start_loc, end_loc, payload.altitude_m)
        # embed home info for downstream JSON push
        result["home_lat"] = start_loc.lat
        result["home_lng"] = start_loc.lng
        result["home_alt"] = start_override.get("alt", 50.0)
    except TencentMapError as exc:
        logger.error("Route planning failed: %s", exc.message)
        raise HTTPException(status_code=502, detail=exc.message)
    # Attempt to forward as mission to connected UAV clients
    try:
        from app.link import push_route_to_uav

        await push_route_to_uav(result)
    except Exception as exc:
        logger.error("Forwarding route to UAV failed: %s", exc)
    return result


def run():
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
    )


if __name__ == "__main__":
    run()
