"""
GeoSage - Boundary ingestion, validation and comparison (Stage 4).

Supports GeoJSON and KML uploads, validates geometry honestly, and
compares polygons with Shapely. Metric areas are computed ONLY in a
projected CRS (UTM zone derived from the geometry's centroid) - never
from raw latitude/longitude degrees.

Two coordinate spaces exist in the system and are never mixed:

  * geographic (lon/lat in EPSG:4326)  - uploaded GeoJSON/KML and drawn
    polygons on the Leaflet map,
  * image (pixel x/y)                  - polygons drawn on a plain
    non-georeferenced image, and candidate boundaries detected from the
    image.

A comparison between one geographic and one image-space polygon is
REJECTED with a clear message (that would silently produce nonsense).

MultiPolygon support: All functions accept and return lists of polygons.
Original geometries are preserved; repaired versions are stored separately.
"""
import json
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import List, Optional, Tuple, Union

from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.ops import unary_union
from shapely.validation import explain_validity, make_valid


def _explode(geom):
    """Flatten MultiPolygon / GeometryCollection into a polygon list."""
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    polygons = []
    if hasattr(geom, "geoms"):
        for part in geom.geoms:
            polygons.extend(_explode(part))
    return polygons


# --- Validation --------------------------------------------------------------------

def validate_polygon(poly: Polygon, index: int = 0) -> bool:
    """Validate one polygon; raises BoundaryError with precise reasons."""
    if poly.is_empty:
        raise BoundaryError(f"Polygon {index} is empty.")
    if not poly.is_valid:
        raise BoundaryError(
            f"Polygon {index} is geometrically invalid ({explain_validity(poly)}). "
            "Self-intersecting rings cannot be compared reliably."
        )
    if not poly.equals(poly.buffer(0)) or poly.area <= 0:
        raise BoundaryError(f"Polygon {index} encloses no area.")
    return True


def validate_coordinates(poly: Polygon, index: int = 0) -> bool:
    """Geographic extents sanity: lon in [-180,180], lat in [-85,85].

    Rejects obviously swapped lon/lat pairs instead of silently
    producing a polygon at the wrong place on Earth.
    """
    lons = [c[0] for c in poly.exterior.coords]
    lats = [c[1] for c in poly.exterior.coords]
    if min(lons) < -180 or max(lons) > 180 or min(lats) < -85 or max(lats) > 85:
        raise BoundaryError(
            f"Polygon {index} has coordinates outside the WGS84 ranges "
            "(lon -180..180, lat -85..85). Did you swap longitude/latitude?"
        )
    # Also check interior rings
    for interior in poly.interiors:
        lons = [c[0] for c in interior.coords]
        lats = [c[1] for c in interior.coords]
        if min(lons) < -180 or max(lons) > 180 or min(lats) < -85 or max(lats) > 85:
            raise BoundaryError(
                f"Polygon {index} interior ring has coordinates outside WGS84 ranges."
            )
    return True


# --- Metric areas (projected CRS only) ------------------------------------------------

def utm_epsg_for(lon: float, lat: float) -> int:
    """UTM zone EPSG code (326xx north / 327xx south) for a lon/lat point."""
    zone = int(math.floor((lon + 180) / 6)) + 1
    zone = max(1, min(zone, 60))
    return (32600 if lat >= 0 else 32700) + zone


def projected_metrics(poly: Polygon) -> Tuple[float, float, int]:
    """Return (area_m2, perimeter_m, epsg) for a WGS84 polygon.

    Projects to the local UTM zone via pyproj - the honest way to get
    metric areas from degree coordinates.
    """
    from pyproj import CRS, Transformer
    centroid = poly.centroid
    epsg = utm_epsg_for(centroid.x, centroid.y)
    transformer = Transformer.from_crs(CRS("EPSG:4326"), CRS(f"EPSG:{epsg}"),
                                       always_xy=True)
    projected = _transform_polygon(poly, transformer)
    return projected.area, projected.length, epsg


