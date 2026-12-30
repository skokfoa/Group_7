"""F7 多條件最佳課表搜尋。

此模組只讀取 db，不會新增選課紀錄。它搜尋候選選修的組合，保留所有符合
必要條件的課表，並依可調整的偏好評分由高至低回傳。

Iteration 5C 整合 F8 與 F9：search_schedules 可選擇回溯或窮舉搜尋，並把教室間
移動時間和其他必要條件一起檢查；兩種搜尋的可行課表、分數和排序必須相同。
"""

from dataclasses import dataclass
from math import isfinite
from time import perf_counter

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


ALGORITHMS = ("backtracking", "exhaustive")


@dataclass(frozen=True)
class SearchReport:
    """一次搜尋的結果與統計。

    nodes 是進入的搜尋狀態數，包含起點；completed 為 False 代表逾時，
    此時 recommendations 只有已找到的部分課表。
    """

    recommendations: list[ScheduleRecommendation]
    nodes: int
    elapsed_seconds: float
    completed: bool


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


def _is_feasible(
    db: dict, courses: list[Course], blocked_slots: dict[str, set[int]], campus_graph: campus_map.Graph | None,
) -> bool:
    """檢查一份完整課表的名額、禁排時段、衝堂和移動時間（學分由呼叫端檢查）。"""
    if any(_is_full(db, course) or _is_blocked(course, blocked_slots) for course in courses):
        return False
    if _has_conflict(courses):
        return False
    return campus_graph is None or not campus_map.travel_problems(db, courses, campus_graph)


def search_schedules(
    db: dict,
    required_ids: list[str],
    elective_ids: list[str],
    min_credits: int,
    max_credits: int,
    blocked: dict[str, list[int]],
    preferences: dict | None = None,
    campus_graph: campus_map.Graph | None = None,
    algorithm: str = "backtracking",
    timeout_seconds: float | None = None,
) -> SearchReport:
    """用指定的演算法搜尋所有可行課表，依偏好分數排序，並回報搜尋統計。

    參數：
        db：全部資料
        required_ids、elective_ids：必修、候選選修的課程代號；重複的只算一次
        min_credits、max_credits：總學分下限、上限（包含）
        blocked：不可上課時段 {星期: [節次]}
        preferences：偏好課程與權重，見 score_schedule
        campus_graph：校園地圖；沒給時不檢查移動時間
        algorithm："backtracking"（回溯）或 "exhaustive"（窮舉）
        timeout_seconds：搜尋的秒數上限，不含找到課表後的計分與排序；None 是不限時

    回傳：
        SearchReport。必修全數納入，且學分、名額、禁排時段、衝堂、移動時間都符合才列入；
        分數相同時依課程代號排序。找不到課程或學分下限大於上限時沒有可行課表。
        algorithm 不是上述兩種，或 timeout_seconds 不是有限的非負數時 raise ValueError

    搜尋方式：
        兩種方法都逐門決定候選課「不選」或「選」。窮舉走完所有組合，最後才檢查條件；
        回溯在加入課程前就檢查，並在剩下的課全選也不到最低學分時停止。
        移動時間可以兩門一組先檢查：最短步行時間符合三角不等式，兩門課走不到時，
        在中間多排一門課也不會變成走得到，所以提早排除不會漏掉可行課表。

    對應需求：F7、F8、F9-03
    """
    if algorithm not in ALGORITHMS:
        raise ValueError(f"不支援的演算法：{algorithm}")
    if timeout_seconds is not None and (not isfinite(timeout_seconds) or timeout_seconds < 0):
        raise ValueError(f"時間上限必須是有限的非負數：{timeout_seconds}")

    started = perf_counter()
    required_ids = list(dict.fromkeys(required_ids))
    elective_ids = [course_id for course_id in dict.fromkeys(elective_ids) if course_id not in required_ids]
    all_ids = required_ids + elective_ids
    if min_credits > max_credits or any(course_id not in db["courses"] for course_id in all_ids):
        return SearchReport([], 0, perf_counter() - started, True)

    required = [db["courses"][course_id] for course_id in required_ids]
    electives = [db["courses"][course_id] for course_id in elective_ids]
    blocked_slots = {day: set(periods) for day, periods in blocked.items()}
    found: list[list[Course]] = []
    nodes = 0
    completed = True

    def enter_node() -> bool:
        nonlocal nodes, completed
        if completed and timeout_seconds is not None and perf_counter() - started >= timeout_seconds:
            completed = False
        if completed:
            nodes += 1
        return completed

    def visit_all(index: int, chosen: list[Course]) -> None:
        if not enter_node():
            return
        if index < len(electives):
            visit_all(index + 1, chosen)
            visit_all(index + 1, chosen + [electives[index]])
            return
        credits = sum(course.credit for course in chosen)
        if min_credits <= credits <= max_credits and _is_feasible(db, chosen, blocked_slots, campus_graph):
            found.append(chosen)

    def visit_pruned(index: int, chosen: list[Course], credits: int) -> None:
        if not enter_node():
            return
        if credits > max_credits or credits + remaining[index] < min_credits:
            return
        if index == len(electives):
            found.append(chosen)
            return
        visit_pruned(index + 1, chosen, credits)
        course = electives[index]
        if (
            course.course_id in usable
            and credits + course.credit <= max_credits
            and all((other.course_id, course.course_id) in compatible for other in chosen)
        ):
            visit_pruned(index + 1, chosen + [course], credits + course.credit)

    if algorithm == "exhaustive":
        visit_all(0, required)
    else:
        courses = required + electives
        usable = {course.course_id for course in courses if _is_feasible(db, [course], blocked_slots, None)}
        compatible = {
            (first.course_id, second.course_id)
            for position, first in enumerate(courses)
            for second in courses[position + 1:]
            if _is_feasible(db, [first, second], {}, campus_graph)
        }
        # remaining[i] 是第 i 門起所有候選課的學分總和
        remaining = [sum(course.credit for course in electives[i:]) for i in range(len(electives) + 1)]
        if all(course.course_id in usable for course in required) and all(
            (first.course_id, second.course_id) in compatible
            for position, first in enumerate(required)
            for second in required[position + 1:]
        ):
            visit_pruned(0, required, sum(course.credit for course in required))

    recommendations = []
    for chosen in found:
        chosen = sorted(chosen, key=lambda course: course.course_id)
        score, metrics = score_schedule(chosen, preferences)
        recommendations.append(
            ScheduleRecommendation(tuple(chosen), sum(course.credit for course in chosen), score, metrics)
        )
    recommendations.sort(key=lambda result: (-result.score, tuple(course.course_id for course in result.courses)))
    return SearchReport(recommendations, nodes, perf_counter() - started, completed)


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

    參數與限制和 search_schedules 相同；固定使用回溯搜尋、不限時，只回傳課表清單。
    提供 campus_graph 時，另外排除休息時間不足以步行到下一間教室的課表。
    """
    return search_schedules(
        db, required_ids, elective_ids, min_credits, max_credits, blocked, preferences, campus_graph,
    ).recommendations


def explain_travel(
    db: dict, recommendations: list[ScheduleRecommendation], campus_graph: campus_map.Graph,
) -> list[tuple[ScheduleRecommendation, list[str]]]:
    """從沒有檢查移動時間的搜尋結果中，挑出走不到的課表並附上原因；順序不變。"""
    checked = (
        (result, campus_map.travel_problems(db, list(result.courses), campus_graph))
        for result in recommendations
    )
    return [(result, problems) for result, problems in checked if problems]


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
    return explain_travel(db, candidates, campus_graph)
