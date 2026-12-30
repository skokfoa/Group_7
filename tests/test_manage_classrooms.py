import pytest

from data_formats import Activity, Classroom, Course, empty_db
from manage_classrooms import delete_classroom, get_classroom, update_classroom


def test_delete_classroom_in_use():
    db = empty_db()
    db["classrooms"]["EN201"] = Classroom("EN201", 60, ["投影機"], "綜合科館")
    db["classrooms"]["EN202"] = Classroom("EN202", 40, ["電腦"], "綜合科館")
    db["courses"]["CS101"] = Course("CS101", "計算機概論", 3, True, "王老師", 60, "EN201", {"1": [1, 2]})
    assert delete_classroom(db, "EN201") == ["EN201 還有課程使用，不能刪除"]
    assert "EN201" in db["classrooms"]
    assert db["courses"]["CS101"].classroom == "EN201"


# ---- Final Iteration：跨模組規則


def make_shared_db():
    db = empty_db()
    db["classrooms"]["EN201"] = Classroom("EN201", 60, ["投影機"], "綜合科館")
    db["classrooms"]["EN202"] = Classroom("EN202", 60, ["投影機"], "綜合科館")
    db["courses"]["CS101"] = Course("CS101", "計算機概論", 3, True, "王老師", 50, "EN201", {"1": [1, 2]})
    db["activities"]["A001"] = Activity(
        "A001", "讀書會", "2026-11-04", "08:30", "10:00", 20, "讀書會", ["投影機"], "EN202",
    )
    return db


def test_classroom_used_by_an_activity_cannot_be_deleted():
    db = make_shared_db()
    assert delete_classroom(db, "EN202") == ["EN202 還有活動使用，不能刪除"]
    assert "EN202" in db["classrooms"]
    del db["activities"]["A001"]
    assert delete_classroom(db, "EN202") == []


@pytest.mark.parametrize("classroom_id, capacity, equipment, expected", [
    ("EN201", 50, [], []),
    ("EN201", 49, [], ["課程 CS101 計算機概論：容量不足：EN201 可坐 49 人，課程上限 50 人"]),
    ("EN202", 20, ["投影機"], []),
    ("EN202", 19, [], ["活動 A001 讀書會：容量不足：EN202 可坐 19 人，活動預計 20 人",
                      "活動 A001 讀書會：缺少設備：EN202 沒有 投影機"]),
])
def test_updated_classroom_must_still_fit_its_users(classroom_id, capacity, equipment, expected):
    db = make_shared_db()
    old = db["classrooms"][classroom_id]
    new = Classroom(classroom_id, capacity, equipment, "綜合科館")
    assert update_classroom(db, new) == expected
    assert db["classrooms"][classroom_id] == (old if expected else new)


def test_get_classroom():
    db = make_shared_db()
    assert get_classroom(db, "EN201") == db["classrooms"]["EN201"]
    assert get_classroom(db, "EN999") is None
