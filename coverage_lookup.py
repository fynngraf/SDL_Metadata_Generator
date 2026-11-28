"""
coverage_lookup.py

Extracts and validates the optional "coverage" section from the README's
embedded yaml block, and converts it into the spatialCoverage/
temporalCoverage format expected by SDL's dataset API (pysdl
src/models.py to_dict()) - NOT the export/GeometryCollection format,
which SDL rejects when submitted ("must NOT have additional properties").

Geometry format confirmed by an SDL import test on 28.11.2026: the polygon
must be a FLAT list of [lon, lat] points, [[lon, lat], ...]. The
GeoJSON-style extra level [[[lon, lat], ...]] is rejected
("coordinates/0/0 must be number"). An empty geometry {"coordinates": []}
(only a centroid given) is accepted.

Two forms are supported:

1. Single shared coverage block (the default), attached to one dataset or
   to all of them:

    coverage:
      temporal: {start: <YYYY-MM-DD>, end: <YYYY-MM-DD>}
      spatial:
        centroid: {lat: <float>, lon: <float>}
        polygon: "POLYGON((lon lat, lon lat, ...))"   # optional
      target: <dataset path or unique file name> | "all"   # optional, default "all"

2. Per-dataset coverage, keyed by the exact dataset path (as it appears in
   the generated metadata, e.g. "J1/seissol_param/foo.par") - each entry
   gets its own, independent temporal/spatial coverage:

    coverage:
      "J1/seissol_param/foo.par":
        temporal: {start: ..., end: ...}
        spatial: {centroid: {lat: ..., lon: ...}}
      "J1/output/bar.h5":
        spatial: {point: [<lon>, <lat>], bbox: [<minLon>, <minLat>, <maxLon>, <maxLat>]}
      ...

   Which form is used is auto-detected: if "coverage" has "temporal",
   "spatial" or "target" as a direct key, it's form 1; otherwise every key
   is treated as a dataset path (form 2) - see is_per_dataset_coverage().
   A dataset path with no matching generated dataset logs a warning and is
   skipped.

"temporal" and "spatial" are each optional, but every coverage entry needs
at least one of them; "coverage" itself is entirely optional - if absent,
this module contributes nothing.

All keys are checked: a misspelled key (e.g. "spatail") stops the run with
an error instead of being ignored. The only extra key allowed on an entry
is "place" (free text, ignored).

Spatial coordinates accept either "centroid"/"polygon" or "point"/"bbox":
"point" is [lon, lat] (same order as "centroid.coordinates" in the API
format), and "bbox" is [minLon, minLat, maxLon, maxLat], converted into a
closed 4-point rectangle for the "geometry" field.

Temporal values accept either a plain ISO date (YYYY-MM-DD) or a full ISO
datetime (e.g. "2011-03-11T05:46:24Z"). A datetime is converted to UTC
first (a datetime without time zone counts as UTC), then only the date is
kept, since SDL's temporalCoverage API only takes dates:
"2011-03-11T23:46:00-05:00" -> 2011-03-12.

Coordinate order: centroid.coordinates in the API format is [lon, lat]
(SDL's "sdlctl -ct" flag uses the opposite order, lat lon - do not confuse
the two). SDL only accepts coverage on a dataset entry, never on the
experiment or version level.
"""

import re
from datetime import date, datetime, timezone

DEFAULT_TARGET = "all"

# allowed keys per level - everything else is reported as an error
FORM1_KEYS = {"temporal", "spatial", "target", "place"}
ENTRY_KEYS = {"temporal", "spatial", "place"}
TEMPORAL_KEYS = {"start", "end"}
SPATIAL_KEYS = {"centroid", "point", "polygon", "bbox"}

WKT_POLYGON_PATTERN = re.compile(r"^POLYGON\s*\(\((.+)\)\)$", re.IGNORECASE)


def _check_mapping(value, where: str) -> dict:
    """Raises a readable error if value is not a yaml mapping ({...})."""
    if not isinstance(value, dict):
        raise ValueError(f"{where} must be a mapping (key: value), got {value!r}")
    return value


def _check_keys(mapping: dict, allowed: set, where: str, hint: str = "") -> None:
    """Raises a readable error listing every key that is not allowed."""
    unknown = sorted(str(key) for key in mapping.keys() - allowed)
    if unknown:
        raise ValueError(
            f"unknown key(s) in {where}: {', '.join(unknown)} - "
            f"allowed: {', '.join(sorted(allowed))}{hint}"
        )


def _to_float(value, where: str) -> float:
    """float(value) with a readable error instead of a raw Python one."""
    if isinstance(value, bool):
        raise ValueError(f"{where} must be a number, got {value!r}")
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{where} must be a number, got {value!r}")


def extract_coverage(data: dict) -> dict | None:
    """
    Returns the raw "coverage" section from the parsed README yaml, or
    None if no such section is present (coverage is entirely optional).
    """
    coverage = data.get("coverage")
    if coverage is None:
        return None
    return _check_mapping(coverage, "coverage")


