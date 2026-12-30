from data_formats import Course, Student, Enrollment, Signup, empty_db
from manage_students import delete_student, get_student, update_student


def test_delete_student():
    db = empty_db()
    db["students"]["S001"] = Student("S001", "王小明", "資工一")
    db["students"]["S002"] = Student("S002", "李小華", "資工二")
    db["enrollments"].append(Enrollment("S001", "CS101"))
    db["enrollments"].append(Enrollment("S001", "CS102"))
    db["enrollments"].append(Enrollment("S002", "CS101"))
    assert delete_student(db, "S001") == []
    assert "S001" not in db["students"]
    assert "S002" in db["students"]
    assert all(e.student_id != "S001" for e in db["enrollments"])
    assert db["enrollments"] == [Enrollment("S002", "CS101")]


# ---- Iteration 6B：AI 輔助測試（F11）

def test_delete_student_also_removes_signups():
    db = empty_db()
    db["students"]["S001"] = Student("S001", "王小明", "資工一")
    db["signups"] = [Signup("S001", "A001"), Signup("S002", "A001"), Signup("S001", "A002")]
    assert delete_student(db, "S001") == []
    assert db["signups"] == [Signup("S002", "A001")]


# ---- Final Iteration：跨模組規則


def test_credit_limit_cannot_be_lower_than_enrolled_credits():
    db = empty_db()
    db["students"]["S001"] = Student("S001", "王小明", "資工一")
    db["courses"]["CS101"] = Course("CS101", "計算機概論", 3, True, "王老師", 60, "EN201", {"1": [1, 2]})
    db["enrollments"].append(Enrollment("S001", "CS101"))
    assert update_student(db, Student("S001", "王小明", "資工一", 2)) == ["學分上限不可低於已選學分：2 < 3"]
    assert db["students"]["S001"].credit_limit == 24
    assert update_student(db, Student("S001", "王小明", "資工一", 3)) == []


def test_get_student():
    db = empty_db()
    db["students"]["S001"] = Student("S001", "王小明", "資工一")
    assert get_student(db, "S001") == Student("S001", "王小明", "資工一", 24)
    assert get_student(db, "S999") is None
