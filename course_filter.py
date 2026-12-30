"""F5 課程篩選與條件可行性檢查。"""

from data_formats import Course
import manage_courses
import time_rules


def _unavailable_reasons(db: dict, course: Course, blocked: dict[str, list[int]], days: list[str]) -> list[str]:
    """列出一門課不能成為候選課程的原因；可以選時是 []。days 是空清單代表不限星期。"""
    reasons = []
    enrolled = manage_courses.count_enrolled(db, course.course_id)
    if enrolled >= course.students_limit:
        reasons.append(f"已額滿 {enrolled}/{course.students_limit}")
    for day, periods in time_rules.find_conflicts(course.schedule, blocked).items():
        reasons.append(f"不可上課時段：{time_rules.slot_text(day, periods)}")
    if days:
        other_days = [time_rules.day_to_text(day) for day in sorted(course.schedule) if day not in days]
        if other_days:
            reasons.append(f"不在偏好星期：{'、'.join(other_days)}")
    return reasons


def filter_courses(
    db: dict,
    wanted: list[str],
    required: list[str],
    min_credits: int,
    max_credits: int,
    blocked: dict[str, list[int]],
    days: list[str],
) -> tuple[list[Course], list[str]]:
    """依學生條件篩選課程，並回報無法滿足的條件。

    必修課程不受偏好星期限制；希望修習的課程必須符合偏好星期。
    候選課程會去除重複項目並依課程代號排序。課程之間的衝堂不在此檢查。

    Args:
        db: 包含 ``courses`` 和 ``enrollments`` 的資料庫。
        wanted: 希望修習的課程代號。
        required: 必修課程代號。
        min_credits: 最低學分。
        max_credits: 最高學分。
        blocked: 不可上課時段，格式同 Course.schedule。
        days: 偏好上課星期；空清單代表不限。

    Returns:
        (候選課程, 問題清單)。候選課程包含指定的必修課程，以及 DB 中所有符合名額、時段和星期條件的課程。
    """
    courses_by_id: dict[str, Course] = db["courses"]
    required_ids = list(dict.fromkeys(required))
    wanted_ids = list(dict.fromkeys(wanted))
    errors: list[str] = []

    for course_id in dict.fromkeys(required_ids + wanted_ids):
        if course_id not in courses_by_id:
            errors.append(f"找不到課程：{course_id}")

    if min_credits > max_credits:
        errors.append(f"最低學分大於最高學分：{min_credits} > {max_credits}")

    required_credits = sum(
        courses_by_id[course_id].credit
        for course_id in required_ids
        if course_id in courses_by_id
    )
    candidates: dict[str, Course] = {}

    for course_id in required_ids:
        course = courses_by_id.get(course_id)
        if course is None:
            continue
        # 必修課程不受偏好星期限制
        if not _unavailable_reasons(db, course, blocked, []):
            candidates[course_id] = course
        if manage_courses.count_enrolled(db, course_id) >= course.students_limit:
            errors.append(f"必修課程已額滿：{course.course_id} {course.course_name}")
        for day, periods in time_rules.find_conflicts(course.schedule, blocked).items():
            errors.append(
                f"必修課程在不可上課時段：{time_rules.slot_text(day, periods)}，"
                f"{course.course_id} {course.course_name}"
            )

    # 希望課程和其他課程的條件相同：名額、時段和偏好星期都要符合
    for course_id, course in courses_by_id.items():
        if course_id not in required_ids and not _unavailable_reasons(db, course, blocked, days):
            candidates[course_id] = course

    if required_credits > max_credits:
        errors.append(
            f"必修課程共 {required_credits} 學分，超過最高學分 {max_credits}"
        )

    result = [candidates[course_id] for course_id in sorted(candidates)]
    candidate_credits = sum(course.credit for course in result)
    if candidate_credits < min_credits:
        errors.append(
            f"候選課程共 {candidate_credits} 學分，未達最低學分 {min_credits}"
        )

    return result, errors


def explain_wanted(
    db: dict, wanted: list[str], required: list[str], blocked: dict[str, list[int]], days: list[str],
) -> list[str]:
    """說明哪些希望修習的課程沒有列入候選，以及全部原因。

    參數和 filter_courses 相同。必修和找不到的課程已由 filter_courses 說明，這裡不列出。

    回傳：
        例如 ["FX100 投資理財概論：已額滿 15/15；不可上課時段：星期二第 1 節"]；全部都有列入時是 []

    對應需求：F5
    """
    lines = []
    for course_id in dict.fromkeys(wanted):
        course = db["courses"].get(course_id)
        if course is None or course_id in required:
            continue
        reasons = _unavailable_reasons(db, course, blocked, days)
        if reasons:
            lines.append(f"{course.course_id} {course.course_name}：{'；'.join(reasons)}")
    return lines
