"""Iteration 5C：F7 限制與評分、F8 搜尋演算法、F9 移動時間的整合測試。"""

import copy
import random
from pathlib import Path

import pytest

import best_schedule
import campus_map
import main
import save_load
import schedule_benchmark
from data_formats import Classroom, Course, Enrollment, empty_db

DATA_DIR = str(Path(__file__).resolve().parents[1] / "data")


@pytest.fixture(scope="module")
def real_db():
    return save_load.load_data(DATA_DIR)


@pytest.fixture(scope="module")
def real_graph():
    graph, errors = campus_map.build_graph(*save_load.load_campus_map(DATA_DIR))
    assert errors == []
    return graph


def ids(report):
    return [tuple(course.course_id for course in item.courses) for item in report.recommendations]


def make_course(course_id, classroom, schedule, credit=2, limit=30):
    return Course(course_id, course_id, credit, False, "教師", limit, classroom, schedule)


def make_db(courses):
    """RA、RB、RC 三間教室分別在 A、B、C 棟。"""
    db = empty_db()
    for name in "ABC":
        db["classrooms"][f"R{name}"] = Classroom(f"R{name}", 60, [], name)
    db["courses"] = {course.course_id: course for course in courses}
    return db


# A-B 5 分鐘、B-C 5 分鐘、A-C 直達 30 分鐘（最短 10 分鐘）；D 無法到達
GRAPH, _ = campus_map.build_graph(["A", "B", "C", "D"], [["A", "B", 5], ["B", "C", 5], ["A", "C", 30]])
FAR_GRAPH, _ = campus_map.build_graph(["A", "B", "C"], [["A", "B", 15], ["B", "C", 15]])


@pytest.mark.parametrize("algorithm", ["backtracking", "exhaustive"])
def test_every_constraint_is_applied_together(algorithm):
    db = make_db([
        make_course("REQ", "RA", {"1": [1]}, credit=3),
        make_course("OK1", "RA", {"1": [2]}),            # 同棟，可行
        make_course("OK2", "RB", {"2": [3]}),            # 不同天，可行
        make_course("CLASH", "RA", {"1": [1]}),          # 和必修衝堂
        make_course("FULL", "RA", {"3": [1]}, limit=1),  # 額滿
        make_course("BLOCK", "RA", {"5": [1]}),          # 禁排時段
        make_course("FAR", "RB", {"1": [2]}),            # 休息 10 分鐘走不到（15 分鐘）
        make_course("HEAVY", "RA", {"4": [1]}, credit=9),  # 超過學分上限
    ])
    db["enrollments"].append(Enrollment("S001", "FULL"))
    before = copy.deepcopy(db)

    report = best_schedule.search_schedules(
        db, ["REQ"], ["OK1", "OK2", "CLASH", "FULL", "BLOCK", "FAR", "HEAVY"], 5, 7, {"5": [1]},
        {"preferred_courses": ["OK2"]}, FAR_GRAPH, algorithm,
    )

    # 手算分數（預設權重）：
    # OK1+REQ：1 天、早八 1、相鄰 1 → -3-3+1 = -5
    # OK2+REQ：2 天、早八 1、偏好 1/2 → -6-3+2 = -7
    # 三門全選：2 天、早八 1、相鄰 1、偏好 1/3 → -6-3+1+4/3
    assert ids(report) == [("OK1", "REQ"), ("OK1", "OK2", "REQ"), ("OK2", "REQ")]
    assert [item.score for item in report.recommendations] == pytest.approx([-5, -8 + 4 / 3, -7])
    assert report.completed is True
    assert db == before


@pytest.mark.parametrize("use_map", [False, True])
@pytest.mark.parametrize("size", schedule_benchmark.SIZES)
def test_both_algorithms_agree_on_real_courses(real_db, real_graph, size, use_map):
    graph = real_graph if use_map else None
    full, pruned = schedule_benchmark.compare(real_db, size, graph)

    assert full.recommendations == pruned.recommendations  # 課表、分數、排序都相同
    assert full.recommendations
    assert full.nodes == 2 ** (size + 1) - 1
    assert pruned.nodes < full.nodes
    assert schedule_benchmark.agreement(full, pruned) is True


@pytest.mark.parametrize("size", schedule_benchmark.SIZES)
def test_map_removes_exactly_the_travel_rejections(real_db, real_graph, size):
    case = schedule_benchmark.make_case(size)
    without_map = best_schedule.search_schedules(real_db, **case)
    with_map = best_schedule.search_schedules(real_db, **case, campus_graph=real_graph)
    rejected = best_schedule.travel_rejections(real_db, **case, preferences=None, campus_graph=real_graph)

    rejected_ids = {tuple(course.course_id for course in item.courses) for item, _ in rejected}
    assert rejected_ids
    assert set(ids(with_map)) == set(ids(without_map)) - rejected_ids
    assert with_map.nodes < without_map.nodes  # 移動時間也用來提早剪枝


