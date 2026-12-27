"""以固定亂數種子重現小規模選課情境，對照 F7 的可行解。"""
from importlib import import_module
from random import Random

from best_schedule import search_best_schedules
from data_formats import Course, Enrollment, empty_db


def test_cross_check_100_small_schedules():
    search = import_module("F8.115590031_F8.search")
    rng = Random(115590031)
    for case in range(100):
        db = empty_db()
        ids = [f"C{i}" for i in range(rng.randint(2, 8))]
        split = rng.randint(0, 2)
        for i, key in enumerate(ids):
            day = str(rng.randint(1, 3))
            periods = rng.sample(range(1, 6), rng.randint(1, 2))
            db["courses"][key] = Course(key, key, rng.randint(1, 4), i < split,
                                         "王", 1, "R1", {day: periods})
            if rng.randrange(6) == 0:
                db["enrollments"].append(Enrollment("S1", key))

        minimum = rng.randint(0, 7)
        args = (db, ids[:split], ids[split:], minimum, minimum + rng.randint(0, 5),
                {"1": [rng.randint(1, 5)]})
        expected = sorted(tuple(course.course_id for course in plan.courses)
                          for plan in search_best_schedules(*args))
        for method in (search.exhaustive_search, search.backtracking_search):
            result = method(*args)
            assert result.completed, (case, method.__name__)
            assert sorted(result.solutions) == expected, (case, method.__name__)
