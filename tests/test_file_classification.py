"""Review steps 4b and 5: file format, hidden files (A7, B2, B6, B7). File types: see test_descriptions.py."""
from collections import Counter
from pathlib import Path

import pytest

from file_format_lookup import NO_EXTENSION_FORMAT, get_file_format
from sdl_metadata_generator import is_excluded

FORMAT_MAP = {"par": "PAR", "h5": "HDF5"}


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
