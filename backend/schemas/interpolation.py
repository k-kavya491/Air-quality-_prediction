from typing import List, Optional
from pydantic import BaseModel


class StationPoint(BaseModel):
    station_id: str
    station_name: str
    latitude: float
    longitude: float
    distance_km: float
    value: float
    source: str


class MethodResult(BaseModel):
    method: str
    estimated_value: Optional[float] = None
    variance: Optional[float] = None        # Kriging only
    stations_used: int
    nearest_station_km: Optional[float] = None
    is_covered: bool
    warning: Optional[str] = None


class InterpolatedAQIResponse(BaseModel):
    latitude: float
    longitude: float
    method: str
    estimated_aqi: Optional[float] = None
    aqi_category: Optional[str] = None
    variance: Optional[float] = None
    stations_used: int
    nearest_station_km: Optional[float] = None
    is_covered: bool
    stations: List[StationPoint]
    warning: Optional[str] = None


class ComparisonResponse(BaseModel):
    latitude: float
    longitude: float
    reference_aqi: Optional[float] = None
    idw: MethodResult
    kriging: MethodResult
    idw_error: Optional[float] = None
    kriging_error: Optional[float] = None
    better_method: Optional[str] = None    # "idw" | "kriging" | "tie" | None
    stations: List[StationPoint]


class HeatmapPoint(BaseModel):
    lat: float
    lon: float
    aqi: Optional[float] = None
    is_covered: bool


class HeatmapResponse(BaseModel):
    city: str
    method: str
    grid_rows: int
    grid_cols: int
    stations_used: int
    grid: List[HeatmapPoint]
    warning: Optional[str] = None