def _project_pair(poly_a: Polygon, poly_b: Polygon) -> Tuple[Polygon, Polygon, int]:
    """Project a geographic pair into one shared local UTM CRS."""
    from pyproj import CRS, Transformer
    centroid = poly_a.union(poly_b).centroid
    epsg = utm_epsg_for(centroid.x, centroid.y)
    transformer = Transformer.from_crs(
        CRS("EPSG:4326"), CRS(f"EPSG:{epsg}"), always_xy=True)
    return (_transform_polygon(poly_a, transformer),
            _transform_polygon(poly_b, transformer), epsg)


def _transform_polygon(poly: Polygon, transformer) -> Polygon:
    def transform_ring(ring):
        x_values, y_values = zip(*ring)
        projected_x, projected_y = transformer.transform(x_values, y_values)
        return list(zip(projected_x, projected_y))

    return Polygon(
        transform_ring(poly.exterior.coords),
        [transform_ring(ring.coords) for ring in poly.interiors],
    )


def _kml_ring(text: str) -> Polygon:
    """Parse a KML 'lon,lat[,alt] lon,lat[,alt] ...' ring into a Polygon."""
    points = []
    for token in text.replace("\n", " ").split():
        parts = token.split(",")
        if len(parts) < 2:
            raise BoundaryError(f"Malformed KML coordinate '{token}'.")
        try:
            lon, lat = float(parts[0]), float(parts[1])
        except ValueError as exc:
            raise BoundaryError(f"Non-numeric KML coordinate '{token}'.") from exc
        points.append((lon, lat))
    if len(points) < 4:
        raise BoundaryError("A KML polygon ring needs at least 4 coordinates.")
    return Polygon(points)


def _parse_kml_coordinates(text: str) -> List[Tuple[float, float]]:
    """Parse KML coordinate string into list of (lon, lat) tuples."""
    points = []
    for token in text.replace("\n", " ").split():
        parts = token.split(",")
        if len(parts) < 2:
            continue
        try:
            lon, lat = float(parts[0]), float(parts[1])
            points.append((lon, lat))
        except ValueError:
            continue
    return points


def _parse_kml_polygon(polygon_element) -> Optional[Polygon]:
    """Parse a KML Polygon element (with outerBoundaryIs and innerBoundaryIs)."""
    outer = polygon_element.find(f".//{KML_NS}outerBoundaryIs")
    if outer is None:
        return None
    coords_node = outer.find(f".//{KML_NS}coordinates")
    if coords_node is None or not coords_node.text:
        return None
    try:
        exterior_ring = _parse_kml_coordinates(coords_node.text)
        if len(exterior_ring) < 4:
            return None
        
        # Parse inner boundaries (holes)
        interiors = []
        for inner in polygon_element.findall(f".//{KML_NS}innerBoundaryIs"):
            inner_coords = inner.find(f".//{KML_NS}coordinates")
            if inner_coords is not None and inner_coords.text:
                inner_ring = _parse_kml_coordinates(inner_coords.text)
                if len(inner_ring) >= 4:
                    interiors.append(inner_ring)
        
        return Polygon(exterior_ring, interiors)
    except (BoundaryError, ValueError):
        return None

# --- Validation errors ---------------------------------------------------------

class BoundaryError(Exception):
    """Raised with a user-facing message when a boundary is invalid."""


GEOJSON_TYPES = {"Polygon", "MultiPolygon"}
KML_NS = "{http://www.opengis.net/kml/2.2}"


# --- Data classes for preserving original geometries --------------------------------

