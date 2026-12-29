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

    if minimum > maximum or any(k not in courses for k in required + options):
        result.elapsed_seconds = perf_counter() - start
        return result

    # 只轉換一次時段與名額資料，兩種方法仍使用相同的完整候選清單。
    keys = required + options
    slots = {k: _slots(courses[k].schedule) for k in keys}
    full = {k for k in keys if count_enrolled(db, k) >= courses[k].students_limit}
    unavailable = _slots(blocked)
    n = len(options)

    def enter_node():
        if not result.completed:
            return False
        if perf_counter() - start >= timeout:
            result.completed = False
            return False
        result.nodes += 1
        return True

    def enumerate_all(index, chosen):
        if not enter_node():
            return
        if index < n:
            enumerate_all(index + 1, chosen)
            enumerate_all(index + 1, chosen + (options[index],))
            return

        credits = sum(courses[k].credit for k in chosen)
        if not minimum <= credits <= maximum:
            return
        occupied = unavailable.copy()
        for key in chosen:
            if key in full or not occupied.isdisjoint(slots[key]):
                return
            occupied.update(slots[key])
        result.solutions.append(tuple(sorted(chosen)))

    def backtrack(index, chosen, credits, occupied):
        if not enter_node():
            return
        # 即使後面每門都選，仍不到最低學分。
        if credits > maximum or credits + remaining[index] < minimum:
            return
        if index == n:
            result.solutions.append(tuple(sorted(chosen)))
            return

        key = options[index]
        backtrack(index + 1, chosen, credits, occupied)
        new_credits = credits + courses[key].credit
        if key not in full and new_credits <= maximum and occupied.isdisjoint(slots[key]):
            backtrack(index + 1, chosen + (key,), new_credits, occupied | slots[key])

    if prune:
        # remaining[i] 是第 i 門起所有候選課的學分總和，作為可取得學分的上界。
        remaining = [0] * (n + 1)
        for i in range(n - 1, -1, -1):
            remaining[i] = remaining[i + 1] + courses[options[i]].credit
        occupied = unavailable.copy()
        for key in required:
            if key in full or not occupied.isdisjoint(slots[key]):
                break
            occupied.update(slots[key])
        else:
            backtrack(0, required, sum(courses[k].credit for k in required), occupied)
    else:
        enumerate_all(0, required)
    result.elapsed_seconds = perf_counter() - start
    return result
