from data_formats import Classroom, Course, Enrollment, empty_db
import best_schedule
from best_schedule import search_best_schedules


def make_db():
    db = empty_db()
    db["classrooms"]["EN201"] = Classroom("EN201", 60, [], "綜合科館")
    db["courses"] = {
        "CS101": Course("CS101", "計算機概論", 3, True, "李老師", 30, "EN201", {"1": [2, 3]}),
        "CS201": Course("CS201", "資料結構", 3, False, "王老師", 30, "EN201", {"2": [2, 3]}),
        "CS202": Course("CS202", "演算法", 3, False, "陳老師", 30, "EN201", {"2": [3, 4]}),
        "CS203": Course("CS203", "資料庫", 3, False, "林老師", 30, "EN201", {"3": [1, 2]}),
        "CS204": Course("CS204", "網路", 2, False, "黃老師", 1, "EN201", {"4": [4, 5]}),
    }
    db["enrollments"].append(Enrollment("S001", "CS204"))
    return db


def result_ids(result):
    return [course.course_id for course in result.courses]


def test_required_courses_are_in_every_recommendation():
    results = search_best_schedules(make_db(), ["CS101"], ["CS201", "CS202", "CS203"], 6, 9, {})

    assert results
    assert all("CS101" in result_ids(result) for result in results)
    assert all(6 <= result.credits <= 9 for result in results)


def test_search_removes_conflicts_full_courses_and_blocked_slots():
    results = search_best_schedules(
        make_db(), ["CS101"], ["CS201", "CS202", "CS203", "CS204"], 6, 9, {"2": [4], "3": [1]},
    )

    assert [result_ids(result) for result in results] == [["CS101", "CS201"]]


def test_weights_change_the_top_recommendation():
    db = make_db()
    results = search_best_schedules(
        db,
        ["CS101"],
        ["CS201", "CS203"],
        6,
        6,
        {},
        {"weights": {"campus_days": 0, "gaps": 0, "early": 10, "compact": 0, "preferred_courses": 0}},
    )

    assert result_ids(results[0]) == ["CS101", "CS201"]
    assert results[0].metrics["early_slots"] == 0


def test_preferred_course_weight_can_outweigh_day_penalty():
    db = make_db()
    results = search_best_schedules(
        db,
        ["CS101"],
        ["CS201", "CS203"],
        6,
        6,
        {},
        {"preferred_courses": ["CS203"], "weights": {"campus_days": 1, "gaps": 0, "early": 0, "compact": 0, "preferred_courses": 10}},
    )

    assert result_ids(results[0]) == ["CS101", "CS203"]


def test_impossible_required_course_returns_no_recommendation():
    assert search_best_schedules(make_db(), ["CS204"], [], 2, 4, {}) == []


# ---------- Iteration 5B：F9 移動時間整合至 F7 ----------

def make_travel_db():
    db = make_db()
    db["classrooms"]["FAR1"] = Classroom("FAR1", 60, [], "遠端館")
    db["courses"]["CS205"] = Course("CS205", "作業系統", 3, False, "吳老師", 30, "FAR1", {"1": [4]})
    db["courses"]["CS206"] = Course("CS206", "編譯器", 3, False, "周老師", 30, "EN201", {"1": [4]})
    return db


def test_campus_graph_removes_schedules_that_cannot_walk_in_time():
    import campus_map

    graph, _ = campus_map.build_graph(["綜合科館", "遠端館"], [["綜合科館", "遠端館", 15]])
    db = make_travel_db()

    without_map = search_best_schedules(db, ["CS101"], ["CS205", "CS206"], 6, 6, {})
    with_map = search_best_schedules(db, ["CS101"], ["CS205", "CS206"], 6, 6, {}, campus_graph=graph)

    assert sorted(result_ids(result) for result in without_map) == [["CS101", "CS205"], ["CS101", "CS206"]]
    assert [result_ids(result) for result in with_map] == [["CS101", "CS206"]]


def test_campus_graph_allows_short_walk():
    import campus_map

    graph, _ = campus_map.build_graph(["綜合科館", "遠端館"], [["綜合科館", "遠端館", 10]])

    results = search_best_schedules(make_travel_db(), ["CS101"], ["CS205"], 6, 6, {}, campus_graph=graph)

    assert [result_ids(result) for result in results] == [["CS101", "CS205"]]


def test_travel_rejections_list_infeasible_schedules_with_reasons():
    import campus_map

    graph, _ = campus_map.build_graph(["綜合科館", "遠端館"], [["綜合科館", "遠端館", 15]])

    rejected = best_schedule.travel_rejections(
        make_travel_db(), ["CS101"], ["CS205", "CS206"], 6, 6, {}, None, graph,
    )

    assert [result_ids(result) for result, _ in rejected] == [["CS101", "CS205"]]
    assert len(rejected[0][1]) == 1
    assert "休息 10 分鐘，步行需 15 分鐘" in rejected[0][1][0]


def test_travel_rejections_empty_when_every_walk_fits():
    import campus_map

    graph, _ = campus_map.build_graph(["綜合科館", "遠端館"], [["綜合科館", "遠端館", 10]])

    assert best_schedule.travel_rejections(
        make_travel_db(), ["CS101"], ["CS205", "CS206"], 6, 6, {}, None, graph,
    ) == []
