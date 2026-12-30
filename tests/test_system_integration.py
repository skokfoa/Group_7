"""Iteration 6B：F1～F11 整合測試。透過主選單操作，資料存到暫存資料夾，不會改到 data/。"""

import copy
import random
import shutil
from dataclasses import replace
from itertools import combinations
from pathlib import Path

import pytest

import campus_map
import enroll
import main
import manage_activities
import manage_classrooms
import manage_courses
import manage_students
import reschedule
import save_load
from data_formats import Activity, Classroom, Course, Student, empty_db

SOURCE = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """把正式資料複製到暫存資料夾，並讓主程式改用這個資料夾。"""
    target = tmp_path / "data"
    shutil.copytree(SOURCE, target)
    monkeypatch.setattr(main, "DATA_DIR", str(target))
    return str(target)


@pytest.fixture
def menu(data_dir, monkeypatch, capsys):
    """啟動主程式、依序輸入答案後離開，回傳畫面文字；答案必須剛好用完。"""
    def play(*answers):
        inputs = iter([*answers, "0"])
        monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
        main.main()
        assert next(inputs, None) is None
        return capsys.readouterr().out
    return play


COURSE = ["ZA101", "整合測試", "2", "", "測試教師", "20", "BN101", "7:3,4"]
STUDENT = ["S901", "25", "測試學生", "資工一"]


def test_whole_student_workflow_survives_restart(menu, data_dir):
    """F1 新增 → F2 加選 → F4 報名 → F3 課表 → F6 重新啟動 → F5、F7、F10。"""
    assert "完成，已存檔" in menu("1", "1", *COURSE)
    assert "完成，已存檔" in menu("2", "1", *STUDENT)
    assert "選課結果：成功" in menu("5", "1", "S901", "ZA101")
    assert "完成:已存檔" in menu("7", "1", "S901", "A002")

    # 每次 menu 都重新啟動並載入檔案，所以以下同時檢查 F6
    output = menu("6", "S901", "1")
    assert output.count("ZA101") == 2 and "A002" in output
    db = save_load.load_data(data_dir)
    assert [course.course_id for course in enroll.enrolled_courses(db, "S901")] == ["ZA101"]
    assert [item.activity_id for item in manage_activities.signed_up_activities(db, "S901")] == ["A002"]

    assert "ZA101 整合測試 2 學分" in menu("9", "ZA101", "", "0", "25", "", "7")
    assert "1. LS101 ZA101｜5 學分" in menu("8", "LS101 ZA101", "", "5", "5", "", "", "y", "")
    output = menu("12", "1", "S901", "ZA101", "", "", "", "", "y")
    assert "課程已額滿：20/20" in output and "放棄 ZA101" in output


def test_menu_changes_are_saved_only_in_the_selected_folder(menu, data_dir):
    before = {path.name: path.read_bytes() for path in SOURCE.iterdir()}
    menu("7", "1", "S001", "A002")
    assert manage_activities.count_signups(save_load.load_data(data_dir), "A002") == 2
    menu("7", "2", "S001", "A002")
    assert manage_activities.count_signups(save_load.load_data(data_dir), "A002") == 1
    assert {path.name: path.read_bytes() for path in SOURCE.iterdir()} == before


def test_deleted_student_leaves_no_records_after_restart(menu, data_dir):
    assert "完成，已存檔" in menu("2", "3", "S002")
    assert "警告" not in menu()
    db = save_load.load_data(data_dir)
    assert all(item.student_id != "S002" for item in db["enrollments"] + db["signups"])


def test_replanned_schedule_can_be_applied_through_enrollment_menu(menu, data_dir):
    """F10 的第一組方案（放棄 FX100、新增 CS101）可以照 F2 實際操作。"""
    assert "1. 保留 LS101｜放棄 FX100｜新增 CS101" in menu("12", "1", "S002", "FX100", "", "", "", "", "y")
    menu("5", "2", "S002", "FX100")
    assert "選課結果：成功" in menu("5", "1", "S002", "CS101")
    db = save_load.load_data(data_dir)
    assert [course.course_id for course in enroll.enrolled_courses(db, "S002")] == ["CS101", "LS101"]


