from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .models import CourseGroup, Session, UserRequest


# ---------- Conflict checking ----------

def sessions_conflict(a: Session, b: Session) -> bool:
    if a.day != b.day:
        return False
    # Intervals overlap if ranges [slot, slot+span) intersect
    a_start = a.slot
    a_end = a.slot + max(1, a.span)  # exclusive
    b_start = b.slot
    b_end = b.slot + max(1, b.span)
    return not (a_end <= b_start or b_end <= a_start)


def coursegroups_conflict(g1: CourseGroup, g2: CourseGroup) -> bool:
    for s1 in g1.sessions:
        for s2 in g2.sessions:
            if sessions_conflict(s1, s2):
                return True
    return False


# ---------- Schedule generation (backtracking) ----------

@dataclass
class ScoredCandidate:
    chosen: List[CourseGroup]
    total_credits: int
    omitted: List[str]
    score: float


def _score_candidate(cands: List[CourseGroup], req: UserRequest) -> Tuple[int, List[str], float]:
    # credits
    credits = sum(req.credits_per_course.get(c.course_code, 0) for c in cands)
    desired_set = set(req.desired_courses)
    chosen_courses = {c.course_code for c in cands}
    omitted = sorted(list(desired_set - chosen_courses))

    # preference boost
    pref_hits = 0
    total_prefs = 0
    for cg in cands:
        prefs = req.group_preferences.get(cg.course_code, [])
        if prefs:
            total_prefs += 1
            if cg.group_code in prefs:
                pref_hits += 1
    pref_ratio = (pref_hits / total_prefs) if total_prefs else 1.0

    # fewer omissions better, higher credits better, then preference ratio
    score = credits * 10 - len(omitted) * 100 + pref_ratio
    return credits, omitted, score


def generate_schedules(all_groups: List[CourseGroup], req: UserRequest, limit: int = 50) -> List[ScoredCandidate]:
    # Filter groups to only desired courses
    groups_per_course: Dict[str, List[CourseGroup]] = {}
    for g in all_groups:
        if g.course_code in req.desired_courses:
            groups_per_course.setdefault(g.course_code, []).append(g)

    # Sort courses: ones with more sessions first to prune earlier
    course_order = sorted(groups_per_course.keys(), key=lambda c: -max((len(g.sessions) for g in groups_per_course[c]), default=0))

    best: List[ScoredCandidate] = []

    def backtrack(i: int, chosen: List[CourseGroup]):
        nonlocal best
        if len(best) >= limit:
            return
        if i >= len(course_order):
            # compute score and accept if credits within limit
            credits, omitted, score = _score_candidate(chosen, req)
            if credits <= req.max_credits:
                best.append(ScoredCandidate(chosen[:], credits, omitted, score))
            return

        course = course_order[i]
        # Option 1: omit course
        backtrack(i + 1, chosen)

        # Option 2: try each group
        for g in groups_per_course.get(course, []):
            # Prune by group preference if provided (optional but helpful)
            prefs = req.group_preferences.get(course)
            if prefs and g.group_code not in prefs:
                pass  # still allow, but can prioritize preferred later via score

            # Check conflicts
            conflict = False
            for already in chosen:
                if coursegroups_conflict(g, already):
                    conflict = True
                    break
            if conflict:
                continue

            # Credits pruning: optimistic bound - add all remaining max credits
            cur_credits = sum(req.credits_per_course.get(c.course_code, 0) for c in chosen)
            g_credit = req.credits_per_course.get(g.course_code, 0)
            # if even with this group we exceed max, skip
            if cur_credits + g_credit > req.max_credits:
                continue

            chosen.append(g)
            backtrack(i + 1, chosen)
            chosen.pop()

    backtrack(0, [])
    # Rank by score desc, then credits desc, then fewest omissions
    best.sort(key=lambda x: (-x.score, -x.total_credits, len(x.omitted)))
    return best[:limit]
