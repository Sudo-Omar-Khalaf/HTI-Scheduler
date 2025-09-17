from __future__ import annotations

from app.models import CourseGroup, Session
from app.exporter import export_schedule_to_csv, export_schedule_to_xlsx


def test_export_csv_and_xlsx_bytes():
    g = CourseGroup(
        course_code="EEC 101",
        group_code="01",
        sessions=[Session(day="saturday", slot=1, span=2, room="C505")]
    )
    csv_text = export_schedule_to_csv([g])
    assert isinstance(csv_text, str)
    assert 'EEC 101' in csv_text
    xlsx_bytes = export_schedule_to_xlsx([g])
    assert isinstance(xlsx_bytes, (bytes, bytearray))
    assert len(xlsx_bytes) > 0
