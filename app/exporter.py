from __future__ import annotations

from io import BytesIO, StringIO
from typing import Iterable, List
import csv

import xlsxwriter

from .models import CourseGroup, Session


def export_schedule_to_csv(groups: List[CourseGroup]) -> str:
    # CSV with columns: Day, Slot, Span, Course, Group, Room
    output_rows = [["Day", "Slot", "Span", "Course", "Group", "Room"]]
    for g in groups:
        for s in g.sessions:
            output_rows.append([s.day.value, s.slot, s.span, g.course_code, g.group_code, s.room or ""]) 
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerows(output_rows)
    return buf.getvalue()


essential_days = ["saturday", "sunday", "monday", "tuesday", "wednesday"]


def export_schedule_to_xlsx(groups: List[CourseGroup]) -> bytes:
    # Build a 5x8 grid with merged spans
    by_day_slot = {}
    for g in groups:
        for s in g.sessions:
            by_day_slot.setdefault((s.day.value, s.slot), []).append((g, s))

    buf = BytesIO()
    wb = xlsxwriter.Workbook(buf, {'in_memory': True})
    ws = wb.add_worksheet('Schedule')

    # headers
    ws.write(0, 0, "Day/Slot")
    for i in range(1, 9):
        ws.write(0, i, i)

    day_to_row = {d: idx + 1 for idx, d in enumerate(essential_days)}
    for day, r in day_to_row.items():
        ws.write(r, 0, day)

    cell_format = wb.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1})

    for day, r in day_to_row.items():
        for slot in range(1, 9):
            key = (day, slot)
            entries = by_day_slot.get(key, [])
            if not entries:
                continue
            # Take the first entry label; merged spans if span > 1
            g, s = entries[0]
            label = f"{g.course_code} G{g.group_code}"
            if s.room:
                label += f" ({s.room})"
            c = slot
            span = max(1, s.span)
            end_col = min(8, c + span - 1)
            if span > 1:
                ws.merge_range(r, c, r, end_col, label, cell_format)
            else:
                ws.write(r, c, label, cell_format)

    wb.close()
    return buf.getvalue()