def get_coverage_target(coverage: dict) -> str:
    """Dataset path or unique file name the coverage should be attached to,
    or the literal string "all" (the default) to attach it to every
    generated dataset entry - see resolve_coverage_target()
    """
    return str(coverage.get("target", DEFAULT_TARGET))


def resolve_coverage_target(target: str, dataset_paths: list) -> set:
    """
    Returns the set of dataset paths a form-1 coverage is attached to:
    - "all": every dataset
    - an exact dataset path (e.g. "run1/output/fault.xdmf"): that dataset
    - a file name (e.g. "README.md"): the one dataset with that name; if
      several datasets share the name, the path must be given instead
    Raises ValueError if the target matches no dataset or is ambiguous.
    """
    if target == DEFAULT_TARGET:
        return set(dataset_paths)
    if target in dataset_paths:
        return {target}

    matches = sorted(path for path in dataset_paths if path.rsplit("/", 1)[-1] == target)
    if len(matches) == 1:
        return set(matches)
    if not matches:
        raise ValueError(f"coverage.target {target!r} matches no dataset - give a dataset path or file name")
    preview = ", ".join(matches[:5]) + (", ..." if len(matches) > 5 else "")
    raise ValueError(
        f"coverage.target {target!r} matches {len(matches)} datasets ({preview}) - "
        f"give the path of the one you mean, e.g. {matches[0]!r}"
    )


def is_per_dataset_coverage(coverage: dict) -> bool:
    """
    True if "coverage" maps dataset paths to individual coverage entries
    (form 2) rather than being the single shared coverage block (form 1,
    which has "temporal", "spatial" or "target" directly as its own keys).
    """
    return not ({"temporal", "spatial", "target"} & coverage.keys())


def build_per_dataset_coverage(coverage: dict) -> dict:
    """
    Converts a per-dataset-path coverage mapping (form 2) into
    {dataset_path: api_coverage_dict}, via build_api_coverage() for each
    entry. Raises ValueError on invalid data (same as build_api_coverage).
    """
    result = {}
    for dataset_path, entry in coverage.items():
        where = f"coverage[{dataset_path!r}]"
        # hint for the typical mistake: a misspelled form-1 key (e.g.
        # "spatail") makes the whole section look like form 2
        hint = (
            f" (if {dataset_path!r} is meant to be 'temporal', 'spatial' or 'target', "
            f"check its spelling)"
        )
        entry = _check_mapping(entry, where)
        _check_keys(entry, ENTRY_KEYS, where, hint)
        result[str(dataset_path)] = build_api_coverage(entry, where, ENTRY_KEYS)
    return result


def _validate_date(value, where: str) -> date:
    """
    Accepts a plain ISO date (YYYY-MM-DD) or an ISO datetime; a datetime is
    converted to UTC (no time zone = UTC) and only its date is kept.
    """
    # yaml already turns unquoted values into date / datetime objects;
    # datetime is a subclass of date, so it is checked first
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, date):
        return value
    else:
        text = str(value).strip()
        try:
            if len(text) == 10:
                return date.fromisoformat(text)
            # "Z" (UTC) is only understood by fromisoformat from Python 3.11 on
            moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError(f"{where} is not a valid ISO date (YYYY-MM-DD) or ISO datetime: {value!r}")

    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc)
    return moment.date()


def _build_temporal_coverage(temporal, where: str) -> dict:
    temporal = _check_mapping(temporal, where)
    _check_keys(temporal, TEMPORAL_KEYS, where)
    if "start" not in temporal or "end" not in temporal:
        raise ValueError(f"{where} requires both 'start' and 'end'")
    start = _validate_date(temporal["start"], f"{where}.start")
    end = _validate_date(temporal["end"], f"{where}.end")
    if start > end:
        raise ValueError(f"{where}.start ({start}) is after {where}.end ({end})")
    return {"startDate": start.isoformat(), "endDate": end.isoformat()}


def _validate_lat_lon(lat: float, lon: float) -> None:
    if not (-90 <= lat <= 90):
        raise ValueError(f"coverage latitude out of range [-90, 90]: {lat}")
    if not (-180 <= lon <= 180):
        raise ValueError(f"coverage longitude out of range [-180, 180]: {lon}")


