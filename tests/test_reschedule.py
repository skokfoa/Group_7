"""Iteration 6A：F10 四種動態事件與課表重新規劃的測試。"""

import copy
import random
from pathlib import Path

import pytest

import best_schedule
import campus_map
import enroll
import main
import reschedule
import save_load
from data_formats import Activity, Classroom, Course, Enrollment, Signup, Student, empty_db
from reschedule import Conditions

DATA_DIR = str(Path(__file__).resolve().parents[1] / "data")


def make_course(course_id, classroom, schedule, credit=3, limit=30):
    return Course(course_id, f"{course_id}課", credit, False, "教師", limit, classroom, schedule)


def make_activity(activity_id="A001", start="08:30", end="09:30", date="2026-11-02", classroom="FF101"):
    """2026-11-02 是星期一；預設時間占用第 1、2 節。"""
    return Activity(activity_id, f"{activity_id}活動", date, start, end, 10, "講座", ["投影機"], classroom)


@pytest.fixture
def db():
    """S001 選了 KA101（一 1、2）和 KB101（二 3），共 6 學分；NA、NB、NC 是可改選的課。"""
    db = empty_db()
    for name, capacity, building in (
        ("AA101", 30, "甲"), ("BB101", 30, "乙"), ("CC101", 40, "丙"),
        ("DD101", 30, "甲"), ("EE101", 10, "甲"), ("FF101", 50, "丁"),
    ):
        db["classrooms"][name] = Classroom(name, capacity, ["投影機"], building)
    for course in (
        make_course("KA101", "AA101", {"1": [1, 2]}),
        make_course("KB101", "BB101", {"2": [3]}),
        make_course("NA101", "CC101", {"3": [1]}),
        make_course("NB101", "CC101", {"1": [2]}),
        make_course("NC101", "CC101", {"4": [1]}, credit=1),
    ):
        db["courses"][course.course_id] = course
    for number in range(1, 4):
        db["students"][f"S00{number}"] = Student(f"S00{number}", "學生", "資工一", 24)
    db["enrollments"] = [Enrollment("S001", "KA101"), Enrollment("S001", "KB101")]
    return db


def changes(result):
    return [(item.kept, item.dropped, item.added) for item in result.alternatives]


# ---- 事件 1：課程額滿

def test_full_course_is_replaced_and_other_course_is_kept(db):
    before = copy.deepcopy(db)
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions(limit=2))

    assert event.errors == []
    assert result.problems == ["KA101 KA101課：課程已額滿：30/30"]
    # 手算：KB101+NB101 是星期二、一各一天 → -6；KB101+NA101 多一天早八 → -9；NC101 只有 1 學分不夠補
    assert changes(result) == [
        (("KB101",), ("KA101",), ("NB101",)),
        (("KB101",), ("KA101",), ("NA101",)),
    ]
    assert [item.score for item in result.alternatives] == [-6, -9]
    assert [item.credits for item in result.alternatives] == [6, 6]
    assert result.reasons == [] and result.completed
    assert db == before


def test_full_event_requires_an_enrolled_course(db):
    assert reschedule.course_becomes_full(db, "S999", "KA999").errors == ["找不到學生：S999", "找不到課程：KA999"]
    assert reschedule.course_becomes_full(db, "S001", "NA101").errors == ["沒有這筆選課紀錄：S001 NA101"]


def test_other_full_courses_are_not_suggested(db):
    db["courses"]["NB101"].students_limit = 1
    db["enrollments"].append(Enrollment("S002", "NB101"))
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions(limit=1))
    assert changes(result) == [(("KB101",), ("KA101",), ("NA101",))]


def test_lower_minimum_prefers_dropping_without_adding(db):
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions(min_credits=3, limit=1))
    assert changes(result) == [(("KB101",), ("KA101",), ())]


# ---- 事件 2：教師更改上課時間

