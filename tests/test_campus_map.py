"""F9 校園移動路徑規劃測試（TDD：先寫測試，再實作 campus_map.py）。"""

import json

from data_formats import Classroom, Course, empty_db
import campus_map
import save_load
import time_rules


# 測試用小地圖：
#   A ─1─ B ─1─ C ─1─ D        （A 到 D 走 B、C：3 站、3 分鐘）
#   A ────────10────────── D    （A 直達 D：1 站、10 分鐘）
#   E 不和任何建築物相連
BUILDINGS = ["A", "B", "C", "D", "E"]
ROUTES = [["A", "B", 1], ["B", "C", 1], ["C", "D", 1], ["A", "D", 10]]


def make_graph():
    graph, errors = campus_map.build_graph(BUILDINGS, ROUTES)
    assert errors == []
    return graph


# ---------- 建立 Graph ----------

def test_build_graph_is_undirected_with_walking_minutes():
    graph = make_graph()

    assert graph["A"] == {"B": 1, "D": 10}
    assert graph["D"] == {"C": 1, "A": 10}
    assert graph["E"] == {}


def test_build_graph_reports_and_skips_invalid_routes():
    graph, errors = campus_map.build_graph(
        ["A", "B"],
        [["A", "B", 3], ["A", "X", 2], ["A", "A", 1], ["B", "A", 0], ["A", "B", 5], ["A", "B", "3"]],
    )

    assert graph == {"A": {"B": 3}, "B": {"A": 3}}
    assert errors == [
        "路線的建築物不存在：A-X",
        "路線起點和終點不能相同：A-A",
        "步行時間必須為正整數：B-A 0",
        "路線重複：A-B",
        "步行時間必須為正整數：A-B 3",
    ]


# ---------- BFS（每條路線成本相同，找最少站數） ----------

def test_bfs_finds_path_with_fewest_routes():
    assert campus_map.bfs_path(make_graph(), "A", "D") == ["A", "D"]


def test_bfs_same_building_unreachable_and_unknown():
    graph = make_graph()

    assert campus_map.bfs_path(graph, "B", "B") == ["B"]
    assert campus_map.bfs_path(graph, "A", "E") is None
    assert campus_map.bfs_path(graph, "A", "Z") is None


# ---------- Dijkstra（路線步行時間不同，找最短時間） ----------

def test_dijkstra_finds_fastest_path_not_fewest_routes():
    assert campus_map.dijkstra_path(make_graph(), "A", "D") == (["A", "B", "C", "D"], 3)


def test_dijkstra_same_building_unreachable_and_unknown():
    graph = make_graph()

    assert campus_map.dijkstra_path(graph, "C", "C") == (["C"], 0)
    assert campus_map.dijkstra_path(graph, "A", "E") is None
    assert campus_map.dijkstra_path(graph, "Z", "A") is None


def test_dijkstra_tie_breaks_by_building_name():
    graph, _ = campus_map.build_graph(
        ["S", "X", "Y", "T"], [["S", "Y", 2], ["Y", "T", 2], ["S", "X", 2], ["X", "T", 2]],
    )

    assert campus_map.dijkstra_path(graph, "S", "T") == (["S", "X", "T"], 4)


def test_bfs_and_dijkstra_agree_when_all_routes_cost_the_same():
    graph, _ = campus_map.build_graph(BUILDINGS, [[a, b, 1] for a, b, _ in ROUTES])

    for start in BUILDINGS:
        for goal in BUILDINGS:
            path = campus_map.bfs_path(graph, start, goal)
            result = campus_map.dijkstra_path(graph, start, goal)
            if path is None:
                assert result is None
            else:
                assert len(path) - 1 == result[1]


def test_travel_minutes():
    graph = make_graph()

    assert campus_map.travel_minutes(graph, "A", "D") == 3
    assert campus_map.travel_minutes(graph, "A", "A") == 0
    assert campus_map.travel_minutes(graph, "A", "E") is None


# ---------- 節次時間 ----------

