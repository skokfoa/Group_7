"""F7 多條件最佳課表搜尋。

此模組只讀取 db，不會新增選課紀錄。它列舉候選選修的組合，保留所有符合
必要條件的課表，並依可調整的偏好評分由高至低回傳。
"""

from dataclasses import dataclass
from itertools import combinations

from data_formats import Course
import campus_map
import manage_courses


DEFAULT_WEIGHTS = {
    "campus_days": 3,
    "gaps": 2,
    "early": 3,
    "compact": 1,
    "preferred_courses": 4,
}


@dataclass(frozen=True)
class ScheduleRecommendation:
    """一個可行課表及其評分資料。"""

    courses: tuple[Course, ...]
    credits: int
    score: float
    metrics: dict[str, int | float]


def _slots(courses: list[Course]) -> dict[str, set[int]]:
    """將課程時段合併為方便檢查與評分的集合。"""
    occupied: dict[str, set[int]] = {}
    for course in courses:
        for day, periods in course.schedule.items():
            occupied.setdefault(day, set()).update(periods)
    return occupied


def _has_conflict(courses: list[Course]) -> bool:
    occupied: dict[str, set[int]] = {}
    for course in courses:
        for day, periods in course.schedule.items():
            used = occupied.setdefault(day, set())
            if used.intersection(periods):
                return True
            used.update(periods)
    return False


def _is_full(db: dict, course: Course) -> bool:
    return manage_courses.count_enrolled(db, course.course_id) >= course.students_limit


def _is_blocked(course: Course, blocked_slots: dict[str, set[int]]) -> bool:
    """判斷課程是否占用任一不可上課時段。"""
    return any(
        set(periods).intersection(blocked_slots.get(day, set()))
        for day, periods in course.schedule.items()
    )


def schedule_metrics(courses: list[Course], preferred_courses: list[str] | None = None) -> dict[str, int | float]:
    """計算 F7 評分使用的指標。

    early_slots 是第 1 節課的數量；gaps 是每天第一堂到最後一堂之間的空節；
    compact_pairs 是同一天相鄰的已占用節次對數；preferred_ratio 是所選課程中偏好
    課程的比例（沒有選課時為 0）。
    """
    occupied = _slots(courses)
    gaps = 0
    compact_pairs = 0
    for periods in occupied.values():
        if periods:
            gaps += max(periods) - min(periods) + 1 - len(periods)
            compact_pairs += sum(period + 1 in periods for period in periods)
    preferred = set(preferred_courses or [])
    preferred_count = sum(course.course_id in preferred for course in courses)
    return {
        "campus_days": len(occupied),
        "gaps": gaps,
        "early_slots": sum(1 in periods for periods in occupied.values() if 1 in periods),
        "compact_pairs": compact_pairs,
        "preferred_ratio": preferred_count / len(courses) if courses else 0,
    }


def score_schedule(courses: list[Course], preferences: dict | None = None) -> tuple[float, dict[str, int | float]]:
    """依偏好計算分數；分數越高，推薦順序越前面。

    preferences 可提供 preferred_courses（課程代號清單）及 weights。weights 的預設值是
    到校天數 3、空堂 2、早八 3、相鄰課節 1、偏好課程比例 4；前三項是扣分，後兩項加分。
    """
    preferences = preferences or {}
    weights = DEFAULT_WEIGHTS | preferences.get("weights", {})
    metrics = schedule_metrics(courses, preferences.get("preferred_courses", []))
    score = (
        -weights["campus_days"] * metrics["campus_days"]
        -weights["gaps"] * metrics["gaps"]
        -weights["early"] * metrics["early_slots"]
        +weights["compact"] * metrics["compact_pairs"]
        +weights["preferred_courses"] * metrics["preferred_ratio"]
    )
    return score, metrics


def search_best_schedules(
    db: dict,
    required_ids: list[str],
    elective_ids: list[str],
    min_credits: int,
    max_credits: int,
    blocked: dict[str, list[int]],
    preferences: dict | None = None,
    campus_graph: campus_map.Graph | None = None,
) -> list[ScheduleRecommendation]:
    """搜尋所有符合 F7 必要條件的課表，並按偏好分數排序。

    必要條件：必修全數納入、總學分介於 min_credits 與 max_credits、課程未額滿、
    不與其他課衝堂、且不占用 blocked 的時段。找不到課程、上下限無效或必修課不符合
    必要條件時，回傳空清單。輸出相同分數時依課程代號排序，結果穩定可測試。

    campus_graph（Iteration 5B，F9 整合）：提供校園地圖時，另外排除同一天相鄰兩堂課
    下課休息時間不足以步行到下一間教室的課表（規則見 campus_map.travel_problems）；
    不提供時行為與 Iteration 4 相同。
    """
    if min_credits > max_credits:
        return []
    required_ids = list(dict.fromkeys(required_ids))
    elective_ids = [course_id for course_id in dict.fromkeys(elective_ids) if course_id not in required_ids]
    all_ids = required_ids + elective_ids
    if any(course_id not in db["courses"] for course_id in all_ids):
        return []

    required = [db["courses"][course_id] for course_id in required_ids]
    blocked_slots = {day: set(periods) for day, periods in blocked.items()}
    if _has_conflict(required) or any(_is_full(db, course) for course in required):
        return []
    if any(_is_blocked(course, blocked_slots) for course in required):
        return []

    electives = [
        db["courses"][course_id]
        for course_id in elective_ids
        if not _is_full(db, db["courses"][course_id])
        and not _is_blocked(db["courses"][course_id], blocked_slots)
    ]
    results: list[ScheduleRecommendation] = []
    for size in range(len(electives) + 1):
        for subset in combinations(electives, size):
            courses = required + list(subset)
            credits = sum(course.credit for course in courses)
            if credits < min_credits or credits > max_credits or _has_conflict(courses):
                continue
            if campus_graph is not None and campus_map.travel_problems(db, courses, campus_graph):
                continue
            courses.sort(key=lambda course: course.course_id)
            score, metrics = score_schedule(courses, preferences)
            results.append(ScheduleRecommendation(tuple(courses), credits, score, metrics))
    return sorted(results, key=lambda result: (-result.score, tuple(course.course_id for course in result.courses)))


def travel_rejections(
    db: dict,
    required_ids: list[str],
    elective_ids: list[str],
    min_credits: int,
    max_credits: int,
    blocked: dict[str, list[int]],
    preferences: dict | None,
    campus_graph: campus_map.Graph,
) -> list[tuple[ScheduleRecommendation, list[str]]]:
    """列出只因移動時間不足而不可行的課表及原因（F9-03）。

    參數與 search_best_schedules 相同。回傳 [(課表, 原因清單)]，依評分由高到低；
    其他必要條件就不符合的課表不列入，沒有這類課表時是 []。
    """
    candidates = search_best_schedules(
        db, required_ids, elective_ids, min_credits, max_credits, blocked, preferences,
    )
    checked = (
        (result, campus_map.travel_problems(db, list(result.courses), campus_graph))
        for result in candidates
    )
    return [(result, problems) for result, problems in checked if problems]