def test_changed_time_conflict_drops_only_one_course(db):
    before = copy.deepcopy(db)
    event = reschedule.teacher_changes_time(db, "KB101", {"1": [2]})
    assert event.errors == []
    assert reschedule.affected_students(event.db, "KB101") == {
        "S001": ["衝堂：星期一第 2 節，KA101 KA101課 和 KB101 KB101課"],
    }
    result = reschedule.replan(event.db, "S001", Conditions(limit=2))
    assert result.problems == ["衝堂：星期一第 2 節，KA101 KA101課 和 KB101 KB101課"]
    # 兩門只能留一門；NB101 也在星期一第 2 節，只能補 NA101
    # KA101+NA101：2 天、早八 2、相鄰 1 → -11；KB101+NA101：2 天、早八 1 → -9
    assert changes(result) == [
        (("KB101",), ("KA101",), ("NA101",)),
        (("KA101",), ("KB101",), ("NA101",)),
    ]
    assert db == before


def test_required_course_is_never_dropped(db):
    event = reschedule.teacher_changes_time(db, "KB101", {"1": [2]})
    result = reschedule.replan(event.db, "S001", Conditions(required_ids=("KA101",)))
    assert result.alternatives and all("KA101" in item.kept for item in result.alternatives)


def test_changed_time_without_conflict_keeps_the_whole_schedule(db):
    event = reschedule.teacher_changes_time(db, "KB101", {"2": [5]})
    result = reschedule.replan(event.db, "S001", Conditions())
    assert reschedule.affected_students(event.db, "KB101") == {}
    assert result.problems == []
    assert changes(result) == [(("KA101", "KB101"), (), ())]


def test_changed_time_rejects_invalid_time_and_occupied_room(db):
    db["courses"]["NC101"].schedule = {"4": [1]}
    db["activities"]["A001"] = make_activity(classroom="CC101", start="12:20", end="13:00")  # 一第 5 節
    assert reschedule.teacher_changes_time(db, "KB999", {"1": [1]}).errors == ["找不到課程：KB999"]
    assert reschedule.teacher_changes_time(db, "KB101", {"8": [13]}).errors == ["星期不合法：8", "節次不合法：13"]
    assert reschedule.teacher_changes_time(db, "NA101", {"1": [5], "4": [1]}).errors == [
        "教室衝堂：星期四第 1 節，CC101 已有課程 NC101 NC101課",
        "教室衝堂：星期一第 5 節，CC101 已有活動 A001 A001活動",
    ]


# ---- 事件 3：教室臨時停用

def test_closed_classroom_moves_courses_and_keeps_time(db):
    before = copy.deepcopy(db)
    result = reschedule.close_classroom(db, "AA101")
    assert result.errors == [] and result.reasons == [] and result.completed
    assert result.affected == ["課程 KA101 KA101課"]
    # DD101 同在甲棟排最前面；BB101 容量 30 其次；CC101 星期一第 2 節有 NB101；EE101 太小
    assert [[(move.item_id, move.old_room, move.new_room) for move in plan.moves] for plan in result.plans] == [
        [("KA101", "AA101", "DD101")], [("KA101", "AA101", "BB101")], [("KA101", "AA101", "FF101")],
    ]
    assert db == before


def test_closed_classroom_moves_activities_too(db):
    db["activities"]["A001"] = make_activity(classroom="AA101", date="2026-11-03")
    db["classrooms"]["DD101"].equipment = []
    result = reschedule.close_classroom(db, "AA101", limit=1)
    assert result.affected == ["課程 KA101 KA101課", "活動 A001 A001活動"]
    # 課程不需設備可用 DD101；活動要投影機，同棟只剩 EE101（容量 10 剛好）
    assert [(move.item_id, move.new_room) for move in result.plans[0].moves] == [("KA101", "DD101"), ("A001", "EE101")]