@pytest.mark.parametrize("answers, expected", [
    (["6", "S999"], "錯誤：找不到學生：S999"),
    (["5", "3", "S999"], "錯誤：找不到學生：S999"),
    (["7", "3", "S999"], "錯誤：找不到學生：S999"),
    (["6", "S001", "2", "", "x", ""], "錯誤：節次不合法：x"),
    (["6", "S001", "2", "8", "", ""], "錯誤：星期不合法：8"),
    (["6", "S001", "2", "7", "", ""], "沒有符合的課程或活動"),
    (["6", "S001", "3", "5", "1", "4", "0"], "錯誤：至少連續節數必須是正整數：0"),
    (["6", "S001", "3", "1", "9", "1", "2"], "錯誤：節次範圍不合法：9～1"),
    (["9", "", "", "0", "9", "8:1", ""], "錯誤：星期不合法：8"),
    (["9", "", "", "0", "9", "1:x", ""], "錯誤：節次不合法：x"),
    (["9", "", "", "0", "9", "", "9"], "錯誤：星期不合法：9"),
    (["9", "FX100", "", "0", "9", "2:1", ""], "FX100 投資理財概論：已額滿 15/15；不可上課時段：星期二第 1 節"),
    (["8", "LS101", "ZZ999", "0", "9", "", "", "", ""], "錯誤：找不到課程：ZZ999"),
    (["8", "LS101", "CS101", "9", "3", "", "", "", ""], "錯誤：最低學分大於最高學分：9 > 3"),
    (["8", "LS101", "CS101", "0", "9", "1:x", "", "", ""], "錯誤：節次不合法：x"),
    (["12", "2", "CS101", "2:4,5", "y", "S005", "", "", "", ""], "受影響的學生：S005"),
])
def test_menu_explains_input_problems(menu, answers, expected):
    assert expected in menu(*answers)


def test_find_classroom_menu_lists_rooms_or_reasons(menu):
    base = ["4", "6", "2026-11-05", "18:30", "20:00"]
    output = menu(*base, "20", "")
    assert "可使用的教室" in output and "AN101" in output
    output = menu(*base, "500", "麥克風")
    assert "沒有合適的教室" in output
    assert "容量不足：AN101 可坐 35 人，活動預計 500 人" in output
    assert "錯誤：日期不合法：2026-13-05" in menu("4", "6", "2026-13-05", "18:30", "20:00", "20", "")


# ---- Final Iteration：跨模組規則


@pytest.mark.parametrize("answers, expected", [
    (["6", "S001", "3", "", "1", "4", "2"], "錯誤：至少輸入一個星期"),
    (["9", "", "", "-5", "9", "", ""], "錯誤：最低學分不可為負數：-5"),
    (["8", "LS101", "CS101", "-5", "9", "", "", "", ""], "錯誤：最低學分不可為負數：-5"),
    (["1", "1", "ZA101", "測試", "2", "", "教師", "10", "CN101", "2:1"],
     "錯誤：教室衝堂：星期二第 1 節，CN101 已有課程 FX100 投資理財概論"),
    (["1", "2", "FX100", "投資理財概論", "3", "y", "韭老師", "14", "CN101", "2:1,2,3"],
     "錯誤：人數上限不可低於已選人數：14 < 15"),
    (["3", "3", "EN201"], "錯誤：EN201 還有活動使用，不能刪除"),
    (["1", "1", "ZA101", "", "2", "", "教師", "10", "BN101", "7:1"], "錯誤：課程名稱不可空白"),
])
def test_final_rules_from_the_menu(menu, data_dir, answers, expected):
    before = save_load.load_data(data_dir)
    assert expected in menu(*answers)
    assert save_load.load_data(data_dir) == before


@pytest.mark.parametrize("equipment", ["投影機,冷氣", "投影機, 冷氣", "投影機，冷氣"])
def test_equipment_separator_does_not_change_the_result(menu, equipment):
    assert "可使用的教室" in menu("4", "6", "2026-11-05", "18:30", "20:00", "20", equipment)


def test_real_data_meets_the_assignment_and_follows_every_rule():
    """F1、F4 的資料量，以及每筆正式資料都能依現在的規則重新儲存。"""
    problems = []
    db = save_load.load_data(str(SOURCE), problems)
    assert problems == []
    assert len(db["courses"]) >= 20 and len(db["students"]) >= 15
    assert len(db["classrooms"]) >= 5 and len(db["activities"]) >= 10
    for course in db["courses"].values():
        assert manage_courses.update_course(db, course) == []
    for student in db["students"].values():
        assert manage_students.update_student(db, student) == []
    for classroom in db["classrooms"].values():
        assert manage_classrooms.update_classroom(db, classroom) == []
    for activity in db["activities"].values():
        assert manage_activities.update_activity(db, activity) == []