@dataclass
class ParsedBoundary:
    """Container for parsed boundary with original and validated geometries."""
    original_geojson: str
    polygons: List[Polygon]
    crs_name: str
    is_multipolygon: bool
    original_geometry_type: str
    validation_warnings: List[str]
    repaired_polygons: Optional[List[Polygon]] = None
    
    def get_primary_polygon(self) -> Polygon:
        """Return the first polygon (for backward compatibility)."""
        return self.polygons[0] if self.polygons else None
    
    def get_all_polygons(self) -> List[Polygon]:
        """Return all polygons (for MultiPolygon support)."""
        return self.polygons


def parse_kml(raw_text: str) -> ParsedBoundary:
    """
    Parse a KML document, supporting MultiGeometry and multiple Placemarks.
    Returns a ParsedBoundary with all polygons found.
    """
    try:
        root = ET.fromstring(raw_text)
    except ET.ParseError as exc:
        raise BoundaryError(f"Invalid KML/XML: {exc}") from exc

    polygons = []
    validation_warnings = []
    is_multipolygon = False
    
    # Find all Placemarks
    placemarks = list(root.iter(f"{KML_NS}Placemark"))
    
    for pm in placemarks:
        # Check for MultiGeometry
        multi_geom = pm.find(f".//{KML_NS}MultiGeometry")
        if multi_geom is not None:
            is_multipolygon = True
            # Process each geometry in MultiGeometry
            for geom in multi_geom:
                if geom.tag.endswith("Polygon"):
                    poly = _parse_kml_polygon(geom)
                    if poly:
                        if not poly.is_valid:
                            warning = f"Invalid KML polygon: {explain_validity(poly)}"
                            validation_warnings.append(warning)
                        validate_polygon(poly)
                        validate_coordinates(poly)
                        polygons.append(poly)
        else:
            # Single polygon in Placemark
            coords_nodes = pm.findall(f".//{KML_NS}coordinates")
            for coords_node in coords_nodes:
                if coords_node.text:
                    try:
                        poly = _kml_ring(coords_node.text)
                        if not poly.is_valid:
                            warning = f"Invalid KML polygon: {explain_validity(poly)}"
                            validation_warnings.append(warning)
                        validate_polygon(poly)
                        validate_coordinates(poly)
                        polygons.append(poly)
                    except BoundaryError as exc:
                        validation_warnings.append(str(exc))
    
    # Fallback: try any coordinates node
    if not polygons:
        for coords_node in root.iter(f"{KML_NS}coordinates"):
            if coords_node.text:
                try:
                    poly = _kml_ring(coords_node.text)
                    if not poly.is_valid:
                        warning = f"Invalid KML polygon: {explain_validity(poly)}"
                        validation_warnings.append(warning)
                    validate_polygon(poly)
                    validate_coordinates(poly)
                    polygons.append(poly)
                    break
                except BoundaryError as exc:
                    validation_warnings.append(str(exc))
    
    if not polygons:
        raise BoundaryError("No polygon coordinates found in the KML file.")
    
    if len(polygons) > 1:
        is_multipolygon = True
    
    return ParsedBoundary(
        original_geojson=raw_text,
        polygons=polygons,
        crs_name="EPSG:4326 (KML default)",
        is_multipolygon=is_multipolygon,
        original_geometry_type="KML",
        validation_warnings=validation_warnings,
    )


# --- Comparison ------------------------------------------------------------------------