def test_closed_classroom_explains_every_unusable_room(db):
    db["courses"]["KA101"].students_limit = 45
    db["courses"]["NA101"].classroom = "FF101"
    db["courses"]["NA101"].schedule = {"1": [1]}
    result = reschedule.close_classroom(db, "AA101")
    assert result.plans == []
    assert result.reasons[0] == "課程 KA101 KA101課 沒有可用的教室："
    assert "  - EE101：容量不足，可坐 10 人，需要 45 人" in result.reasons
    assert "  - FF101：教室衝堂：星期一第 1 節，FF101 已有課程 NA101 NA101課" in result.reasons
    assert len(result.reasons) == 6


def test_closed_classroom_checks_walking_time_of_enrolled_students(db):
    db["courses"]["KB101"].schedule = {"1": [3]}  # KA101 下課後休息 10 分鐘
    graph, _ = campus_map.build_graph(
        ["甲", "乙", "丙", "丁"], [["甲", "乙", 10], ["乙", "丁", 11], ["乙", "丙", 5]],
    )
    result = reschedule.close_classroom(db, "AA101", graph)
    # FF101 在丁棟，到 KB101 的乙棟要 11 分鐘
    assert [plan.moves[0].new_room for plan in result.plans] == ["DD101", "BB101"]

    for room in ("BB101", "CC101", "DD101", "EE101"):
        db["classrooms"][room].capacity = 10
    result = reschedule.close_classroom(db, "AA101", graph)
    assert result.plans == []
    assert any(reason.startswith("  - FF101：移動時間不足（S001）：") for reason in result.reasons)


def test_closed_classroom_unknown_or_unused(db):
    assert reschedule.close_classroom(db, "ZZ999").errors == ["找不到教室：ZZ999"]
    result = reschedule.close_classroom(db, "DD101")
    assert (result.errors, result.affected, result.reasons) == ([], [], [])
    assert [plan.moves for plan in result.plans] == [()]


# ---- 事件 4：新增必須參加的活動

def test_required_activity_replaces_conflicting_course(db):
    before = copy.deepcopy(db)
    event = reschedule.add_required_activity(db, "S001", make_activity())
    result = reschedule.replan(event.db, "S001", Conditions(limit=5))
    assert event.errors == [] and event.notes == []
    assert result.problems == ["KA101 KA101課：衝堂：星期一第 1、2 節，已報名活動 A001 A001活動"]
    # NB101 在星期一第 2 節，也和活動衝突
    assert changes(result)[0] == (("KB101",), ("KA101",), ("NA101",))
    assert all("NB101" not in item.added for item in result.alternatives)
    assert db == before


def test_required_activity_replaces_overlapping_signup(db):
    db["activities"]["A002"] = make_activity("A002", classroom="DD101")
    db["signups"].append(Signup("S001", "A002"))
    event = reschedule.add_required_activity(db, "S001", make_activity())
    assert event.notes == ["必須取消報名：A002 A002活動（星期一第 1、2 節和 A001 重疊）"]
    assert [signup.activity_id for signup in event.db["signups"]] == ["A001"]


def test_required_activity_accepts_existing_and_rejects_invalid(db):
    db["activities"]["A001"] = make_activity()
    assert reschedule.add_required_activity(db, "S001", db["activities"]["A001"]).errors == []
    assert reschedule.add_required_activity(db, "S999", make_activity()).errors == ["找不到學生：S999"]
    assert reschedule.add_required_activity(db, "S001", make_activity("A003", start="21:00")).errors == [
        "活動時間不合法：21:00～09:30",
    ]
    db["activities"]["A001"].people_limit = 1
    db["signups"].append(Signup("S002", "A001"))
    assert reschedule.add_required_activity(db, "S001", db["activities"]["A001"]).errors == ["活動已額滿：1/1"]
    db["signups"].append(Signup("S001", "A001"))
    assert reschedule.add_required_activity(db, "S001", db["activities"]["A001"]).errors == ["已報名這項活動：A001"]


# ---- 沒有可行方案、限制條件與輸入錯誤

def test_no_plan_explains_unavailable_required_course(db):
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions(required_ids=("KA101",)))
    assert result.alternatives == [] and result.completed
    assert result.reasons == ["必須保留的 KA101 KA101課 無法安排：課程已額滿：30/30"]


