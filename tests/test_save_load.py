import json

import pytest

from data_formats import Activity, Course, Student, Classroom, Enrollment, Signup, empty_db
from save_load import backup_files, load_data, save_data


def test_save_and_load(tmp_path):
    db = empty_db()
    db["courses"]["CS101"] = Course("CS101", "計算機概論", 3, True, "王老師", 60, "EN201", {"1": [1, 2]})
    db["students"]["S001"] = Student("S001", "王小明", "資工一")
    db["classrooms"]["EN201"] = Classroom("EN201", 60, ["投影機"], "綜合科館")
    db["enrollments"].append(Enrollment("S001", "CS101"))
    save_data(db, str(tmp_path))
    for filename in ["courses.json", "students.json", "classrooms.json", "enrollments.json"]:
        assert (tmp_path / filename).is_file()
    loaded_db = load_data(str(tmp_path))
    assert loaded_db == db


def make_saved_db(tmp_path):
    db = empty_db()
    db["courses"]["CS101"] = Course("CS101", "計算機概論", 3, True, "王老師", 60, "EN201", {"1": [1, 2]})
    db["courses"]["CS102"] = Course("CS102", "程式設計", 3, False, "陳老師", 60, "EN201", {"2": [1]})
    db["students"]["S001"] = Student("S001", "王小明", "資工一")
    db["classrooms"]["EN201"] = Classroom("EN201", 60, ["投影機"], "綜合科館")
    db["enrollments"] += [Enrollment("S001", "CS101"), Enrollment("S001", "CS102")]
    db["activities"]["A001"] = Activity(
        "A001", "讀書會", "2026-11-05", "18:30", "20:00", 20, "讀書會", [], "EN201",
    )
    db["signups"].append(Signup("S001", "A001"))
    save_data(db, str(tmp_path))
    return db


def change_file(tmp_path, filename, change):
    path = tmp_path / filename
    content = json.loads(path.read_text(encoding="utf-8"))
    change(content)
    path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")


def test_missing_files_are_treated_as_no_data(tmp_path):
    problems = []
    assert load_data(str(tmp_path), problems) == empty_db()
    assert load_data(str(tmp_path / "no_such_dir")) == empty_db()
    assert problems == []


@pytest.mark.parametrize("change", [
    lambda info: info.pop("credit"),
    lambda info: info.update(extra=1),
    lambda info: info.update(credits=info.pop("credit")),
    lambda info: info.update(credit="abc"),
    lambda info: info.update(schedule=None),
    lambda info: info.update(schedule={"1": 3}),
    lambda info: info.update(schedule={"8": [1]}),
])
def test_bad_course_is_skipped_with_its_enrollment(tmp_path, change):
    db = make_saved_db(tmp_path)
    change_file(tmp_path, "courses.json", lambda content: change(content["courses"]["CS101"]))
    problems = []
    loaded = load_data(str(tmp_path), problems)
    assert list(loaded["courses"]) == ["CS102"]
    assert loaded["enrollments"] == [Enrollment("S001", "CS102")]
    assert loaded["students"] == db["students"]
    assert [filename for filename, _ in problems] == ["courses.json", "enrollments.json"]
    assert "CS101" in problems[0][1]


@pytest.mark.parametrize("filename, key, record_id, field, value", [
    ("students.json", "students", "S001", "credit_limit", "24"),
    ("classrooms.json", "classrooms", "EN201", "equipment", None),
    ("activities.json", "activities", "A001", "date", "2026-11-31"),
])
def test_other_bad_records_are_skipped(tmp_path, filename, key, record_id, field, value):
    make_saved_db(tmp_path)
    change_file(tmp_path, filename, lambda content: content[key][record_id].update({field: value}))
    problems = []
    loaded = load_data(str(tmp_path), problems)
    assert loaded[key] == {}
    assert problems[0][0] == filename


def test_dangling_or_malformed_links_are_skipped(tmp_path):
    db = make_saved_db(tmp_path)
    change_file(tmp_path, "enrollments.json", lambda content: content["enrollments"].extend(
        [{"student_id": "S999", "course_id": "CS101"}, {"student_id": "S001"}, "壞資料",
         {"student_id": ["S001"], "course_id": "CS101"}]))
    change_file(tmp_path, "signups.json", lambda content: content["signups"].append(
        {"student_id": "S001", "activity_id": "A999"}))
    problems = []
    assert load_data(str(tmp_path), problems) == db
    assert len(problems) == 5


def test_course_with_unknown_classroom_is_still_loaded(tmp_path):
    db = make_saved_db(tmp_path)
    change_file(tmp_path, "courses.json",
                lambda content: content["courses"]["CS101"].update(classroom="DN101"))
    problems = []
    loaded = load_data(str(tmp_path), problems)
    assert loaded["courses"]["CS101"].classroom == "DN101"
    assert loaded["enrollments"] == db["enrollments"]
    assert problems == []


@pytest.mark.parametrize("text", ["{", "", "[]", '{"course": {}}', '{"courses": []}'])
def test_unreadable_file_is_reported_not_treated_as_empty(tmp_path, text):
    make_saved_db(tmp_path)
    (tmp_path / "courses.json").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="courses.json"):
        load_data(str(tmp_path))


def test_backup_keeps_every_different_version_once(tmp_path):
    path = tmp_path / "courses.json"
    path.write_text("第一版", encoding="utf-8")
    assert backup_files(str(tmp_path), ["courses.json"]) == ["courses.json.bak1"]
    assert backup_files(str(tmp_path), ["courses.json"]) == ["courses.json.bak1"]
    assert not (tmp_path / "courses.json.bak2").exists()
    path.write_text("第二版", encoding="utf-8")
    assert backup_files(str(tmp_path), ["courses.json"]) == ["courses.json.bak2"]
    assert (tmp_path / "courses.json.bak1").read_text(encoding="utf-8") == "第一版"


def test_saved_blank_names_are_still_loaded(tmp_path):
    """舊版可以存空白名稱；載入時要保留，讓使用者能在選單裡修改，選課和報名紀錄也不能消失。"""
    db = make_saved_db(tmp_path)
    db["courses"]["CS101"].course_name = ""
    db["students"]["S001"].name = ""
    db["activities"]["A001"].activity_name = ""
    save_data(db, str(tmp_path))
    problems = []
    assert load_data(str(tmp_path), problems) == db
    assert problems == []