def test_real_data_can_be_rebuilt_through_the_normal_rules():
    """從空資料依序新增、加選、報名，結果和正式資料相同。"""
    source = save_load.load_data(str(SOURCE))
    db = empty_db()
    for classroom in source["classrooms"].values():
        assert manage_classrooms.add_classroom(db, classroom) == []
    for course in source["courses"].values():
        assert manage_courses.add_course(db, course) == []
    for student in source["students"].values():
        assert manage_students.add_student(db, student) == []
    for activity in source["activities"].values():
        assert manage_activities.add_activity(db, activity) == []
    for item in source["enrollments"]:
        assert enroll.add_enrollment(db, item.student_id, item.course_id) == []
    for item in source["signups"]:
        assert manage_activities.sign_up(db, item.student_id, item.activity_id) == []
    assert db == source


def test_ten_activities_cover_signup_cancel_full_and_room_clash(menu, data_dir):
    """F4 驗收：多人報名、活動額滿、教室衝堂、教室容量不足、活動取消。"""
    db = save_load.load_data(data_dir)
    full = [item for item in db["activities"].values()
            if manage_activities.count_signups(db, item.activity_id) == item.people_limit]
    assert full and full[0].people_limit > 1
    target = full[0]
    assert "活動已額滿" in menu("7", "1", "S001", target.activity_id)
    same_slot = ["4", "1", "A900", "撞場活動", target.date, target.start_time, target.end_time]
    assert f"已有活動 {target.activity_id}" in menu(*same_slot, "5", "其他", "", target.classroom)
    assert "容量不足" in menu(*same_slot, "500", "其他", "", target.classroom)
    assert "完成，已存檔" in menu("4", "3", target.activity_id)
    after = save_load.load_data(data_dir)
    assert target.activity_id not in after["activities"]
    assert manage_activities.count_signups(after, target.activity_id) == 0


def test_every_course_room_is_on_the_campus_map():
    db = save_load.load_data(str(SOURCE))
    graph, errors = campus_map.build_graph(*save_load.load_campus_map(str(SOURCE)))
    assert errors == []
    for course in db["courses"].values():
        assert db["classrooms"][course.classroom].building in graph


def test_room_closure_plans_can_really_be_applied():
    """F10 的每一組教室安排，都能依 F1、F4 的規則實際修改。"""
    db = save_load.load_data(str(SOURCE))
    applied = 0
    for classroom_id in db["classrooms"]:
        for plan in reschedule.close_classroom(db, classroom_id).plans:
            trial = copy.deepcopy(db)
            for move in plan.moves:
                if move.item_id in trial["courses"]:
                    changed = replace(trial["courses"][move.item_id], classroom=move.new_room)
                    assert manage_courses.update_course(trial, changed) == []
                else:
                    activity = replace(trial["activities"][move.item_id], classroom=move.new_room)
                    assert manage_activities.update_activity(trial, activity) == []
            assert manage_classrooms.delete_classroom(trial, classroom_id) == []
            applied += 1
    assert applied > 0


