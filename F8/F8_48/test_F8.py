from F8.F8_48.F8 import brute_force, backtracking

def test_brute_force_normal():
    courses = {
        "A": {"credit": 3, "schedule": {1, 2}},
        "B": {"credit": 3, "schedule": {3, 4}},
        "C": {"credit": 2, "schedule": {5, 6}}
    }

    result = brute_force(courses, 5, 6)
    expected = [["A", "B"], ["A", "C"], ["B", "C"]]

    assert result["solution_count"] == 3
    assert sorted(result["solutions"]) == sorted(expected)
def test_brute_force_conflict():
    courses = {
        "A": {"credit": 3, "schedule": {1, 2}},
        "B": {"credit": 3, "schedule": {2, 3}},
        "C": {"credit": 2, "schedule": {5, 6}}
    }

    result = brute_force(courses, 5, 6)
    expected = [ ["A", "C"], ["B", "C"]]

    assert result["solution_count"] == 2
    assert sorted(result["solutions"]) == sorted(expected)
def test_brute_force_credit_limit():
    courses = {
        "A": {"credit": 3, "schedule": {1, 2}},
        "B": {"credit": 4, "schedule": {3, 4}},
        "C": {"credit": 1, "schedule": {5, 6}}      
    }

    result = brute_force(courses, 3, 5)
    expected = [["A"],["B"],["A","C"],["B","C"]]

    assert result["solution_count"] == len(expected)
    assert sorted(result["solutions"]) == sorted(expected)
def test_brute_force_no_solution():
    courses = {
        "A": {"credit": 3, "schedule": {1, 2}},
        "B": {"credit": 3, "schedule": {3, 4}}
    }

    result = brute_force(courses, 7, 10)

    assert result["solution_count"] == 0
    assert result["solutions"] == []
def test_brute_force_empty():
    courses = {}

    result1 = brute_force(courses, 1, 5)
    result2 = brute_force(courses, 0, 5)

    assert result1["solution_count"] == 0
    assert result1["solutions"] == []
    assert result2["solution_count"] == 1
    assert result2["solutions"] == [[]]
def test_brute_force_nodes():
    courses = {
        "A": {"credit": 3, "schedule": {1, 2}},
        "B": {"credit": 3, "schedule": {3, 4}},
        "C": {"credit": 2, "schedule": {5, 6}}
    }

    result = brute_force(courses, 5, 6)

    assert result["nodes"] == 2**(len(courses)+1)-1
def test_backtracking_normal():
    courses = {
        "A": {"credit": 3, "schedule": {1, 2}},
        "B": {"credit": 3, "schedule": {2, 3}},
        "C": {"credit": 2, "schedule": {5, 6}}
    }

    result1 = brute_force(courses, 5, 6)
    result2 = backtracking(courses, 5, 6)

    assert result2["solution_count"] == result1["solution_count"]

    assert sorted(result2["solutions"]) == sorted(result1["solutions"])

    assert result2["nodes"] < result1['nodes']
def test_backtracking_suffix_pruning():
    courses = {
        "A": {"credit": 3, "schedule": {1, 2}},
        "B": {"credit": 3, "schedule": {3, 4}}
    }

    result = backtracking(courses, 7, 10)

    assert result["solutions"] == []
    assert result["solution_count"] == 0
    assert result["nodes"] == 1

def test_backtracking_conflict():
    courses = {
        "A": {"credit": 3, "schedule": {1, 2}},
        "B": {"credit": 3, "schedule": {2, 3}}
    }

    result = backtracking(courses, 6, 6)

    assert result["solutions"] == []
    assert result["solution_count"] == 0


def test_backtracking_credit_limit():
    courses = {
        "A": {"credit": 3, "schedule": {1}},
        "B": {"credit": 2, "schedule": {2}},
        "C": {"credit": 4, "schedule": {3}}
    }

    result = backtracking(courses, 3, 5)

    assert sorted(result["solutions"]) == [
        ["A"], ["A", "B"], ["C"]
    ]
    assert result["solution_count"] == 3


def test_backtracking_no_solution():
    courses = {
        "A": {"credit": 3, "schedule": {1}},
        "B": {"credit": 3, "schedule": {2}}
    }

    result = backtracking(courses, 4, 5)

    assert result["solutions"] == []
    assert result["solution_count"] == 0


def test_backtracking_empty():
    result = backtracking({}, 0, 0)

    assert result["solutions"] == [[]]
    assert result["solution_count"] == 1
    assert result["nodes"] == 1

    result = backtracking({}, 1, 3)

    assert result["solutions"] == []
    assert result["solution_count"] == 0
