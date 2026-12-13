"""Compare exhaustive and backtracking searches for conflict-free schedules."""

import argparse
import math
import time
from dataclasses import dataclass
from typing import FrozenSet, Iterable, Optional, Tuple


@dataclass(frozen=True)
class Course:
    """A course and the time slots it occupies."""

    course_id: str
    time_slots: FrozenSet[str]

    def __post_init__(self):
        if not isinstance(self.course_id, str) or not self.course_id.strip():
            raise ValueError("course_id must be a non-empty string")
        if isinstance(self.time_slots, str):
            raise ValueError("time_slots must be an iterable of slot names")
        slots = frozenset(self.time_slots)
        if any(not isinstance(slot, str) or not slot for slot in slots):
            raise ValueError("time slot names must be non-empty strings")
        object.__setattr__(self, "time_slots", slots)


@dataclass(frozen=True)
class SearchResult:
    """Metrics and solutions; nodes are visited combination-prefix states."""

    solutions: Tuple[Tuple[str, ...], ...]
    nodes: int
    elapsed_seconds: float
    completed: bool

    @property
    def feasible_count(self):
        return len(self.solutions)


def _validate_search(courses, required_count, timeout_seconds):
    course_list = tuple(courses)
    if any(not isinstance(course, Course) for course in course_list):
        raise ValueError("courses must contain only Course instances")
    course_ids = [course.course_id for course in course_list]
    if len(set(course_ids)) != len(course_ids):
        raise ValueError("course_id values must be unique")
    if isinstance(required_count, bool) or not isinstance(required_count, int):
        raise ValueError("required_count must be an integer")
    if not 0 <= required_count <= len(course_list):
        raise ValueError("required_count must be between zero and course count")
    if timeout_seconds is not None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds)
            or timeout_seconds < 0
        ):
            raise ValueError("timeout_seconds must be a finite non-negative number")
    return course_list


def _result(solutions, nodes, started_at, completed):
    return SearchResult(
        solutions=tuple(solutions),
        nodes=nodes,
        elapsed_seconds=time.perf_counter() - started_at,
        completed=completed,
    )


def _has_conflict(occupied_slots, course):
    return bool(occupied_slots.intersection(course.time_slots))


def exhaustive_search(
    courses: Iterable[Course],
    required_count: int,
    timeout_seconds: Optional[float] = None,
) -> SearchResult:
    """Generate every complete combination and test its time-slot conflicts."""
    course_list = _validate_search(courses, required_count, timeout_seconds)
    started_at = time.perf_counter()
    deadline = None if timeout_seconds is None else started_at + timeout_seconds
    solutions = []
    nodes = 0
    completed = True
    selected = []

    def visit(start_index):
        nonlocal nodes, completed
        if deadline is not None and time.perf_counter() >= deadline:
            completed = False
            return
        nodes += 1

        if len(selected) == required_count:
            occupied_slots = set()
            for course in selected:
                if _has_conflict(occupied_slots, course):
                    return
                occupied_slots.update(course.time_slots)
            solutions.append(tuple(course.course_id for course in selected))
            return

        needed = required_count - len(selected)
        last_start = len(course_list) - needed + 1
        for index in range(start_index, last_start):
            if deadline is not None and time.perf_counter() >= deadline:
                completed = False
                return
            selected.append(course_list[index])
            visit(index + 1)
            selected.pop()
            if not completed:
                return

    visit(0)

    return _result(solutions, nodes, started_at, completed)


def backtracking_search(
    courses: Iterable[Course],
    required_count: int,
    timeout_seconds: Optional[float] = None,
) -> SearchResult:
    """Prune any partial schedule as soon as a time-slot conflict is found."""
    course_list = _validate_search(courses, required_count, timeout_seconds)
    started_at = time.perf_counter()
    deadline = None if timeout_seconds is None else started_at + timeout_seconds
    solutions = []
    selected = []
    occupied_slots = set()
    nodes = 0
    completed = True

    def visit(start_index):
        nonlocal nodes, completed
        if deadline is not None and time.perf_counter() >= deadline:
            completed = False
            return

        nodes += 1
        if len(selected) == required_count:
            solutions.append(tuple(course.course_id for course in selected))
            return

        needed = required_count - len(selected)
        last_start = len(course_list) - needed + 1
        for index in range(start_index, last_start):
            if deadline is not None and time.perf_counter() >= deadline:
                completed = False
                return
            course = course_list[index]
            if _has_conflict(occupied_slots, course):
                continue
            selected.append(course)
            occupied_slots.update(course.time_slots)
            visit(index + 1)
            for slot in course.time_slots:
                occupied_slots.remove(slot)
            selected.pop()
            if not completed:
                return

    visit(0)
    return _result(solutions, nodes, started_at, completed)


def build_benchmark_case(candidate_count):
    """Build cases selecting four courses across four recurring time slots."""
    if candidate_count not in (8, 12, 16):
        raise ValueError("candidate_count must be 8, 12, or 16")
    courses = [
        Course("C{:02d}".format(index + 1), {"slot-{}".format(index % 4)})
        for index in range(candidate_count)
    ]
    return courses, 4


def _comparison_rows(timeout_seconds):
    rows = []
    for candidate_count in (8, 12, 16):
        courses, required_count = build_benchmark_case(candidate_count)
        exhaustive = exhaustive_search(courses, required_count, timeout_seconds)
        backtracking = backtracking_search(courses, required_count, timeout_seconds)
        same_solutions = (
            exhaustive.completed
            and backtracking.completed
            and set(exhaustive.solutions) == set(backtracking.solutions)
        )
        equality = "一致" if same_solutions else "未驗證"
        for algorithm, result in (
            ("窮舉", exhaustive),
            ("回溯", backtracking),
        ):
            rows.append(
                (
                    candidate_count,
                    required_count,
                    algorithm,
                    result.nodes,
                    "{:.9f}".format(result.elapsed_seconds),
                    result.feasible_count,
                    "完成" if result.completed else "逾時未完成",
                    equality,
                )
            )
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="比較窮舉與回溯課程搜尋，顯示 Markdown 指標表。"
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="每種演算法每組資料的秒數上限（預設 5 秒）",
    )
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout) or args.timeout < 0:
        parser.error("--timeout 必須是有限的非負秒數")

    print("| 候選課程數 | 選課門數 | 演算法 | 搜尋節點數 | 執行秒數 | 可行解數 | 狀態 | 解集合 |")
    print("|---:|---:|---|---:|---:|---:|---|---|")
    for row in _comparison_rows(args.timeout):
        print("| {} | {} | {} | {} | {} | {} | {} | {} |".format(*row))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())