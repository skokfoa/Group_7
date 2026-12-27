"""W11 F8：從必修 A 的驗收案例延伸到衝堂、名額與學分邊界。"""
from importlib import import_module

import pytest

from data_formats import Course, Enrollment, empty_db


@pytest.fixture
def db():
    db = empty_db()
    db["courses"] = {
        "A": Course("A", "必修 A", 3, True, "甲", 10, "R1", {"1": [1]}),
        "B": Course("B", "選修 B", 2, False, "乙", 10, "R2", {"1": [1]}),
        "C": Course("C", "選修 C", 2, False, "丙", 10, "R3", {"2": [1]}),
        "D": Course("D", "選修 D", 1, False, "丁", 1, "R4", {"3": [2], "2": [1, 2]}),
    }
    return db


@pytest.fixture(params=["exhaustive_search", "backtracking_search"])
def search(request):
    module = import_module("F8.115590031_F8.search")
    return getattr(module, request.param)


def test_only_a_and_c_are_feasible(search, db):
    result = search(db, required_ids=["A"], elective_ids=["B", "C"],
                    min_credits=5, max_credits=5, blocked={})
    assert result.solutions == [("A", "C")]


def test_multiple_days_and_inclusive_limits(search, db):
    # B 與 A 衝堂，D 的第二個上課日與 C 衝堂。
    result = search(db, ["A"], ["B", "C", "D"], 3, 6, {})
    assert sorted(result.solutions) == [("A",), ("A", "C"), ("A", "D")]


def test_full_and_blocked_courses(search, db):
    db["enrollments"].append(Enrollment("S1", "D"))
    assert search(db, ["A"], ["D", "C"], 3, 5, {}).solutions == [("A",), ("A", "C")]
    assert search(db, ["D"], [], 1, 5, {}).solutions == []
    assert search(db, ["A"], ["C"], 5, 5, {"2": [1]}).solutions == []
    assert search(db, ["A"], [], 3, 3, {"1": [1]}).solutions == []


def test_normalize_repeated_ids(search, db):
    result = search(db, ["A", "A"], ["A", "C", "C"], 5, 5, {})
    assert result.solutions == [("A", "C")]


def test_empty_and_impossible_inputs(search, db):
    assert search(db, [], [], 0, 0, {}).solutions == [()]
    assert search(db, [], ["C"], 3, 4, {}).solutions == []
    assert search(db, ["A", "B"], [], 5, 5, {}).solutions == []
    assert search(db, [], ["missing"], 0, 2, {}).solutions == []
    assert search(db, [], ["C"], 4, 3, {}).solutions == []


def test_node_counts_and_pruning(db):
    module = import_module("F8.115590031_F8.search")
    args = (db, ["A"], ["B", "C", "D"], 4, 5, {})
    full = module.exhaustive_search(*args)
    pruned = module.backtracking_search(*args)
    assert sorted(full.solutions) == sorted(pruned.solutions) == [("A", "C"), ("A", "D")]
    assert full.nodes == 15  # 根節點加上三層選或不選的完整二元樹
    assert 0 < pruned.nodes < full.nodes
    assert module.backtracking_search(db, [], ["B", "C"], 5, 6, {}).nodes == 1


def test_timeout_and_metrics(search, db):
    result = search(db, [], ["A", "B"], 0, 5, {}, timeout_seconds=0)
    assert not result.completed
    assert result.nodes == 0 and result.solutions == []
    assert result.elapsed_seconds >= 0
    assert search(db, [], [], 0, 0, {}).completed
    for limit in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            search(db, [], [], 0, 0, {}, timeout_seconds=limit)
