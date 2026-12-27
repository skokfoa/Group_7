"""W11 F8：比較完整列舉與提前剪枝兩種搜尋。"""
from dataclasses import dataclass
from math import isfinite
from time import perf_counter

from manage_courses import count_enrolled


@dataclass
class SearchResult:
    solutions: list[tuple[str, ...]]
    nodes: int = 0
    elapsed_seconds: float = 0.0
    completed: bool = True


def exhaustive_search(db, required_ids, elective_ids, min_credits, max_credits,
                      blocked, timeout_seconds=5.0):
    """走訪所有選修子集合，在葉節點才檢查選課條件。"""
    return _search(db, required_ids, elective_ids, min_credits, max_credits,
                   blocked, timeout_seconds, prune=False)


def backtracking_search(db, required_ids, elective_ids, min_credits, max_credits,
                        blocked, timeout_seconds=5.0):
    """每次選課後檢查限制，提早停止不可能成功的分支。"""
    return _search(db, required_ids, elective_ids, min_credits, max_credits,
                   blocked, timeout_seconds, prune=True)


def _slots(schedule):
    return {(day, period) for day, periods in schedule.items() for period in periods}


def _search(db, required_ids, elective_ids, minimum, maximum, blocked, timeout, prune):
    if not isfinite(timeout) or timeout < 0:
        raise ValueError("時間上限須為非負有限秒數")
    start = perf_counter()
    result = SearchResult([])
    required = tuple(dict.fromkeys(required_ids))
    options = tuple(key for key in dict.fromkeys(elective_ids) if key not in required)
    courses = db["courses"]

    def visit(index, chosen):
        if perf_counter() - start >= timeout:
            result.completed = False
            return
        result.nodes += 1
        if prune or index == len(options):
            credits = 0
            occupied = _slots(blocked)
            for key in chosen:
                course = courses[key]
                slots = _slots(course.schedule)
                if occupied & slots or count_enrolled(db, key) >= course.students_limit:
                    return
                occupied.update(slots)
                credits += course.credit
            if credits > maximum:
                return
            if index == len(options):
                if credits >= minimum:
                    result.solutions.append(tuple(sorted(chosen)))
                return
            if credits + sum(courses[k].credit for k in options[index:]) < minimum:
                return

        visit(index + 1, chosen)
        if result.completed:
            visit(index + 1, chosen + (options[index],))

    if minimum <= maximum and all(k in courses for k in required + options):
        visit(0, required)
    result.elapsed_seconds = perf_counter() - start
    return result
