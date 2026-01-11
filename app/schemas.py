from typing import List, Literal, Optional

from pydantic import BaseModel, Field, ValidationInfo, field_validator


class Location(BaseModel):
    lat: float = Field(..., ge=-90, le=90, description="Latitude in WGS84")
    lng: float = Field(..., ge=-180, le=180, description="Longitude in WGS84")


class RouteRequest(BaseModel):
    # start 可为空；后端会用 UAV 当前位置替代
    start: Optional[Location] = Field(None, description="起点（若未提供则使用无人机当前位置）")
    end: Location
    # 已固定为直线飞行，保留字段但仅允许 direct，便于兼容前端传参
    preference: Literal["direct"] = Field("direct", description="直线飞行")
    altitude_m: float = Field(50, ge=0, description="航点相对高度（米）")

    @field_validator("end")
    @classmethod
    def start_and_end_not_same(cls, end: Location, info: ValidationInfo) -> Location:
        # Access already-validated fields via info.data in pydantic v2
        start = info.data.get("start") if info and info.data else None
        if start and start.lat == end.lat and start.lng == end.lng:
            raise ValueError("起点和终点不能相同")
        return end


class Step(BaseModel):
    instruction: Optional[str] = None
    road_name: Optional[str] = None
    distance_m: Optional[int] = None
    duration_s: Optional[int] = None


class RouteResponse(BaseModel):
    strategy: str
    distance_m: int
    duration_s: int
    polyline: List[Location]
    steps: List[Step]
    source_policy: str
    altitude_m: float
