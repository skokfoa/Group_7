"""F5 課程篩選與條件可行性檢查。"""

from data_formats import Course, Enrollment
import time_rules


def _enrolled_count(db: dict, course_id: str) -> int:
    """計算指定課程的選課人數，使用完整代號比對。"""
    return sum(
        1 for enrollment in db["enrollments"]
        if enrollment.course_id == course_id
    )


def _conflict_slots(course: Course, blocked: dict[str, list[int]]) -> dict[str, list[int]]:
    """回傳課程與不可上課時段的交集。"""
    return time_rules.find_conflicts(course.schedule, blocked)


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
    preferred_days = set(days)
    candidates: dict[str, Course] = {}

    for course_id in required_ids:
        course = courses_by_id.get(course_id)
        if course is None:
            continue

        has_seats = (
            _enrolled_count(db, course_id) < course.students_limit
        )
        conflicts = _conflict_slots(course, blocked)
        if not has_seats:
            errors.append(
                f"必修課程已額滿：{course.course_id} {course.course_name}"
            )
        if conflicts:
            for day in sorted(conflicts):
                slot = time_rules.slot_text(day, conflicts[day])
                errors.append(
                    f"必修課程在不可上課時段：{slot}，"
                    f"{course.course_id} {course.course_name}"
                )
        if has_seats and not conflicts:
            candidates[course_id] = course

    for course_id in wanted_ids:
        course = courses_by_id.get(course_id)
        if course is None or course_id in candidates:
            continue

        has_seats = (
            _enrolled_count(db, course_id) < course.students_limit
        )
        matches_days = not days or all(
            day in preferred_days for day in course.schedule
        )
        if (
            has_seats
            and not _conflict_slots(course, blocked)
            and matches_days
        ):
            candidates[course_id] = course

    # 從 DB 中補入所有同時符合名額、時段與星期條件的課程。
    for course_id in sorted(courses_by_id):
        course = courses_by_id[course_id]
        if course_id in candidates:
            continue

        has_seats = _enrolled_count(db, course_id) < course.students_limit
        matches_days = not days or all(
            day in preferred_days for day in course.schedule
        )
        if has_seats and not _conflict_slots(course, blocked) and matches_days:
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


def _run_acceptance_scenarios() -> None:
    """執行五種 F5 驗收情境；成功時不輸出內容。"""
    def course(
        course_id: str,
        credit: int,
        day: str,
        period: int,
        limit: int = 10,
    ) -> Course:
        return Course(
            course_id, course_id, credit, False, "教師", limit, "R101",
            {day: [period]},
        )

    def db_with(
        *items: Course,
        enrollments: list | None = None,
    ) -> dict:
        return {
            "courses": {item.course_id: item for item in items},
            "enrollments": enrollments or [],
        }

    # 1. 必修與符合星期偏好的希望課程都納入；不符偏好的課程排除。
    required = course("A101", 3, "1", 1)
    wanted_course = course("B101", 2, "2", 2)
    other_day = course("C101", 3, "3", 3)
    result, errors = filter_courses(
        db_with(required, wanted_course, other_day),
        ["B101", "C101", "MISSING"], ["A101"], 5, 9, {}, ["1", "2"],
    )
    assert [item.course_id for item in result] == ["A101", "B101"]
    assert errors == ["找不到課程：MISSING"]

    # 2. 最低學分高於最高學分時，仍回報其他可行性問題。
    result, errors = filter_courses(
        db_with(required), [], ["A101"], 9, 6, {"1": [1]}, [],
    )
    assert result == []
    assert errors == [
        "最低學分大於最高學分：9 > 6",
        "必修課程在不可上課時段：星期一第 1 節，A101 A101",
        "候選課程共 0 學分，未達最低學分 9",
    ]

    # 3. 額滿必修不得成為候選課程。
    full_course = course("A102", 3, "1", 1, limit=1)
    result, errors = filter_courses(
        db_with(
            full_course,
            enrollments=[Enrollment("S001", "A102")],
        ),
        [], ["A102"], 0, 6, {}, [],
    )
    assert result == []
    assert errors == ["必修課程已額滿：A102 A102"]

    # 4. 必修時段與不可上課時段重疊時，列出格式化後的時段。
    conflict_course = course("A103", 3, "2", 3)
    result, errors = filter_courses(
        db_with(conflict_course), [], ["A103"], 0, 6, {"2": [3]}, [],
    )
    assert result == []
    assert errors == [
        "必修課程在不可上課時段：星期二第 3 節，A103 A103"
    ]

    # 5. 可選候選課程總學分不足時，回報未達最低學分。
    result, errors = filter_courses(
        db_with(wanted_course), ["B101"], [], 6, 9, {}, ["2"],
    )
    assert [item.course_id for item in result] == ["B101"]
    assert errors == ["候選課程共 2 學分，未達最低學分 6"]


if __name__ == "__main__":
    _run_acceptance_scenarios()
