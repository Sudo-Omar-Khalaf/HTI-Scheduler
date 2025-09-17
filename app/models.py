from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
try:  # pydantic v2
    from pydantic import field_validator as validator
except Exception:  # pydantic v1
    from pydantic import validator


class Day(str, Enum):
    saturday = "saturday"
    sunday = "sunday"
    monday = "monday"
    tuesday = "tuesday"
    wednesday = "wednesday"
    thursday = "thursday"
    friday = "friday"


class Session(BaseModel):
    day: Day = Field(..., description="Weekday in English, parsed from Arabic day labels")
    slot: int = Field(..., ge=1, le=8, description="Interval index 1..8")
    span: int = Field(1, ge=1, description="How many intervals this session spans")
    room: Optional[str] = Field(None, description="Room code if present, e.g., C505")
    raw: Optional[str] = Field(None, description="Raw cell text that produced this session")


class CourseGroup(BaseModel):
    course_code: str = Field(..., description="Canonical course code like 'EEC 101'")
    group_code: str = Field(..., description="Two-digit group identifier like '07'")
    sessions: List[Session] = Field(default_factory=list)

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "course_code": "EEC 101",
                    "group_code": "07",
                    "sessions": [
                        {"day": "saturday", "slot": 1, "span": 2, "room": "C505"},
                        {"day": "monday", "slot": 5, "span": 1}
                    ]
                }
            ]
        }


class UserRequest(BaseModel):
    desired_courses: List[str] = Field(..., description="List of desired course codes, e.g., ['EEC 101', 'EEC 102']")
    max_credits: int = Field(..., ge=0, description="Maximum eligible credits")
    # Map from course code to its credits
    credits_per_course: Dict[str, int] = Field(default_factory=dict)
    # Optional preferred groups per course, e.g., {"EEC 101": ["07", "08"]}
    group_preferences: Dict[str, List[str]] = Field(default_factory=dict)

    @validator("credits_per_course")
    def non_negative_credits(cls, v: Dict[str, int]):
        for k, val in v.items():
            if val < 0:
                raise ValueError(f"credits for {k} must be >= 0")
        return v

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "desired_courses": ["EEC 101", "EEC 102", "EEC 112"],
                    "max_credits": 18,
                    "credits_per_course": {"EEC 101": 3, "EEC 102": 3, "EEC 112": 2},
                    "group_preferences": {"EEC 101": ["07", "08"]}
                }
            ]
        }


class ScheduleCandidate(BaseModel):
    id: str
    selected: List[CourseGroup]
    total_credits: int
    omitted_courses: List[str] = Field(default_factory=list)
    score: float = 0.0

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "id": "sch_123",
                    "selected": [
                        {
                            "course_code": "EEC 101",
                            "group_code": "07",
                            "sessions": [
                                {"day": "saturday", "slot": 1, "span": 2},
                                {"day": "monday", "slot": 5, "span": 1}
                            ]
                        }
                    ],
                    "total_credits": 3,
                    "omitted_courses": ["EEC 112"],
                    "score": 0.8
                }
            ]
        }