def test_new_required_course_must_also_pass_enrollment_rules(db):
    db["courses"]["NC101"].schedule = {"3": [1]}  # 和 NA101 同教室同時段，F2 不允許加選
    result = reschedule.replan(db, "S001", Conditions(required_ids=("NA101",)))
    assert result.alternatives == []
    assert result.reasons == [
        "必須保留的 NA101 NA101課 無法安排：教室衝堂：星期三第 1 節，CC101 已有課程 NC101 NC101課",
    ]


def test_no_plan_explains_two_required_courses_in_conflict(db):
    event = reschedule.teacher_changes_time(db, "KB101", {"1": [2]})
    result = reschedule.replan(event.db, "S001", Conditions(required_ids=("KA101", "KB101")))
    assert result.alternatives == []
    assert result.reasons == ["必須保留的課程互相衝突：衝堂：星期一第 2 節，KA101 KA101課 和 KB101 KB101課"]


def test_no_plan_explains_credit_shortage(db):
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions(min_credits=11))
    # KB101 3 + NA101 3 + NB101 3 + NC101 1 = 10
    assert result.alternatives == []
    assert result.reasons == ["符合其他條件的課表最多只有 10 學分，低於最低學分 11"]
    result = reschedule.replan(event.db, "S001", Conditions(min_credits=25))
    assert result.reasons == ["最低學分 25 超過學分上限 24"]


def test_blocked_time_credit_limit_and_walking_time_are_rechecked(db):
    db["students"]["S001"].credit_limit = 6
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions(blocked={"1": [2]}))
    assert changes(result) == [(("KB101",), ("KA101",), ("NA101",))]  # 6 學分已到上限，沒有其他組合

    db["courses"]["NA101"].schedule = {"2": [4]}
    far, _ = campus_map.build_graph(["甲", "乙", "丙", "丁"], [["乙", "丙", 11]])
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions(campus_graph=far))
    assert (("KB101",), ("KA101",), ("NA101",)) not in changes(result)
    assert result.alternatives


def test_bad_replan_input(db):
    assert reschedule.replan(db, "S999", Conditions()).errors == ["找不到學生：S999"]
    assert reschedule.replan(db, "S001", Conditions(required_ids=("ZZ999",))).errors == ["找不到課程：ZZ999"]


def test_timeout_is_reported_as_incomplete(db):
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions(timeout_seconds=0))
    assert not result.completed
    assert result.alternatives == [] and result.reasons == []


# ---- 和 F7 完整搜尋、F2 加選規則互相驗證

def test_best_alternative_matches_full_search_in_random_cases():
    """用 F7 列出所有可行課表，確認重新規劃找到的就是保留最多、新增最少、分數最高的一組。"""
    rng = random.Random(6)
    solved = unsolved = 0
    for _ in range(150):
        db = empty_db()
        for index, building in enumerate("甲乙丙"):
            db["classrooms"][f"RR10{index}"] = Classroom(f"RR10{index}", 60, [], building)
        for index in range(9):
            day, first = str(rng.randint(1, 3)), rng.randint(1, 6)
            course = make_course(f"CS10{index}", f"RR10{index % 3}", {day: [first, first + 1][:rng.randint(1, 2)]},
                                 rng.randint(1, 3))
            db["courses"][course.course_id] = course
        db["students"]["S001"] = Student("S001", "學生", "資工一", rng.randint(6, 12))
        original = rng.sample(sorted(db["courses"]), 3)
        db["enrollments"] = [Enrollment("S001", course_id) for course_id in original]
        graph, _ = campus_map.build_graph(["甲", "乙", "丙"], [["甲", "乙", 8], ["乙", "丙", rng.randint(2, 9)]])
        minimum = rng.randint(3, 9)
        event = reschedule.course_becomes_full(db, "S001", original[0])
        others = copy.deepcopy(event.db)
        others["enrollments"] = [item for item in others["enrollments"] if item.student_id != "S001"]
        # F7 不檢查同教室衝堂，先排除 F2 不允許加選的課，兩邊條件才相同
        electives = [course_id for course_id in others["courses"] if course_id in original or not any(
            error.startswith("教室衝堂") for error in enroll.add_enrollment(copy.deepcopy(others), "S001", course_id)
        )]
        every = best_schedule.search_schedules(
            others, [], electives, minimum, db["students"]["S001"].credit_limit, {}, None, graph,
        ).recommendations

        def cost(item):
            chosen = {course.course_id for course in item.courses}
            return len(set(original) - chosen), len(chosen - set(original)), -item.score, sorted(chosen)

        result = reschedule.replan(event.db, "S001", Conditions(min_credits=minimum, campus_graph=graph, limit=1))
        assert result.completed
        if every:
            solved += 1
            best = min(every, key=cost)
            assert result.alternatives[0].courses == best.courses
        else:
            unsolved += 1
            assert result.alternatives == [] and result.reasons
    assert solved > 20 and unsolved > 5