def test_random_cases_match_exhaustive_search():
    """固定種子的 200 組小型情境；含找不到教室、無法到達、額滿、跨日與連續節次。"""
    rng = random.Random(5)
    with_solutions = 0
    for _ in range(200):
        names = ["A", "B", "C", "D"]
        routes = [[a, b, rng.randint(1, 40)] for i, a in enumerate(names) for b in names[i + 1:] if rng.random() < 0.6]
        graph, _ = campus_map.build_graph(names, routes)
        courses = []
        for number in range(8):
            schedule = {}
            for day in rng.sample(["1", "2"], rng.randint(1, 2)):
                start = rng.randint(1, 7)
                schedule[day] = list(range(start, start + rng.randint(1, 2)))
            courses.append(make_course(
                f"C{number}", rng.choice(["RA", "RB", "RC", "RD", "XX"]), schedule, rng.randint(1, 3), rng.randint(0, 5),
            ))
        db = make_db(courses)
        db["classrooms"]["RD"] = Classroom("RD", 60, [], "D")
        args = (db, ["C0"], [f"C{number}" for number in range(1, 8)], rng.randint(1, 4), rng.randint(4, 9),
                {"1": [rng.randint(1, 8)]}, {"preferred_courses": ["C1", "C2"]}, graph)
        full = best_schedule.search_schedules(*args, algorithm="exhaustive")
        pruned = best_schedule.search_schedules(*args, algorithm="backtracking")
        assert full.recommendations == pruned.recommendations
        with_solutions += bool(full.recommendations)
    assert with_solutions > 20


def test_course_in_between_keeps_a_walkable_schedule():
    # A → C 要經過 B；三堂連續課每段 5 分鐘，可行，不可因為 A-C 直達 30 分鐘而誤刪
    db = make_db([
        make_course("C1", "RA", {"1": [1]}), make_course("C2", "RB", {"1": [2]}), make_course("C3", "RC", {"1": [3]}),
    ])
    report = best_schedule.search_schedules(db, ["C1"], ["C2", "C3"], 6, 6, {}, campus_graph=GRAPH)
    assert ids(report) == [("C1", "C2", "C3")]


def test_required_courses_that_cannot_walk_have_no_schedule():
    db = make_db([make_course("C1", "RA", {"1": [1]}), make_course("C2", "RB", {"1": [2]})])
    for algorithm in best_schedule.ALGORITHMS:
        report = best_schedule.search_schedules(db, ["C1", "C2"], [], 0, 9, {}, None, FAR_GRAPH, algorithm)
        assert report.recommendations == []
        assert report.completed is True


def test_old_interface_returns_the_same_ranking(real_db, real_graph):
    case = schedule_benchmark.make_case(12)
    assert best_schedule.search_best_schedules(real_db, **case, campus_graph=real_graph) == (
        best_schedule.search_schedules(real_db, **case, campus_graph=real_graph).recommendations
    )


def test_timeout_is_reported_as_incomplete(real_db):
    for algorithm in best_schedule.ALGORITHMS:
        report = best_schedule.search_schedules(
            real_db, **schedule_benchmark.make_case(8), algorithm=algorithm, timeout_seconds=0,
        )
        assert report.completed is False
        assert report.nodes == 0
    full, pruned = schedule_benchmark.compare(real_db, 8, None, timeout_seconds=0)
    assert schedule_benchmark.agreement(full, pruned) is None


def test_invalid_algorithm_and_timeout_are_rejected(real_db):
    case = schedule_benchmark.make_case(8)
    with pytest.raises(ValueError):
        best_schedule.search_schedules(real_db, **case, algorithm="random")
    for timeout in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            best_schedule.search_schedules(real_db, **case, timeout_seconds=timeout)


def test_benchmark_report_lists_every_size_map_and_algorithm(real_db, real_graph):
    lines = schedule_benchmark.report_lines(real_db, real_graph, repeats=1)
    rows = [line for line in lines if line.startswith("| ") and "候選" not in line]
    assert len(rows) == 12
    assert all("完成" in row and "一致" in row and "不一致" not in row for row in rows)

    timed_out = schedule_benchmark.report_lines(real_db, real_graph, timeout_seconds=0, repeats=1)
    assert sum("未完成" in line and "無法判定" in line for line in timed_out) == 12


def test_benchmark_reports_missing_courses():
    lines = schedule_benchmark.report_lines(empty_db(), {}, repeats=1)
    assert len(lines) == 1
    assert "找不到課程" in lines[0]


def test_menu_shows_search_statistics_and_limits_long_lists(monkeypatch, capsys, real_db, real_graph):
    case = schedule_benchmark.make_case(12)
    inputs = iter(["LS101", " ".join(case["elective_ids"]), "9", "12", "5:1", "KS101", "y", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(inputs))
    monkeypatch.setattr(main, "DATA_DIR", DATA_DIR)

    main.best_schedule_menu(real_db)

    output = capsys.readouterr().out
    expected = best_schedule.search_schedules(
        real_db, **case, preferences={"preferred_courses": ["KS101"]}, campus_graph=real_graph,
    )
    assert f"回溯搜尋：{expected.nodes} 個節點" in output
    assert f"可行課表共 {len(expected.recommendations)} 組，列出分數最高的 {main.MAX_SHOWN} 組" in output
    assert f"\n{main.MAX_SHOWN}. " in output
    assert f"\n{main.MAX_SHOWN + 1}. " not in output
    assert output.count("不可行：") == main.MAX_SHOWN


def test_menu_warns_when_search_is_incomplete(monkeypatch, capsys, real_db):
    inputs = iter(["LS101", "KS101", "1", "9", "", "", "n", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(inputs))
    monkeypatch.setattr(main, "SEARCH_TIMEOUT", 0)

    main.best_schedule_menu(real_db)

    output = capsys.readouterr().out
    assert "未完成" in output
    assert "沒有符合所有必要條件的課表" not in output


def test_comparison_menu_uses_real_courses_and_map(monkeypatch, capsys, real_db):
    monkeypatch.setattr(main, "DATA_DIR", DATA_DIR)
    main.search_comparison_menu(real_db)
    output = capsys.readouterr().out
    assert "F7＋F8＋F9" in output
    assert output.count("| 含移動時間 |") == 6
