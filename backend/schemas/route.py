from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class RouteRequest(BaseModel):
    # Accept either coordinates or place names
    from_lat: Optional[float] = Field(None, ge=-90, le=90, description="Origin latitude")
    from_lon: Optional[float] = Field(None, ge=-180, le=180, description="Origin longitude")
    to_lat: Optional[float] = Field(None, ge=-90, le=90, description="Destination latitude")
    to_lon: Optional[float] = Field(None, ge=-180, le=180, description="Destination longitude")
    
    from_place: Optional[str] = Field(None, min_length=1, description="Origin place name (e.g., 'Visakhapatnam Airport')")
    to_place: Optional[str] = Field(None, min_length=1, description="Destination place name")
    
    from_label: Optional[str] = Field(None, description="Origin place name (display only)")
    to_label: Optional[str] = Field(None, description="Destination place name (display only)")

    @field_validator("from_place", "to_place")
    @classmethod
    def strip_place(cls, v):
        return v.strip() if v else v

    def model_post_init(self, __context) -> None:
        # At least one of (from_lat+from_lon, from_place) must be provided
        if self.from_lat is None or self.from_lon is None:
            if not self.from_place:
                raise ValueError("Provide either (from_lat, from_lon) or from_place")
        
        if self.to_lat is None or self.to_lon is None:
            if not self.to_place:
                raise ValueError("Provide either (to_lat, to_lon) or to_place")


class RouteSegment(BaseModel):
    segment_index: int
    lat: float
    lon: float
    estimated_aqi: float
    time_seconds: float
    exposure_aqi_hours: float
    is_covered: bool
    aqi_source: str


class RouteWaypoint(BaseModel):
    lat: float
    lon: float


class AnalysedRoute(BaseModel):
    label: str
    distance_m: int
    duration_s: int
    avg_aqi: Optional[float]
    total_exposure: float
    uncovered_pct: float
    segments: List[RouteSegment]
    waypoints: List[RouteWaypoint]
    warnings: List[str]


class RouteSummary(BaseModel):
    label: str
    distance_km: float
    duration_min: float
    avg_aqi: Optional[float]
    total_exposure: float
    uncovered_pct: float
    is_recommended: bool
    warnings: List[str]


class RouteResponse(BaseModel):
    from_lat: float
    from_lon: float
    to_lat: float
    to_lon: float
    from_label: Optional[str]
    to_label: Optional[str]
    routes: List[AnalysedRoute]
    comparison: List[RouteSummary]
    recommended_label: str
    recommended_reason: str


class GeocodeResponse(BaseModel):
    lat: float
    lon: float
    formatted_address: str
