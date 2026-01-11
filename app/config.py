import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass
class Settings:
    """Application configuration pulled from environment."""

    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8001"))
    cruise_speed_mps: float = float(os.getenv("CRUISE_SPEED_MPS", "15"))
    uav_port: int = int(os.getenv("UAV_PORT", "3000"))
    uav_bind_host: str = os.getenv("UAV_BIND_HOST", "0.0.0.0")
    # 默认航点相对高度（米）用于下发 MAVLink NAV_WAYPOINT
    waypoint_alt_m: float = float(os.getenv("WAYPOINT_ALT_M", "50"))
    # 调试用：可通过环境变量 DEBUG_UAV_LAT/DEBUG_UAV_LNG 启用；留空则不用
    debug_uav_lat: float | None = float(os.getenv("DEBUG_UAV_LAT", "32.114760"))
    debug_uav_lng: float | None = float(os.getenv("DEBUG_UAV_LNG", "118.959009"))


settings = Settings()
