"""用 F7 的可行組合作為第三方對照，避免兩種搜尋同時漏掉相同的解。"""
from importlib import import_module
from pathlib import Path

import pytest

from best_schedule import search_best_schedules
from save_load import load_data


def benchmark_module():
    return import_module("F8.115590031_F8.benchmark")


@pytest.mark.parametrize("size", [8, 12, 16])
def test_compare_real_courses_with_f7(size):
    benchmark = benchmark_module()
    db = load_data(Path(__file__).resolve().parents[2] / "data")
    case = benchmark.make_case(size)
    assert len(set(case["elective_ids"])) == size
    assert not set(case["required_ids"]) & set(case["elective_ids"])
    full, pruned = benchmark.compare(db, size)
    expected = {tuple(c.course_id for c in plan.courses)
                for plan in search_best_schedules(db, **case)}
    assert expected
    assert full.completed and pruned.completed
    assert full.nodes == 2 ** (size + 1) - 1
    assert 0 < pruned.nodes < full.nodes
    for result in (full, pruned):
        assert len(result.solutions) == len(expected)
        assert set(result.solutions) == expected
    assert benchmark.agreement(full, pruned) is True


def test_equal_count_does_not_prove_same_solutions():
    benchmark = benchmark_module()
    module = import_module("F8.115590031_F8.search")
    left = module.SearchResult([("A", "B")])
    right = module.SearchResult([("A", "C")])
    assert benchmark.agreement(left, right) is False


def test_timeout_is_not_a_match(capsys):
    benchmark = benchmark_module()
    db = load_data(Path(__file__).resolve().parents[2] / "data")
    full, pruned = benchmark.compare(db, 8, timeout_seconds=0)
    assert benchmark.agreement(full, pruned) is None
    assert benchmark.main(timeout_seconds=0) != 0
    output = capsys.readouterr().out
    assert "未完成" in output and "無法判定" in output


def test_report_contains_both_algorithms_and_metrics(capsys):
    benchmark = benchmark_module()
    assert benchmark.main() == 0
    output = capsys.readouterr().out
    for label in ("節點", "秒", "可行解", "解集合", "完成"):
        assert label in output
    for size in (8, 12, 16):
        for method in ("窮舉", "回溯"):
            assert f"| {size} | {method} |" in output
    assert "不一致" not in output
