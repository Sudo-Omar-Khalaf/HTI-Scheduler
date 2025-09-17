from __future__ import annotations

from app.models import CourseGroup, Session, UserRequest
from app.scheduler import sessions_conflict, coursegroups_conflict, generate_schedules


def cg(code: str, grp: str, slots):
    return CourseGroup(course_code=code, group_code=grp, sessions=[Session(**s) for s in slots])


def test_sessions_conflict_basic():
    a = Session(day="saturday", slot=1, span=2)
    b = Session(day="saturday", slot=2, span=1)
    c = Session(day="sunday", slot=2, span=1)
    assert sessions_conflict(a, b)
    assert not sessions_conflict(a, c)


def test_coursegroups_conflict():
    g1 = cg("EEC 101", "01", [{"day": "saturday", "slot": 1, "span": 2}])
    g2 = cg("EEC 101", "02", [{"day": "saturday", "slot": 3, "span": 1}])
    g3 = cg("EEC 102", "01", [{"day": "saturday", "slot": 2, "span": 1}])
    assert not coursegroups_conflict(g1, g2)
    assert coursegroups_conflict(g1, g3)


def test_generate_schedules_simple():
    g101_01 = cg("EEC 101", "01", [
        {"day": "saturday", "slot": 1, "span": 2},
        {"day": "monday", "slot": 5, "span": 1},
    ])
    g101_02 = cg("EEC 101", "02", [
        {"day": "saturday", "slot": 3, "span": 1},
        {"day": "monday", "slot": 5, "span": 1},
    ])
    g102_01 = cg("EEC 102", "01", [
        {"day": "saturday", "slot": 2, "span": 1},
    ])

    all_groups = [g101_01, g101_02, g102_01]
    req = UserRequest(
        desired_courses=["EEC 101", "EEC 102"],
        max_credits=6,
        credits_per_course={"EEC 101": 3, "EEC 102": 3},
        group_preferences={"EEC 101": ["02"]}
    )

    res = generate_schedules(all_groups, req, limit=10)
    assert res, "Should generate at least one schedule"
    # Best should include preferred group 02 if non-conflicting
    best = res[0].chosen
    assert any(g.course_code == "EEC 101" and g.group_code == "02" for g in best)
    assert res[0].total_credits <= 6