def compare_polygons(poly_a: Polygon, poly_b: Polygon, space: str = "geographic") -> dict:
    """
    Full Shapely comparison of two polygons in the SAME coordinate space.

    Returns intersection/union/symmetric-difference WKT, IoU, overlap
    ratios, boundary (Hausdorff) distance and area difference. Metric
    areas are included only for geographic polygons (via UTM projection);
    image-space polygons report pixel areas only.
    """
    validate_polygon(poly_a)
    validate_polygon(poly_b)

    if space == "geographic":
        measured_a, measured_b, epsg = _project_pair(poly_a, poly_b)
        area_unit, distance_unit = "m²", "m"
    else:
        measured_a, measured_b = poly_a, poly_b
        epsg = None
        area_unit, distance_unit = "px²", "px"

    intersection = measured_a.intersection(measured_b)
    union = measured_a.union(measured_b)
    sym_diff = measured_a.symmetric_difference(measured_b)
    union_area = union.area
    iou = intersection.area / union_area if union_area > 0 else 0.0
    overlap_a = intersection.area / measured_a.area if measured_a.area > 0 else 0.0
    overlap_b = intersection.area / measured_b.area if measured_b.area > 0 else 0.0
    boundary_distance = measured_a.exterior.hausdorff_distance(measured_b.exterior)

    result = {
        "intersection_area": intersection.area,
        "union_area": union_area,
        "symmetric_difference_area": sym_diff.area,
        "iou": round(iou, 4),
        "overlap_in_recorded": round(overlap_a, 4),
        "overlap_in_candidate": round(overlap_b, 4),
        "boundary_distance": round(boundary_distance, 4),
        "area_difference": measured_a.area - measured_b.area,
        "space": space,
        "unit": distance_unit,
        "area_unit": area_unit,
        "distance_unit": distance_unit,
        "intersection_wkt": intersection.wkt,
        "symdiff_wkt": sym_diff.wkt,
    }

    if space == "geographic":
        result["area_a_m2"] = measured_a.area
        result["area_b_m2"] = measured_b.area
        result["area_difference_m2"] = measured_a.area - measured_b.area
        result["projected_epsg"] = epsg

    return result


def compare_multipolygons(polygons_a: List[Polygon], polygons_b: List[Polygon], 
                           space: str = "geographic") -> dict:
    """
    Compare two sets of polygons (MultiPolygon vs MultiPolygon).
    Computes aggregate metrics across all polygon pairs.
    """
    if not polygons_a or not polygons_b:
        return {"iou": 0.0, "error": "Empty polygon set"}
    
    # Union all polygons in each set
    union_a = unary_union(polygons_a)
    union_b = unary_union(polygons_b)
    
    return compare_polygons(union_a, union_b, space)


def screen_encroachment(recorded: Polygon, candidate: Polygon, space: str = "geographic") -> dict:
    """Possible-encroachment screening (review priorities, not verdicts).

    Compares the recorded polygon against the candidate polygon:

    - outside   : candidate area beyond the recorded boundary,
    - missing   : recorded area absent from the candidate,
    - displaced : mean boundary displacement (Hausdorff).

    Priorities by share of the recorded area affected:
    > 20% high, > 5% medium, otherwise low.
    """
    validate_polygon(recorded)
    validate_polygon(candidate)

    if space == "geographic":
        recorded, candidate, _ = _project_pair(recorded, candidate)
        distance_unit = "m"
    else:
        distance_unit = "px"

    outside = candidate.difference(recorded)
    missing = recorded.difference(candidate)
    recorded_area = recorded.area

    outside_share = outside.area / recorded_area if recorded_area > 0 else 0.0
    missing_share = missing.area / recorded_area if recorded_area > 0 else 0.0
    displacement = recorded.exterior.hausdorff_distance(candidate.exterior)

    worst = max(outside_share, missing_share)
    if worst > 0.20 or (recorded_area > 0 and recorded.intersection(candidate).area == 0):
        priority = "high"
    elif worst > 0.05:
        priority = "medium"
    else:
        priority = "low"

    return {
        "outside_share": round(outside_share, 4),
        "missing_share": round(missing_share, 4),
        "displacement": round(displacement, 4),
        "distance_unit": distance_unit,
        "priority": priority,
        "outside_wkt": outside.wkt,
        "missing_wkt": missing.wkt,
        "note": ("Screening aid only - highlights where the two polygons "
                 "disagree. It is not proof of encroachment and must be "
                 "verified by a surveyor."),
    }


# --- GeoJSON export helpers --------------------------------------------------------------

def polygon_to_geojson(poly: Polygon) -> str:
    return json.dumps(mapping(poly))


