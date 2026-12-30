from dataclasses import replace

import pytest

from data_formats import Activity, Course, Classroom, Enrollment, Signup, Student, empty_db
from manage_courses import add_course, get_course, delete_course, cancel_course, search_courses, update_course


def test_add_and_get_course():
    db = empty_db()
    db["classrooms"]["EN201"] = Classroom("EN201", 60, ["投影機"], "綜合科館")
    course = Course("CS101", "計算機概論", 3, True, "李老師", 60, "EN201", {"1": [1, 2]})
    assert add_course(db, course) == []
    assert get_course(db, "CS101") == course


def test_delete_course_with_students():
    db = empty_db()
    db["courses"]["CS102"] = Course("CS102", "演算法", 3, True, "王老師", 50, "EN201", {"2": [3, 4]})
    db["enrollments"].append(Enrollment("S001", "CS102"))
    assert delete_course(db, "CS102") == ["CS102 已有學生選修，請改用取消課程"]
    assert "CS102" in db["courses"]
    assert len(db["enrollments"]) == 1


def test_cancel_course():
    db = empty_db()
    db["courses"]["CS102"] = Course("CS102", "演算法", 3, True, "王老師", 50, "EN201", {"2": [3, 4]})
    db["enrollments"].append(Enrollment("S001", "CS102"))
    db["enrollments"].append(Enrollment("S002", "CS102"))
    assert cancel_course(db, "CS102") == []
    assert "CS102" not in db["courses"]
    assert all(e.course_id != "CS102" for e in db["enrollments"])


def test_search_courses_by_instructor():
    db = empty_db()
    db["courses"]["CS101"] = Course("CS101", "計算機概論", 3, True, "王老師", 60, "EN201", {"1": [1, 2]})
    db["courses"]["CS102"] = Course("CS102", "演算法", 3, True, "李老師", 50, "EN201", {"2": [3, 4]})
    db["courses"]["CS103"] = Course("CS103", "資料結構", 3, True, "王老師", 50, "EN201", {"3": [5, 6]})
    result = search_courses(db, instructor="王老師")
    assert [course.course_id for course in result] == ["CS101", "CS103"]


# ---- Final Iteration：跨模組規則


def make_shared_db():
    """CS101、CS102 在不同教室；S001 兩門都選，並報名星期三第 1、2 節的活動 A001。"""
    db = empty_db()
    db["classrooms"]["EN201"] = Classroom("EN201", 60, ["投影機"], "綜合科館")
    db["classrooms"]["EN202"] = Classroom("EN202", 40, [], "綜合科館")
    db["courses"]["CS101"] = Course("CS101", "計算機概論", 3, True, "李老師", 60, "EN201", {"1": [1, 2]})
    db["courses"]["CS102"] = Course("CS102", "演算法", 3, True, "王老師", 40, "EN202", {"2": [3, 4]})
    db["students"]["S001"] = Student("S001", "王小明", "資工一", 6)
    db["students"]["S002"] = Student("S002", "李小華", "資工一", 24)
    db["enrollments"] = [Enrollment("S001", "CS101"), Enrollment("S001", "CS102"), Enrollment("S002", "CS101")]
    db["activities"]["A001"] = Activity(
        "A001", "讀書會", "2026-11-04", "08:30", "10:00", 20, "讀書會", [], "EN202",
    )
    db["signups"] = [Signup("S001", "A001")]
    return db


@pytest.mark.parametrize("changes, expected", [
    ({"schedule": {"1": [2, 3]}}, ["教室衝堂：星期一第 2 節，EN201 已有課程 CS101 計算機概論"]),
    ({"schedule": {"1": [3]}}, []),  # 緊接在後，不算衝堂
    ({"classroom": "EN202", "schedule": {"3": [2]}}, ["教室衝堂：星期三第 2 節，EN202 已有活動 A001 讀書會"]),
    ({"students_limit": 61}, ["容量不足：EN201 可坐 60 人，課程上限 61 人"]),
    ({"students_limit": 60}, []),
    ({"students_limit": 99, "schedule": {"1": [1]}},
     ["容量不足：EN201 可坐 60 人，課程上限 99 人", "教室衝堂：星期一第 1 節，EN201 已有課程 CS101 計算機概論"]),
])
def test_new_course_needs_a_usable_classroom(changes, expected):
    db = make_shared_db()
    course = replace(Course("CS103", "資料結構", 3, True, "王老師", 30, "EN201", {"5": [1]}), **changes)
    assert add_course(db, course) == expected
    assert ("CS103" in db["courses"]) == (not expected)


@pytest.mark.parametrize("changes, expected", [
    ({"course_name": "計概"}, []),  # 不和修改前的自己比
    ({"students_limit": 2}, []),
    ({"students_limit": 1}, ["人數上限不可低於已選人數：1 < 2"]),
    ({"schedule": {"2": [4, 5]}}, ["S001 會衝堂：星期二第 4 節，已選課程 CS102 演算法"]),
    ({"schedule": {"3": [1]}}, ["S001 會衝堂：星期三第 1 節，已報名活動 A001 讀書會"]),
    ({"credit": 4}, ["S001 會超過學分上限：7 > 6"]),
    ({"credit": 4, "students_limit": 1}, ["人數上限不可低於已選人數：1 < 2", "S001 會超過學分上限：7 > 6"]),
])
def test_updated_course_must_still_fit_its_students(changes, expected):
    db = make_shared_db()
    old = db["courses"]["CS101"]
    assert update_course(db, replace(old, **changes)) == expected
    assert db["courses"]["CS101"] == (old if expected else replace(old, **changes))


@pytest.mark.parametrize("conditions, expected", [
    ({}, ["CS101", "CS102", "CS103"]),
    ({"course_id": "CS102"}, ["CS102"]),
    ({"course_id": "CS999"}, []),
    ({"day": "1"}, ["CS101", "CS103"]),
    ({"day": "7"}, []),
    ({"is_required": True}, ["CS101", "CS102"]),
    ({"is_required": False}, ["CS103"]),
    ({"has_seats": True}, ["CS102", "CS103"]),
    ({"has_seats": False}, ["CS101"]),  # 人數剛好等於上限
    ({"day": "1", "is_required": True, "has_seats": True}, []),  # 必修和有名額都是 True 時也要分清楚
    ({"day": "1", "has_seats": True, "instructor": "王老師"}, ["CS103"]),
])
def test_search_courses_by_each_condition(conditions, expected):
    db = make_shared_db()
    db["courses"]["CS103"] = Course("CS103", "資料結構", 3, False, "王老師", 5, "EN201", {"1": [5], "4": [1]})
    db["courses"]["CS101"].students_limit = 2
    assert [course.course_id for course in search_courses(db, **conditions)] == expected
