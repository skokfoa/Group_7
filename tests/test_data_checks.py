import pytest

from data_checks import check_activity, check_course, check_schedule, check_student
from data_formats import Activity, Course, Student, Classroom, empty_db


def test_check_course_valid():
    db = empty_db()
    db["classrooms"]["EN201"] = Classroom("EN201", 60, ["投影機"], "綜合科館")
    course = Course("CS101", "計算機概論", 3, True, "李老師", 60, "EN201", {"1": [1, 2]})
    assert check_course(db, course, True) == []


def test_check_course_multiple_errors():
    db = empty_db()
    db["classrooms"]["EN201"] = Classroom("EN201", 60, ["投影機"], "綜合科館")
    db["courses"]["CS102"] = Course("CS102", "演算法", 3, True, "王老師", 50, "EN201", {"2": [3, 4]})
    course = Course("CS102", "演算法", "abc", True, "王老師", 50, "EN201", {"2": [13]})
    assert check_course(db, course, True) == [
        "課程代號已存在：CS102",
        "學分必須為正整數：abc",
        "節次不合法：13",
    ]


def test_check_student_invalid_id():
    db = empty_db()
    student = Student("S01", "王小明", "資工一")
    assert check_student(db, student, True) == ["學號格式錯誤：S01"]


# ---- Iteration 6B：AI 輔助測試（F11）

def test_check_schedule_lists_invalid_days_and_periods():
    assert check_schedule({"1": [1, 12], "7": [3]}) == []
    assert check_schedule({"8": [1], "1": [0, "x", 13]}) == [
        "星期不合法：8", "節次不合法：0", "節次不合法：x", "節次不合法：13",
    ]


def test_check_student_rejects_invalid_credit_limit():
    db = empty_db()
    for limit in ("abc", 0, -3):
        assert check_student(db, Student("S001", "王小明", "資工一", limit), True) == [f"學分上限必須為正整數：{limit}"]
    assert check_student(db, Student("S001", "王小明", "資工一", 1), True) == []


# ---- Final Iteration：名稱不可空白

@pytest.mark.parametrize("name", ["", "  ", "\u3000"])  # 沒有輸入、半形空白、全形空白
def test_names_cannot_be_blank(name):
    db = empty_db()
    db["classrooms"]["EN201"] = Classroom("EN201", 60, [], "綜合科館")
    course = Course("CS101", name, 0, True, "李老師", 60, "EN201", {"1": [1]})
    activity = Activity("A001", name, "2026-11-05", "18:30", "20:00", 20, "講座", [], "EN201")
    assert check_course(db, course, True) == ["課程名稱不可空白", "學分必須為正整數：0"]
    assert check_student(db, Student("S001", name, "資工一"), True) == ["姓名不可空白"]
    assert check_activity(db, activity, True) == ["活動名稱不可空白"]