def test_real_data_alternatives_can_really_be_enrolled():
    """正式資料 15 位學生的 FX100 額滿：每組方案都能依 F2 規則實際加選。"""
    db = save_load.load_data(DATA_DIR)
    for student_id in db["students"]:
        event = reschedule.course_becomes_full(db, student_id, "FX100")
        result = reschedule.replan(event.db, student_id, Conditions())
        assert result.completed and result.alternatives
        for item in result.alternatives:
            trial = copy.deepcopy(event.db)
            for course_id in item.dropped:
                assert enroll.drop_enrollment(trial, student_id, course_id) == []
            for course_id in item.added:
                assert enroll.add_enrollment(trial, student_id, course_id) == []


# ---- 主選單 12

def run_menu(monkeypatch, capsys, db, answers):
    monkeypatch.setattr(main.save_load, "load_data", lambda *_: db)
    monkeypatch.setattr(main.save_load, "save_data", lambda *_: pytest.fail("模擬不可存檔"))
    inputs = iter(["12", *answers, "0"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(inputs))
    before = copy.deepcopy(db)
    main.main()
    assert db == before
    assert next(inputs, None) is None
    return capsys.readouterr().out


CONDITIONS = ["", "", "", "", ""]  # 最低學分、不可放棄、偏好、禁排、步行時間全用預設


@pytest.mark.parametrize("answers, expected", [
    (["1", "S001", "KA101", *CONDITIONS], ["課程已額滿：30/30", "保留 KB101｜放棄 KA101｜新增 NB101"]),
    (["2", "KB101", "1:2", "", "S001", *CONDITIONS[:4]], ["受影響的學生：S001", "保留 KB101｜放棄 KA101｜新增 NA101"]),
    (["2", "KB101", "2:5", ""], ["沒有學生的課表因此受影響"]),
    (["3", "AA101", ""], ["課程 KA101 KA101課", "KA101：AA101 → DD101"]),
    (["4", "S001", "A001", "說明會", "2026-11-02", "08:30", "09:30", "10", "講座", "", "FF101", *CONDITIONS],
     ["已報名活動 A001 說明會", "保留 KB101｜放棄 KA101｜新增 NA101"]),
    (["1", "S001", "KA101", "25", "", "", "", ""], ["沒有可行的替代方案", "最低學分 25 超過學分上限 24"]),
    (["1", "S001", "KA101", "abc"], ["錯誤：最低學分必須是整數"]),
    (["1", "S999", "KA101"], ["找不到學生：S999"]),
    (["9"], ["錯誤：沒有這個事件"]),
])
def test_menu_simulates_events_without_saving(db, monkeypatch, capsys, answers, expected):
    output = run_menu(monkeypatch, capsys, db, answers)
    for text in expected:
        assert text in output


# ---- Iteration 6B：AI 輔助測試（F11）

def test_missing_required_course_is_a_problem(db):
    """原課表沒有衝突，但缺少不可放棄的課程時，不能當成不需調整。"""
    result = reschedule.replan(db, "S001", Conditions(required_ids=("NA101",)))
    assert result.problems == ["缺少不可放棄的課程：NA101 NA101課"]
    assert changes(result)[0] == (("KA101", "KB101"), (), ("NA101",))


def test_affected_students_include_those_who_cannot_walk_in_time(db):
    db["classrooms"]["BB101"].building = "乙"
    graph, _ = campus_map.build_graph(["甲", "乙"], [["甲", "乙", 12]])
    event = reschedule.teacher_changes_time(db, "KB101", {"1": [3]})
    assert reschedule.affected_students(event.db, "KB101") == {}
    affected = reschedule.affected_students(event.db, "KB101", graph)
    assert list(affected) == ["S001"]
    assert "休息 10 分鐘，步行需 12 分鐘" in affected["S001"][0]
    near, _ = campus_map.build_graph(["甲", "乙"], [["甲", "乙", 10]])
    assert reschedule.affected_students(event.db, "KB101", near) == {}


def test_affected_students_ignore_problems_the_event_did_not_cause(db):
    """KA101 和 NB101 原本就衝堂；改 KB101 的時間不該把這位學生列為受影響。"""
    db["enrollments"].append(Enrollment("S001", "NB101"))
    event = reschedule.teacher_changes_time(db, "KB101", {"5": [1]})
    assert reschedule.replan(event.db, "S001", Conditions()).problems != []
    assert reschedule.affected_students(event.db, "KB101") == {}


@pytest.mark.parametrize("answers, expected", [
    (["1", "S001", "KA101", "", "", "", "9:1", ""], "錯誤：星期不合法：9"),
    (["1", "S001", "KA101", "", "", "", "1:x", ""], "錯誤：節次不合法：x"),
    (["1", "S001", "KA101", "-1"], "錯誤：最低學分不可為負數：-1"),
])
def test_menu_rejects_invalid_conditions(db, monkeypatch, capsys, answers, expected):
    output = run_menu(monkeypatch, capsys, db, answers)
    assert expected in output
    assert "保留" not in output


# 第 2 輪：改錯程式後仍通過的地方

def test_affected_students_only_include_enrolled_students(db):
    db["enrollments"].append(Enrollment("S002", "KA101"))  # S002 沒有選 KB101
    event = reschedule.teacher_changes_time(db, "KB101", {"1": [2]})
    assert list(reschedule.affected_students(event.db, "KB101")) == ["S001"]


def test_full_event_only_fills_the_remaining_seats(db):
    db["enrollments"] += [Enrollment("S002", "KA101"), Enrollment("S003", "KA101")]
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    result = reschedule.replan(event.db, "S001", Conditions())
    assert result.problems == ["KA101 KA101課：課程已額滿：30/30"]


def test_credits_equal_to_the_limit_are_allowed(db):
    db["students"]["S001"].credit_limit = 6
    result = reschedule.replan(db, "S001", Conditions(required_ids=("KA101", "KB101")))
    assert result.problems == [] and result.reasons == []
    assert changes(result) == [(("KA101", "KB101"), (), ())]


def test_default_number_of_alternatives(db):
    for number in range(1, 8):
        db["courses"][f"NX10{number}"] = make_course(f"NX10{number}", "FF101", {"5": [number]})
        db["classrooms"][f"GG10{number}"] = Classroom(f"GG10{number}", 30, ["投影機"], "甲")
    event = reschedule.course_becomes_full(db, "S001", "KA101")
    assert len(reschedule.replan(event.db, "S001", Conditions()).alternatives) == 5
    assert len(reschedule.close_classroom(db, "AA101").plans) == 3


def test_room_search_timeout_is_not_reported_as_impossible(db):
    result = reschedule.close_classroom(db, "AA101", timeout_seconds=0)
    assert not result.completed
    assert result.plans == [] and result.reasons == []
