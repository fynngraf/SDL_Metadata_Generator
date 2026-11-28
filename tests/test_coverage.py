"""Review step 6: coverage input (A9-A12)."""
from datetime import date, datetime, timedelta, timezone

import pytest

from coverage_lookup import (
    _validate_date,
    build_api_coverage,
    build_per_dataset_coverage,
    resolve_coverage_target,
)

DATE = {"start": "2004-12-26", "end": "2004-12-26"}
CENTROID = {"centroid": {"lat": 3.3, "lon": 95.9}}


def test_valid_form1_coverage():
    result = build_api_coverage({"temporal": DATE, "spatial": CENTROID})
    assert result["temporalCoverage"] == {"startDate": "2004-12-26", "endDate": "2004-12-26"}
    # SDL expects [lon, lat] and an empty geometry if no polygon is given (B12, checked by import)
    assert result["spatialCoverage"] == {"geometry": {"coordinates": []}, "centroid": {"coordinates": [95.9, 3.3]}}


def test_polygon_stays_a_flat_point_list():
    # SDL rejects a GeoJSON-style extra level [[[lon, lat], ...]] (import test 28.11.2026)
    spatial = {"centroid": {"lat": 3.3, "lon": 95.9}, "polygon": "POLYGON((92 2, 98 2, 98 10, 92 10))"}
    coordinates = build_api_coverage({"spatial": spatial})["spatialCoverage"]["geometry"]["coordinates"]
    assert coordinates == [[92.0, 2.0], [98.0, 2.0], [98.0, 10.0], [92.0, 10.0], [92.0, 2.0]]


@pytest.mark.parametrize(
    "coverage, message",
    [
        ({"temporal": None}, "coverage.temporal must be a mapping"),                     # A9
        ({"spatial": {"centroid": {"lat": 3.3}}}, "needs both 'lat' and 'lon'"),         # A9
        ({"spatial": {"centroid": {"lat": "abc", "lon": 96}}}, "lat must be a number"),  # A9
        ({"spatial": {"centroid": {"lat": 3.3, "lon": 96},
                      "polygon": "POLYGON((92 2, 98 2, 92 2),(93 3, 94 3, 93 3))"}}, "holes"),
        ({"spatial": {"centroid": {"lat": 3.3, "lon": 96},
                      "polygon": "POLYGON((92 2, 98 2, 92 2))"}}, "3 different points"),
        ({"temporal": DATE, "spatail": CENTROID}, "unknown key\\(s\\) in coverage: spatail"),  # A10
        ({"temporal": {"start": "2004-12-26", "ende": "2004-12-26"}}, "ende"),           # A10
        ({"target": "all"}, "needs 'temporal' and/or 'spatial'"),                        # A11
    ],
)
def test_invalid_coverage_gives_readable_error(coverage, message):
    with pytest.raises(ValueError, match=message):
        build_api_coverage(coverage)


def test_misspelled_form1_key_gets_spelling_hint():
    # {"spatail": ...} has no form-1 key, so it looks like form 2 (A10)
    with pytest.raises(ValueError, match="check its spelling"):
        build_per_dataset_coverage({"spatail": CENTROID})


PATHS = ["README.md", "run1/notes.txt", "run2/notes.txt", "run1/fault.xdmf"]


@pytest.mark.parametrize(
    "target, expected",
    [
        ("all", set(PATHS)),
        ("README.md", {"README.md"}),              # unique file name
        ("run2/notes.txt", {"run2/notes.txt"}),    # exact path
        ("fault.xdmf", {"run1/fault.xdmf"}),       # unique name in a subfolder
    ],
)
def test_coverage_target(target, expected):
    assert resolve_coverage_target(target, PATHS) == expected


@pytest.mark.parametrize("target, message", [("notes.txt", "matches 2 datasets"), ("README.mdx", "matches no dataset")])
def test_ambiguous_or_unknown_target_stops(target, message):
    with pytest.raises(ValueError, match=message):
        resolve_coverage_target(target, PATHS)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("2011-03-11", date(2011, 3, 11)),
        (date(2011, 3, 11), date(2011, 3, 11)),
        ("2011-03-11T05:46:24Z", date(2011, 3, 11)),
        ("2011-03-11T23:46-05:00", date(2011, 3, 12)),       # converted to UTC (A12)
        (datetime(2011, 3, 11, 23, 46, tzinfo=timezone(timedelta(hours=-5))), date(2011, 3, 12)),
        (datetime(2011, 3, 11, 23, 46), date(2011, 3, 11)),  # no time zone counts as UTC
    ],
)
def test_dates_are_converted_to_utc(value, expected):
    assert _validate_date(value, "coverage.temporal.start") == expected
