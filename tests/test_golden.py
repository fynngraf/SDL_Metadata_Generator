"""
The golden-file check as a pytest test: every fixture in tests/fixtures/
must produce exactly its reference output in tests/expected/.
Same logic as tests/check_golden.py, which can still be run on its own.
"""
import pytest

import check_golden

FIXTURES = sorted(p for p in check_golden.FIXTURES_DIR.iterdir() if p.is_dir())


@pytest.mark.parametrize("fixture", FIXTURES, ids=[p.name for p in FIXTURES])
def test_fixture_matches_reference(fixture):
    assert check_golden.check_fixture(fixture), "output differs from tests/expected - see the printed differences"