def test_period_start_and_end_minutes():
    assert time_rules.period_start_minutes(1) == 8 * 60 + 10
    assert time_rules.period_end_minutes(1) == 9 * 60
    assert time_rules.period_start_minutes(12) == 19 * 60 + 10
    assert time_rules.period_start_minutes(2) - time_rules.period_end_minutes(1) == 10


# ---------- 移動時間納入課表可行性 ----------

def make_db():
    db = empty_db()
    db["classrooms"] = {
        "RA": Classroom("RA", 50, [], "A"),
        "RA2": Classroom("RA2", 50, [], "A"),
        "RB": Classroom("RB", 50, [], "B"),
        "RD": Classroom("RD", 50, [], "D"),
        "RE": Classroom("RE", 50, [], "E"),
    }
    return db


def course(course_id, classroom, schedule, credit=2):
    return Course(course_id, course_id, credit, False, "老師", 30, classroom, schedule)


def test_back_to_back_courses_too_far_apart_are_infeasible():
    # 第 2、3 節之間只休息 10 分鐘，但 A → B → D 最快要 12 分鐘 → 不可行
    graph, _ = campus_map.build_graph(["A", "B", "D", "E"], [["A", "B", 6], ["B", "D", 6]])
    db = make_db()
    courses = [course("C1", "RA", {"1": [2]}), course("C2", "RD", {"1": [3]})]

    assert campus_map.travel_problems(db, courses, graph) == [
        "星期一第 2 節 C1（A）→ 第 3 節 C2（D）：休息 10 分鐘，步行需 12 分鐘",
    ]


def test_close_buildings_same_building_and_long_break_are_feasible():
    graph = make_graph()
    db = make_db()
    courses = [
        course("C1", "RA", {"1": [1]}),
        course("C2", "RA2", {"1": [2]}),   # 同一棟，0 分鐘
        course("C3", "RB", {"1": [3]}),    # A→B 1 分鐘
        course("C4", "RD", {"1": [5]}),    # 中間空一節，休息 70 分鐘
    ]

    assert campus_map.travel_problems(db, courses, graph) == []


def test_same_course_consecutive_periods_need_no_travel():
    db = make_db()
    courses = [course("C1", "RA", {"1": [1, 2, 3]})]

    assert campus_map.travel_problems(db, courses, make_graph()) == []


def test_unreachable_or_unknown_building_is_reported():
    db = make_db()
    courses = [
        course("C1", "RA", {"2": [1]}),
        course("C2", "RE", {"2": [2]}),
        course("C3", "XX999", {"3": [1]}),
        course("C4", "RA", {"3": [2]}),
    ]

    assert campus_map.travel_problems(db, courses, make_graph()) == [
        "星期二第 1 節 C1（A）→ 第 2 節 C2（E）：無法步行到達",
        "星期三第 1 節 C3（未知建築物）→ 第 2 節 C4（A）：找不到教室 XX999 的建築物",
    ]


# ---------- 校園地圖資料 ----------

def test_campus_map_data_meets_size_requirement_and_covers_classrooms():
    buildings, routes = save_load.load_campus_map("data")
    graph, errors = campus_map.build_graph(buildings, routes)
    db = save_load.load_data("data")

    assert errors == []
    assert len(buildings) >= 10
    assert len(routes) >= 15
    assert len({minutes for _, _, minutes in routes}) > 1  # 步行時間不同 → 需要 Dijkstra
    for classroom in db["classrooms"].values():
        assert classroom.building in graph
    for start in buildings:
        assert all(campus_map.dijkstra_path(graph, start, goal) for goal in buildings)


def test_load_campus_map_skips_broken_records(tmp_path):
    (tmp_path / "campus_map.json").write_text(
        json.dumps({"buildings": ["A", "B", 3], "routes": [["A", "B", 4], ["A"], "bad"]}),
        encoding="utf-8",
    )

    assert save_load.load_campus_map(str(tmp_path)) == (["A", "B"], [["A", "B", 4]])


def test_load_campus_map_missing_file_is_empty(tmp_path):
    assert save_load.load_campus_map(str(tmp_path)) == ([], [])
