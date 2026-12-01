from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple
from shapely.geometry import Point, LineString
from pyproj import Geod

from app.geospatial.georef import GeoReferenceFrame


@dataclass
class CriticalFacility:
    facility_id: str
    name: str
    facility_type: str  # hospital, shelter, power_substation, fire_station
    lat: float
    lon: float
    capacity: int


@dataclass
class SpatialImpactReport:
    nearby_facilities: List[Dict[str, Any]] = field(default_factory=list)
    nearest_shelter: Dict[str, Any] = field(default_factory=dict)
    road_corridor_status: str = "PASSABLE"
    flooded_road_segments: int = 0
    population_exposure_est: int = 0


class SpatialAnalyzer:
    """
    Evaluates proximity of detected disaster hazards to critical infrastructure,
    shelters, and primary evacuation road corridors using Shapely and WGS84 geodesics.
    """

    def __init__(self) -> None:
        self._geod = Geod(ellps="WGS84")

    def _default_facilities_around(self, frame: GeoReferenceFrame) -> List[CriticalFacility]:
        lat, lon = frame.center_lat, frame.center_lon
        return [
            CriticalFacility("FAC-01", "District General Hospital", "hospital", round(lat + 0.0022, 6), round(lon + 0.0018, 6), 450),
            CriticalFacility("FAC-02", "Central Relief Shelter A", "shelter", round(lat - 0.0019, 6), round(lon + 0.0025, 6), 800),
            CriticalFacility("FAC-03", "North Grid Substation", "power_substation", round(lat + 0.0011, 6), round(lon - 0.0014, 6), 0),
            CriticalFacility("FAC-04", "Metro Fire & Rescue Station 4", "fire_station", round(lat - 0.0028, 6), round(lon - 0.0021, 6), 120),
            CriticalFacility("FAC-05", "Community School Shelter B", "shelter", round(lat + 0.0038, 6), round(lon - 0.0030, 6), 600),
        ]

    def _distance_meters(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        _, _, dist = self._geod.inv(lon1, lat1, lon2, lat2)
        return round(float(dist), 2)

    def analyze(
        self,
        frame: GeoReferenceFrame,
        asset_coords: List[Tuple[float, float]],
        flood_coverage_pct: float,
    ) -> SpatialImpactReport:
        facilities = self._default_facilities_around(frame)
        hazard_points = asset_coords if asset_coords else [(frame.center_lat, frame.center_lon)]

        nearby: List[Dict[str, Any]] = []
        shelters: List[Dict[str, Any]] = []

        for fac in facilities:
            min_dist = min(self._distance_meters(fac.lat, fac.lon, h_lat, h_lon) for h_lat, h_lon in hazard_points)
            in_flood_zone = flood_coverage_pct >= 25.0 and min_dist <= 350.0
            entry = {
                "facility_id": fac.facility_id,
                "name": fac.name,
                "type": fac.facility_type,
                "lat": fac.lat,
                "lon": fac.lon,
                "capacity": fac.capacity,
                "distance_to_hazard_m": min_dist,
                "at_risk": min_dist <= 300.0 or in_flood_zone,
            }
            nearby.append(entry)
            if fac.facility_type == "shelter":
                shelters.append(entry)

        nearby.sort(key=lambda x: x["distance_to_hazard_m"])
        shelters.sort(key=lambda x: x["distance_to_hazard_m"])
        nearest_shelter = shelters[0] if shelters else {}

        # Primary evacuation road corridor check using Shapely buffer intersection
        corridor = LineString(
            [
                (frame.center_lon - 0.004, frame.center_lat - 0.003),
                (frame.center_lon, frame.center_lat),
                (frame.center_lon + 0.004, frame.center_lat + 0.003),
            ]
        )
        hazard_buffers = [Point(lon, lat).buffer(0.0008) for lat, lon in hazard_points]
        intersecting = sum(1 for buf in hazard_buffers if corridor.intersects(buf))

        if flood_coverage_pct >= 40.0 or intersecting >= 3:
            road_status = "IMPACTED_FLOODED"
        elif flood_coverage_pct >= 15.0 or intersecting >= 1:
            road_status = "PARTIALLY_OBSTRUCTED"
        else:
            road_status = "PASSABLE"

        pop_est = int(round(len(hazard_points) * 45 + flood_coverage_pct * 18))

        return SpatialImpactReport(
            nearby_facilities=nearby,
            nearest_shelter=nearest_shelter,
            road_corridor_status=road_status,
            flooded_road_segments=intersecting,
            population_exposure_est=pop_est,
        )