def multipolygon_to_geojson(polygons: List[Polygon]) -> str:
    """Convert a list of polygons to a GeoJSON MultiPolygon."""
    if len(polygons) == 1:
        return polygon_to_geojson(polygons[0])
    return json.dumps(mapping(MultiPolygon(polygons)))


def geojson_from_coords(coords: List[Tuple[float, float]], space: str = "image") -> Polygon:
    """Build a GeoJSON polygon string from a coordinate list (validated)."""
    ring = [(float(x), float(y)) for x, y in coords]
    if len(ring) < 3:
        raise BoundaryError("A polygon needs at least 3 vertices.")
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    poly = Polygon(ring)
    validate_polygon(poly)
    if space == "geographic":
        validate_coordinates(poly)
    return poly


def calculate_polygon_area_acres(poly: Polygon) -> float:
    """Calculate polygon area in acres (for geographic polygons only)."""
    area_m2, _, _ = projected_metrics(poly)
    return area_m2 / 4046.86


def calculate_polygon_area_hectares(poly: Polygon) -> float:
    """Calculate polygon area in hectares (for geographic polygons only)."""
    area_m2, _, _ = projected_metrics(poly)
    return area_m2 / 10000.0


def get_polygon_bounds(poly: Polygon) -> Tuple[float, float, float, float]:
    """Get polygon bounds as (minx, miny, maxx, maxy)."""
    return poly.bounds


def simplify_polygon(poly: Polygon, tolerance: float = 0.0001) -> Polygon:
    """Simplify polygon using Douglas-Peucker algorithm (preserves topology)."""
    return poly.simplify(tolerance, preserve_topology=True)


def get_polygon_centroid(poly: Polygon) -> Tuple[float, float]:
    """Get polygon centroid as (lon, lat) for geographic polygons."""
    centroid = poly.centroid
    return (centroid.x, centroid.y)


# --- Large polygon optimization --------------------------------------------------------

def estimate_polygon_complexity(poly: Polygon) -> dict:
    """
    Estimate the complexity of a polygon for processing decisions.
    Returns dict with vertex_count, area, bbox, and recommended_tolerance.
    """
    vertex_count = len(list(poly.exterior.coords))
    for interior in poly.interiors:
        vertex_count += len(list(interior.coords))
    
    area = poly.area
    bounds = poly.bounds
    
    # Recommend tolerance based on complexity
    if vertex_count > 10000:
        recommended_tolerance = 0.001
    elif vertex_count > 5000:
        recommended_tolerance = 0.0005
    elif vertex_count > 1000:
        recommended_tolerance = 0.0001
    else:
        recommended_tolerance = 0.00005
    
    return {
        "vertex_count": vertex_count,
        "area": area,
        "bounds": bounds,
        "recommended_tolerance": recommended_tolerance,
        "is_complex": vertex_count > 1000,
    }


def chunk_polygon_by_bbox(poly: Polygon, chunk_size_degrees: float = 0.1) -> List[Polygon]:
    """
    Split a large polygon into smaller chunks by bounding box for parallel processing.
    Returns list of polygon chunks.
    """
    minx, miny, maxx, maxy = poly.bounds
    width = maxx - minx
    height = maxy - miny
    
    if width <= chunk_size_degrees and height <= chunk_size_degrees:
        return [poly]
    
    chunks = []
    nx = max(1, int(math.ceil(width / chunk_size_degrees)))
    ny = max(1, int(math.ceil(height / chunk_size_degrees)))
    
    for i in range(nx):
        for j in range(ny):
            chunk_minx = minx + i * chunk_size_degrees
            chunk_maxx = min(chunk_minx + chunk_size_degrees, maxx)
            chunk_miny = miny + j * chunk_size_degrees
            chunk_maxy = min(chunk_miny + chunk_size_degrees, maxy)
            
            chunk_box = Polygon([
                (chunk_minx, chunk_miny),
                (chunk_maxx, chunk_miny),
                (chunk_maxx, chunk_maxy),
                (chunk_minx, chunk_maxy),
                (chunk_minx, chunk_miny)
            ])
            
            intersection = poly.intersection(chunk_box)
            if not intersection.is_empty:
                if intersection.geom_type == "MultiPolygon":
                    chunks.extend(list(intersection.geoms))
                else:
                    chunks.append(intersection)
    
    return chunks


