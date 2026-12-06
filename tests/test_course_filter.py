import pytest

from course_filter import filter_courses
from data_formats import Course, Enrollment, empty_db


def make_course(
    course_id: str,
    credit: int = 3,
    schedule: dict[str, list[int]] | None = None,
    limit: int = 10,
) -> Course:
    return Course(
        course_id,
        course_id,
        credit,
        False,
        "教師",
        limit,
        "R101",
        schedule or {"1": [1]},
    )


def make_db(*courses: Course, enrollments: list[Enrollment] | None = None) -> dict:
    db = empty_db()
    db["courses"] = {course.course_id: course for course in courses}
    db["enrollments"] = enrollments or []
    return db


def test_required_and_wanted_courses_are_filtered_by_conditions():
    required = make_course("A101", 3, {"1": [1]})
    wanted = make_course("B101", 2, {"2": [2]})
    wrong_day = make_course("C101", 3, {"3": [3]})

    result, errors = filter_courses(
        make_db(required, wanted, wrong_day),
        ["B101", "C101", "MISSING"],
        ["A101"],
        5,
        9,
        {},
        ["1", "2"],
    )

    assert [course.course_id for course in result] == ["A101", "B101"]
    assert errors == ["找不到課程：MISSING"]


def test_required_course_ignores_preferred_days_but_still_checks_seats_and_conflicts():
    required = make_course("A101", 3, {"3": [4]})

    result, errors = filter_courses(
        make_db(required),
        [],
        ["A101"],
        3,
        6,
        {"3": [4]},
        ["1", "2"],
    )

    assert result == []
    assert errors == [
        "必修課程在不可上課時段：星期三第 4 節，A101 A101",
        "候選課程共 0 學分，未達最低學分 3",
    ]


def test_full_required_course_is_not_a_candidate():
    full = make_course("A102", 3, limit=1)

    result, errors = filter_courses(
        make_db(full, enrollments=[Enrollment("S001", "A102")]),
        [],
        ["A102"],
        0,
        6,
        {},
        [],
    )

    assert result == []
    assert errors == ["必修課程已額滿：A102 A102"]


def test_full_and_conflicting_optional_courses_are_excluded():
    full = make_course("B101", 2, {"1": [1]}, limit=1)
    conflicting = make_course("C101", 2, {"2": [3]})
    eligible = make_course("D101", 2, {"4": [5]})

    result, errors = filter_courses(
        make_db(
            full,
            conflicting,
            eligible,
            enrollments=[Enrollment("S001", "B101")],
        ),
        ["B101", "C101", "D101"],
        [],
        2,
        6,
        {"2": [3]},
        [],
    )

    assert [course.course_id for course in result] == ["D101"]
    assert errors == []


def test_duplicate_course_ids_are_deduplicated_in_errors():
    result, errors = filter_courses(
        make_db(),
        ["MISSING", "MISSING"],
        ["MISSING", "MISSING"],
        0,
        6,
        {},
        [],
    )

    assert result == []
    assert errors == ["找不到課程：MISSING"]


def test_credit_range_is_inclusive_and_exact_minimum_satisfies_condition():
    course = make_course("A101", 3)

    result, errors = filter_courses(
        make_db(course),
        ["A101"],
        [],
        3,
        3,
        {},
        [],
    )

    assert [item.course_id for item in result] == ["A101"]
    assert errors == []


def test_invalid_credit_range_reports_other_feasibility_errors():
    course = make_course("A101", 3)

    result, errors = filter_courses(
        make_db(course),
        [],
        ["A101"],
        9,
        6,
        {"1": [1]},
        [],
    )

    assert result == []
    assert errors == [
        "最低學分大於最高學分：9 > 6",
        "必修課程在不可上課時段：星期一第 1 節，A101 A101",
        "候選課程共 0 學分，未達最低學分 9",
    ]


def test_required_credits_over_max_are_reported_after_candidate_generation():
    course = make_course("A101", 7)

    result, errors = filter_courses(
        make_db(course),
        [],
        ["A101"],
        0,
        6,
        {},
        [],
    )

    assert [item.course_id for item in result] == ["A101"]
    assert errors == ["必修課程共 7 學分，超過最高學分 6"]


@pytest.mark.parametrize(
    ("days", "schedule", "included"),
    [
        ([], {"1": [1], "3": [3]}, True),
        (["1", "3"], {"1": [1], "3": [3]}, True),
        (["1"], {"1": [1], "3": [3]}, False),
        (["2"], {"1": [1]}, False),
    ],
)
def test_wanted_course_must_match_every_preferred_day(
    days: list[str],
    schedule: dict[str, list[int]],
    included: bool,
):
    course = make_course("B101", 2, schedule)

    result, _ = filter_courses(
        make_db(course),
        ["B101"],
        [],
        0,
        6,
        {},
        days,
    )

    assert (result == [course]) is included
