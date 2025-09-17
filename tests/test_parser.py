from __future__ import annotations

from pathlib import Path
import os
import pytest

from app.parser import parse_excel


def test_parse_excel_runs(tmp_path):
    candidates = list(Path('.').glob('*.xlsx'))
    if not candidates:
        return
    file_path = candidates[0]
    # Skip if the file is large to keep unit tests fast
    try:
        size = os.path.getsize(file_path)
        if size > 2_000_000:  # > ~2MB
            pytest.skip("Skipping heavy Excel parse in unit test")
    except Exception:
        pass

    groups = parse_excel(str(file_path))
    assert isinstance(groups, list)