def _parse_wkt_polygon(wkt, where: str) -> list:
    """
    Parses a WKT "POLYGON((lon lat, lon lat, ...))" string into a list of
    [lon, lat] points, closing the ring (repeating the first point as the
    last) if the input didn't already close it itself - matches pysdl's
    helpers.polygon_to_dict().
    """
    if not isinstance(wkt, str):
        raise ValueError(f"{where} must be a WKT text in quotes, e.g. \"POLYGON((lon lat, ...))\"")
    match = WKT_POLYGON_PATTERN.match(wkt.strip())
    if not match:
        raise ValueError(f"{where} is not a valid WKT POLYGON(...): {wkt!r}")
    if "(" in match.group(1) or ")" in match.group(1):
        raise ValueError(f"{where}: polygons with holes (several rings) are not supported: {wkt!r}")

    points = []
    for pair in match.group(1).split(","):
        parts = pair.strip().split()
        if len(parts) != 2:
            raise ValueError(f"{where} has an invalid coordinate pair: {pair!r}")
        lon = _to_float(parts[0], f"{where} (longitude in {pair.strip()!r})")
        lat = _to_float(parts[1], f"{where} (latitude in {pair.strip()!r})")
        _validate_lat_lon(lat, lon)
        points.append([lon, lat])

    if points[0] != points[-1]:
        points.append(points[0])
    # a closed ring needs at least 3 different corners (A, B, C, A)
    if len(points) < 4 or len({tuple(point) for point in points}) < 3:
        raise ValueError(f"{where} needs at least 3 different points")

    return points


def _bbox_to_polygon(bbox, where: str) -> list:
    """
    Converts a GeoJSON-style [minLon, minLat, maxLon, maxLat] bbox into a
    closed 4-point rectangle [[lon, lat], ...], same shape as
    _parse_wkt_polygon()'s result.
    """
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        raise ValueError(f"{where} must be [minLon, minLat, maxLon, maxLat]: {bbox!r}")
    min_lon, min_lat, max_lon, max_lat = (_to_float(v, where) for v in bbox)
    _validate_lat_lon(min_lat, min_lon)
    _validate_lat_lon(max_lat, max_lon)
    if min_lon > max_lon or min_lat > max_lat:
        raise ValueError(f"{where} has min > max: {bbox!r}")
    return [
        [min_lon, min_lat],
        [max_lon, min_lat],
        [max_lon, max_lat],
        [min_lon, max_lat],
        [min_lon, min_lat],
    ]


def _build_spatial_coverage(spatial, where: str) -> dict:
    spatial = _check_mapping(spatial, where)
    _check_keys(spatial, SPATIAL_KEYS, where)

    # Optional geometry: "polygon: <WKT>" or "bbox: [minLon, minLat, maxLon, maxLat]"
    geometry_coordinates = []
    if "polygon" in spatial:
        geometry_coordinates = _parse_wkt_polygon(spatial["polygon"], f"{where}.polygon")
    elif "bbox" in spatial:
        geometry_coordinates = _bbox_to_polygon(spatial["bbox"], f"{where}.bbox")

    # Centroid point: "centroid: {lat, lon}" or "point: [lon, lat]"; if
    # neither is given but a "bbox" is, the centroid defaults to the
    # bbox's midpoint.
    if "centroid" in spatial:
        centroid = _check_mapping(spatial["centroid"], f"{where}.centroid")
        if "lat" not in centroid or "lon" not in centroid:
            raise ValueError(f"{where}.centroid needs both 'lat' and 'lon'")
        _check_keys(centroid, {"lat", "lon"}, f"{where}.centroid")
        lat = _to_float(centroid["lat"], f"{where}.centroid.lat")
        lon = _to_float(centroid["lon"], f"{where}.centroid.lon")
    elif "point" in spatial:
        point = spatial["point"]
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            raise ValueError(f"{where}.point must be [lon, lat]: {point!r}")
        lon = _to_float(point[0], f"{where}.point")
        lat = _to_float(point[1], f"{where}.point")
    elif "bbox" in spatial:
        # bbox ring from _bbox_to_polygon() is [minLon,minLat], [maxLon,minLat],
        # [maxLon,maxLat], [minLon,maxLat], [minLon,minLat] (closed) - use the
        # first and third point to get both corners.
        min_lon, min_lat = geometry_coordinates[0]
        max_lon, max_lat = geometry_coordinates[2]
        lon, lat = (min_lon + max_lon) / 2, (min_lat + max_lat) / 2
    else:
        raise ValueError(
            f"{where} is missing required 'centroid'/'point' (or a 'bbox' to derive one from)"
        )
    _validate_lat_lon(lat, lon)

    return {
        "geometry": {"coordinates": geometry_coordinates},
        "centroid": {"coordinates": [lon, lat]},
    }


def build_api_coverage(coverage: dict, where: str = "coverage", allowed_keys: set = FORM1_KEYS) -> dict:
    """
    Converts one coverage entry (form 1: the whole "coverage" section;
    form 2: one entry per dataset path) into the SDL dataset API format
    (spatialCoverage / temporalCoverage keys, present only if the
    corresponding section was given). Raises ValueError on invalid data.
    """
    _check_keys(coverage, allowed_keys, where)
    if "temporal" not in coverage and "spatial" not in coverage:
        raise ValueError(f"{where} needs 'temporal' and/or 'spatial'")

    result = {}
    if "temporal" in coverage:
        result["temporalCoverage"] = _build_temporal_coverage(coverage["temporal"], f"{where}.temporal")
    if "spatial" in coverage:
        result["spatialCoverage"] = _build_spatial_coverage(coverage["spatial"], f"{where}.spatial")
    return result