def broken_rules(db):
    """不呼叫各模組的檢查函式，直接依規格檢查整份資料，回傳違反的規則。"""
    def slots(item):
        if isinstance(item, Course):
            return {(day, period) for day, periods in item.schedule.items() for period in periods}
        schedule = manage_activities.activity_schedule(item.date, item.start_time, item.end_time)
        return {(day, period) for day, periods in schedule.items() for period in periods}

    def clash(first, second):
        both_activities = isinstance(first, Activity) and isinstance(second, Activity)
        return bool(slots(first) & slots(second)) and not (both_activities and first.date != second.date)

    found = []
    items = [*db["courses"].values(), *db["activities"].values()]
    for item in items:
        room = db["classrooms"].get(item.classroom)
        limit = item.students_limit if isinstance(item, Course) else item.people_limit
        if room is None or room.capacity < limit:
            found.append(("教室不存在或容量不足", item))
        elif isinstance(item, Activity) and not set(item.equipment) <= set(room.equipment):
            found.append(("缺少設備", item))
    found += [("教室衝堂", a, b) for a, b in combinations(items, 2) if a.classroom == b.classroom and clash(a, b)]
    for course in db["courses"].values():
        if sum(e.course_id == course.course_id for e in db["enrollments"]) > course.students_limit:
            found.append(("課程超過人數", course))
    for activity in db["activities"].values():
        if sum(s.activity_id == activity.activity_id for s in db["signups"]) > activity.people_limit:
            found.append(("活動超過人數", activity))
    if not {r.student_id for r in db["enrollments"] + db["signups"]} <= set(db["students"]):
        found.append(("學生不存在",))
    for student in db["students"].values():
        courses = [db["courses"][e.course_id] for e in db["enrollments"] if e.student_id == student.student_id]
        activities = [db["activities"][s.activity_id] for s in db["signups"] if s.student_id == student.student_id]
        if sum(course.credit for course in courses) > student.credit_limit:
            found.append(("學分超過上限", student))
        found += [("學生衝堂", student, a, b) for a, b in combinations(courses + activities, 2) if clash(a, b)]
    return found


def random_step(rng, db):
    """隨機執行一次資料操作，回傳錯誤清單；db 很小，讓各種衝突容易發生。"""
    course_id, activity_id = f"CS10{rng.randint(1, 5)}", f"A00{rng.randint(1, 4)}"
    student_id, classroom_id = f"S00{rng.randint(1, 4)}", f"EN20{rng.randint(1, 3)}"
    start = rng.randint(8, 12)
    day = str(rng.randint(1, 3))
    course = Course(course_id, course_id, rng.randint(1, 4), True, "教師", rng.randint(1, 4), classroom_id,
                    {day: sorted(rng.sample(range(1, 6), rng.randint(1, 2)))})
    activity = Activity(activity_id, activity_id, f"2026-11-{rng.choice(['02', '03', '04', '09'])}", f"{start:02}:10",
                        f"{start + 1:02}:00", rng.randint(1, 4), "其他", rng.choice([[], ["投影機"]]), classroom_id)
    student = Student(student_id, student_id, "資工一", rng.randint(2, 10))
    classroom = Classroom(classroom_id, rng.randint(2, 5), rng.choice([[], ["投影機"], ["投影機"]]), "甲")
    return rng.choice([
        lambda: manage_courses.add_course(db, course), lambda: manage_courses.update_course(db, course),
        lambda: manage_courses.delete_course(db, course_id) if rng.random() < 0.3 else [],
        lambda: manage_courses.cancel_course(db, course_id) if rng.random() < 0.2 else [],
        lambda: manage_activities.add_activity(db, activity), lambda: manage_activities.update_activity(db, activity),
        lambda: manage_activities.cancel_activity(db, activity_id) if rng.random() < 0.2 else [],
        lambda: manage_students.add_student(db, student), lambda: manage_students.update_student(db, student),
        lambda: manage_students.delete_student(db, student_id) if rng.random() < 0.2 else [],
        lambda: manage_classrooms.add_classroom(db, classroom), lambda: manage_classrooms.update_classroom(db, classroom),
        lambda: manage_classrooms.delete_classroom(db, classroom_id) if rng.random() < 0.3 else [],
        *[lambda: enroll.add_enrollment(db, student_id, course_id)] * 4,
        *[lambda: manage_activities.sign_up(db, student_id, activity_id)] * 4,
        lambda: enroll.drop_enrollment(db, student_id, course_id),
        lambda: manage_activities.drop_activity(db, student_id, activity_id),
    ])()


def test_random_operations_never_break_the_rules():
    """固定種子的 30 份資料，各執行 200 次操作；被拒絕時資料不變，接受後不違反任何規則。"""
    accepted = rejected = 0
    for seed in range(30):
        rng = random.Random(seed)
        db = empty_db()
        for _ in range(200):
            before = copy.deepcopy(db)
            if random_step(rng, db):
                rejected += 1
                assert db == before
            else:
                accepted += 1
                assert broken_rules(db) == []
    assert accepted > 1000 and rejected > 1000


def test_real_data_breaks_no_rule():
    assert broken_rules(save_load.load_data(str(SOURCE))) == []
