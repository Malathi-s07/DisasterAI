from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
import math
from pyproj import Geod


@dataclass
class GeoReferenceFrame:
    center_lat: float
    center_lon: float
    gsd_meters: float = 0.5  # Ground Sample Distance (meters per pixel)
    heading_deg: float = 0.0
    altitude_m: float = 120.0
    crs: str = "EPSG:4326"
    horizontal_accuracy_m: float = 2.5


class GeoReferencer:
    """
    Converts pixel coordinates and bounding boxes from drone/satellite imagery into
    WGS84 (EPSG:4326) geographic coordinates with accuracy estimation.
    """

    DEFAULT_LAT = 13.0827   # Coastal urban default (Chennai corridor)
    DEFAULT_LON = 80.2707

    def __init__(self) -> None:
        self._geod = Geod(ellps="WGS84")

    def build_frame(self, metadata: Optional[Dict[str, Any]] = None) -> GeoReferenceFrame:
        meta = metadata or {}
        lat = float(meta.get("center_lat", meta.get("latitude", self.DEFAULT_LAT)))
        lon = float(meta.get("center_lon", meta.get("longitude", self.DEFAULT_LON)))
        gsd = float(meta.get("gsd_meters", meta.get("gsd", 0.5)))
        heading = float(meta.get("heading_deg", meta.get("yaw", 0.0)))
        altitude = float(meta.get("altitude_m", meta.get("altitude", 120.0)))

        # Estimate horizontal accuracy from GSD and sensor altitude
        has_explicit_coords = ("center_lat" in meta or "latitude" in meta) and (
            "center_lon" in meta or "longitude" in meta
        )
        base_error = 1.5 if has_explicit_coords else 12.0
        accuracy_m = round(base_error + gsd * 2.0 + (altitude * 0.005), 2)

        return GeoReferenceFrame(
            center_lat=max(-90.0, min(90.0, lat)),
            center_lon=max(-180.0, min(180.0, lon)),
            gsd_meters=max(0.05, gsd),
            heading_deg=heading % 360.0,
            altitude_m=max(1.0, altitude),
            horizontal_accuracy_m=accuracy_m,
        )

    def pixel_to_wgs84(
        self,
        px_x: float,
        px_y: float,
        img_width: int,
        img_height: int,
        frame: GeoReferenceFrame,
    ) -> Tuple[float, float]:
        """Project pixel (x, y) relative to image center into (lat, lon) in WGS84."""
        dx_px = px_x - (img_width / 2.0)
        dy_px = (img_height / 2.0) - px_y  # image y increases downward; north increases upward

        east_m = dx_px * frame.gsd_meters
        north_m = dy_px * frame.gsd_meters

        # Rotate by camera heading (clockwise from North)
        rad = math.radians(frame.heading_deg)
        rot_east = east_m * math.cos(rad) + north_m * math.sin(rad)
        rot_north = -east_m * math.sin(rad) + north_m * math.cos(rad)

        distance_m = math.hypot(rot_east, rot_north)
        if distance_m == 0:
            return (round(frame.center_lat, 7), round(frame.center_lon, 7))

        azimuth_deg = math.degrees(math.atan2(rot_east, rot_north))
        lon2, lat2, _ = self._geod.fwd(frame.center_lon, frame.center_lat, azimuth_deg, distance_m)
        return (round(float(lat2), 7), round(float(lon2), 7))

    def bbox_to_polygon_wgs84(
        self,
        bbox: Tuple[float, float, float, float],
        img_width: int,
        img_height: int,
        frame: GeoReferenceFrame,
    ) -> List[List[float]]:
        """Convert a pixel bbox (x1, y1, x2, y2) into a closed GeoJSON [lon, lat] ring."""
        x1, y1, x2, y2 = bbox
        corners_px = [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]
        ring: List[List[float]] = []
        for cx, cy in corners_px:
            lat, lon = self.pixel_to_wgs84(cx, cy, img_width, img_height, frame)
            ring.append([lon, lat])
        return ring