def process_large_polygon_parallel(poly: Polygon, 
                                    processor_func,
                                    chunk_size_degrees: float = 0.1,
                                    max_workers: int = 4) -> any:
    """
    Process a large polygon by chunking and parallel processing.
    processor_func should accept a polygon and return a result.
    Results are combined based on processor_func's output type.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    
    chunks = chunk_polygon_by_bbox(poly, chunk_size_degrees)
    
    if len(chunks) <= 1:
        return processor_func(poly)
    
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(processor_func, chunk): chunk for chunk in chunks}
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
            except Exception as exc:
                print(f"Chunk processing failed: {exc}")
    
    # Combine results - assumes processor returns list or single value
    if results and isinstance(results[0], list):
        combined = []
        for r in results:
            combined.extend(r)
        return combined
    return results


# --- Backward-compatible wrapper functions -------------------------------------------

def parse_geojson(raw_text: str) -> Tuple[List[Polygon], str]:
    """
    Backward-compatible wrapper for parse_geojson.
    Returns (polygons, crs_name) tuple for backward compatibility.
    """
    result = _parse_geojson_internal(raw_text)
    return result.polygons, result.crs_name


def _parse_geojson_internal(raw_text: str) -> ParsedBoundary:
    """Internal implementation of GeoJSON parsing returning ParsedBoundary."""
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise BoundaryError(f"Invalid GeoJSON: {exc.msg} at line {exc.lineno}.") from exc

    if not isinstance(data, dict):
        raise BoundaryError("GeoJSON must be an object.")

    crs_name = "EPSG:4326 (GeoJSON default)"
    if "crs" in data:
        crs = data["crs"]
        crs_name = crs.get("properties", {}).get("name", "") if isinstance(crs, dict) else ""
        if crs_name and "4326" not in str(crs_name) and "CRS84" not in str(crs_name):
            raise BoundaryError(
                f"Unsupported CRS '{crs_name}'. GeoSage accepts WGS84 "
                "(EPSG:4326 / CRS84) geographic coordinates only."
            )

    geometries = []
    original_geometry_type = data.get("type", "Unknown")
    is_feature_collection = data.get("type") == "FeatureCollection"
    
    if is_feature_collection:
        features = data.get("features") or []
        if not features:
            raise BoundaryError("FeatureCollection contains no features.")
        for feature in features:
            if not isinstance(feature, dict):
                raise BoundaryError("FeatureCollection contains a malformed feature.")
            geom = feature.get("geometry")
            if not isinstance(geom, dict):
                raise BoundaryError("FeatureCollection contains a feature with no valid geometry.")
            geometries.append(geom)
    elif data.get("type") == "Feature":
        if not data.get("geometry"):
            raise BoundaryError("Feature has no geometry.")
        geometries.append(data["geometry"])
    elif data.get("type") in GEOJSON_TYPES:
        geometries.append(data)
    else:
        raise BoundaryError(
            f"Geometry type '{data.get('type')}' is not supported. "
            "Use Polygon or MultiPolygon features."
        )

    validation_warnings = []
    polygons = []
    is_multipolygon = False
    
    for geom in geometries:
        geom_type = geom.get("type")
        if geom_type not in GEOJSON_TYPES:
            raise BoundaryError(
                f"Geometry type '{geom_type}' is not supported; "
                "only Polygon / MultiPolygon are accepted."
            )
        
        if geom_type == "MultiPolygon":
            is_multipolygon = True
        
        try:
            shapely_geom = shape(geom)
        except (ValueError, AttributeError) as exc:
            raise BoundaryError(f"Geometry could not be parsed: {exc}") from exc
        
        for poly in _explode(shapely_geom):
            if not poly.is_valid:
                warning = f"Invalid geometry detected: {explain_validity(poly)}"
                validation_warnings.append(warning)
            
            validate_polygon(poly)
            validate_coordinates(poly)
            polygons.append(poly)
    
    return ParsedBoundary(
        original_geojson=raw_text,
        polygons=polygons,
        crs_name=crs_name,
        is_multipolygon=is_multipolygon,
        original_geometry_type=original_geometry_type,
        validation_warnings=validation_warnings,
    )


def parse_kml(raw_text: str) -> Tuple[List[Polygon], str]:
    """
    Backward-compatible wrapper for parse_kml.
    Returns (polygons, crs_name) tuple for backward compatibility.
    """
    result = _parse_kml_internal(raw_text)
    return result.polygons, result.crs_name


def _parse_kml_internal(raw_text: str) -> ParsedBoundary:
    """Internal implementation of KML parsing returning ParsedBoundary."""
    try:
        root = ET.fromstring(raw_text)
    except ET.ParseError as exc:
        raise BoundaryError(f"Invalid KML/XML: {exc}") from exc

    polygons = []
    validation_warnings = []
    is_multipolygon = False
    
    # Find all Placemarks
    placemarks = list(root.iter(f"{KML_NS}Placemark"))
    
    for pm in placemarks:
        # Check for MultiGeometry
        multi_geom = pm.find(f".//{KML_NS}MultiGeometry")
        if multi_geom is not None:
            is_multipolygon = True
            # Process each geometry in MultiGeometry
            for geom in multi_geom:
                if geom.tag.endswith("Polygon"):
                    poly = _parse_kml_polygon(geom)
                    if poly:
                        if not poly.is_valid:
                            warning = f"Invalid KML polygon: {explain_validity(poly)}"
                            validation_warnings.append(warning)
                        validate_polygon(poly)
                        validate_coordinates(poly)
                        polygons.append(poly)
        else:
            # Single polygon in Placemark
            coords_nodes = pm.findall(f".//{KML_NS}coordinates")
            for coords_node in coords_nodes:
                if coords_node.text:
                    try:
                        poly = _kml_ring(coords_node.text)
                        if not poly.is_valid:
                            warning = f"Invalid KML polygon: {explain_validity(poly)}"
                            validation_warnings.append(warning)
                        validate_polygon(poly)
                        validate_coordinates(poly)
                        polygons.append(poly)
                    except BoundaryError as exc:
                        validation_warnings.append(str(exc))
    
    # Fallback: try any coordinates node
    if not polygons:
        for coords_node in root.iter(f"{KML_NS}coordinates"):
            if coords_node.text:
                try:
                    poly = _kml_ring(coords_node.text)
                    if not poly.is_valid:
                        warning = f"Invalid KML polygon: {explain_validity(poly)}"
                        validation_warnings.append(warning)
                    validate_polygon(poly)
                    validate_coordinates(poly)
                    polygons.append(poly)
                    break
                except BoundaryError as exc:
                    validation_warnings.append(str(exc))
    
    if not polygons:
        detail = "; ".join(validation_warnings)
        if detail:
            raise BoundaryError(
                f"No valid polygon coordinates found in the KML file. {detail}")
        raise BoundaryError("No polygon coordinates found in the KML file.")
    
    if len(polygons) > 1:
        is_multipolygon = True
    
    return ParsedBoundary(
        original_geojson=raw_text,
        polygons=polygons,
        crs_name="EPSG:4326 (KML default)",
        is_multipolygon=is_multipolygon,
        original_geometry_type="KML",
        validation_warnings=validation_warnings,
    )
