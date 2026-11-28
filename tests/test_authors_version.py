"""Review step 2: author IDs and version (A4, A5, B11)."""
import pytest

from sdl_metadata_generator import normalize_author_ids, normalize_version, resolve_authors

AUTHORS_DB = {"36": {"givenName": "A"}, "82": {"givenName": "B"}}


@pytest.mark.parametrize(
    "value, expected",
    [
        (["36", "82"], ["36", "82"]),     # normal case
        ([36, 82], ["36", "82"]),         # unquoted IDs are read as numbers by yaml
        (36, ["36"]),                     # a single number
        ("36", ["36"]),                   # a single text
        (["36", "82", "36"], ["36", "82"]),  # duplicates are used once (B11)
    ],
)
def test_normalize_author_ids(value, expected):
    assert normalize_author_ids(value) == expected


@pytest.mark.parametrize("value", [[36.0], [True], [None], [{"id": 36}]])
def test_normalize_author_ids_rejects_invalid(value):
    with pytest.raises(ValueError, match="not valid"):
        normalize_author_ids(value)


def test_resolve_authors_keeps_order():
    assert resolve_authors(["82", "36"], AUTHORS_DB) == [{"givenName": "B"}, {"givenName": "A"}]


def test_resolve_authors_lists_all_unknown_ids():
    with pytest.raises(ValueError, match="99, 12"):
        resolve_authors(["36", "99", "12"], AUTHORS_DB)


@pytest.mark.parametrize("value, expected", [("1.0.0", "1.0.0"), ("1.10", "1.10"), (2, "2"), (0, "0")])
def test_normalize_version(value, expected):
    assert normalize_version(value) == expected


@pytest.mark.parametrize("value", [1.1, 1.0, True, None])
def test_normalize_version_rejects_numbers_with_decimals_and_others(value):
    # yaml reads an unquoted 1.10 as 1.1 - that cannot be undone
    with pytest.raises(ValueError, match="in quotes"):
        normalize_version(value)
