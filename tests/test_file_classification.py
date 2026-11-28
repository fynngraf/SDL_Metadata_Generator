"""Review steps 3, 4b and 5: file type, file format, hidden files (A6, A7, B2, B6, B7)."""
from collections import Counter
from pathlib import Path

import pytest

from file_format_lookup import NO_EXTENSION_FORMAT, get_file_format
from file_type_lookup import FALLBACK_TYPE, get_file_type, get_file_type_by_path
from sdl_metadata_generator import is_excluded

PATH_MAP = {"input": "input", "output": "output", "receiver": "output", "fault": "output"}
TYPE_MAP = {"par": "input", "h5": "output", "csv": {"type": "product", "override_path": True}}
FORMAT_MAP = {"par": "PAR", "h5": "HDF5"}


@pytest.mark.parametrize(
    "folder, expected",
    [
        ("J1/output", "output"),
        ("J1/outputs", "output"),
        ("Phi03_scen6_32911609/output_scen6_normal", "output"),
        ("run/normal_output", "output"),
        ("J1/faults", "output"),
        ("receivers", "output"),
        ("inputfiles", "input"),
        ("default_setup", None),     # "fault" must not match inside "default" (A6)
        ("J1/logoutput", None),      # "output" must not match inside a word
        ("J1", None),
        (".", None),                 # files directly in the experiment folder
    ],
)
def test_path_keywords_match_word_starts(folder, expected):
    assert get_file_type_by_path(folder, PATH_MAP) == expected


def test_override_path_wins_over_path_keyword():
    assert get_file_type("a.csv", "J1/output", TYPE_MAP, PATH_MAP) == "product"


def test_path_keyword_wins_over_extension():
    assert get_file_type("a.par", "J1/output", TYPE_MAP, PATH_MAP) == "output"


def test_unknown_extension_gets_fallback_type_and_is_counted():
    unknown = Counter()
    assert get_file_type("a.zip", "J1", TYPE_MAP, PATH_MAP, unknown) == FALLBACK_TYPE
    assert get_file_type("b.zip", "J1", TYPE_MAP, PATH_MAP, unknown) == FALLBACK_TYPE
    assert unknown == {"zip": 2}


@pytest.mark.parametrize(
    "file_name, expected",
    [
        ("parameters.par", "PAR"),
        ("mesh.puml.h5", "HDF5"),            # only the last extension counts (B7)
        ("archive.tar.gz", "GZ"),            # unknown -> extension in capitals
        ("Makefile", NO_EXTENSION_FORMAT),   # no extension -> UNKNOWN (B7)
        ("job_32829263", NO_EXTENSION_FORMAT),
    ],
)
def test_file_format(file_name, expected):
    assert get_file_format(file_name, FORMAT_MAP) == expected


def test_unknown_formats_are_counted_with_empty_key_for_no_extension():
    unknown = Counter()
    for name in ["a.zip", "b.zip", "Makefile"]:
        get_file_format(name, FORMAT_MAP, unknown)
    assert unknown == {"zip": 2, "": 1}


@pytest.mark.parametrize(
    "path, excluded",
    [
        (".git", True),
        (".git/hooks/pre-commit.sample", True),
        (".DS_Store", True),
        ("J1/.idea/misc.xml", True),
        ("desktop.ini", True),
        ("J1/Thumbs.db", True),
        ("J1/__pycache__/x.pyc", True),
        ("J1/output/fault.xdmf", False),
        ("README.md", False),
    ],
)
def test_hidden_and_system_files_are_excluded(path, excluded):
    assert is_excluded(Path(path)) == excluded
