from __future__ import annotations

from typing import List
from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel

from .models import CourseGroup, UserRequest, ScheduleCandidate
from .parser import parse_excel
from .scheduler import generate_schedules
from .exporter import export_schedule_to_csv, export_schedule_to_xlsx

router = APIRouter(prefix="/api")


@router.post("/upload", response_model=List[CourseGroup])
async def upload_timetable(file: UploadFile = File(...)):
    if not file.filename.lower().endswith((".xlsx", ".xlsm", ".xls")):
        raise HTTPException(status_code=400, detail="Please upload an Excel file")
    # Save to a temp file then parse
    import tempfile
    import shutil

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name
    try:
        groups = parse_excel(tmp_path)
        if not groups:
            raise HTTPException(status_code=422, detail="Could not parse any course groups from the sheet")
        return groups
    finally:
        try:
            import os
            os.unlink(tmp_path)
        except Exception:
            pass


class GenerateRequest(BaseModel):
    req: UserRequest
    groups: List[CourseGroup]


@router.post("/generate", response_model=List[ScheduleCandidate])
async def generate(payload: GenerateRequest):
    scored = generate_schedules(payload.groups, payload.req, limit=50)
    # Assign simple IDs
    payload_out: List[ScheduleCandidate] = []
    for i, sc in enumerate(scored, start=1):
        payload_out.append(ScheduleCandidate(
            id=f"sch_{i}",
            selected=sc.chosen,
            total_credits=sc.total_credits,
            omitted_courses=sc.omitted,
            score=sc.score
        ))
    return payload_out


@router.post("/schedule/export/xlsx")
async def export_xlsx(schedule: ScheduleCandidate):
    data = export_schedule_to_xlsx(schedule.selected)
    from fastapi.responses import Response
    return Response(content=data, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={
        'Content-Disposition': 'attachment; filename="schedule.xlsx"'
    })


@router.post("/schedule/export/csv")
async def export_csv(schedule: ScheduleCandidate):
    text = export_schedule_to_csv(schedule.selected)
    from fastapi.responses import Response
    return Response(content=text, media_type='text/csv', headers={
        'Content-Disposition': 'attachment; filename="schedule.csv"'
    })
