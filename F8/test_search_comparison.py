"""Requirement: compare exhaustive and backtracking course-schedule searches.

The public contract and expected behaviors are written here before implementation.
"""

from contextlib import redirect_stdout
from io import StringIO
import unittest

from F8_23 import (
    Course,
    SearchResult,
    backtracking_search,
    build_benchmark_case,
    exhaustive_search,
    main,
)


class SearchComparisonTests(unittest.TestCase):
    def setUp(self):
        self.courses = [
            Course("A", {"Mon-1"}),
            Course("B", {"Mon-1"}),
            Course("C", {"Tue-1"}),
            Course("D", {"Tue-1"}),
            Course("E", {"Wed-1"}),
            Course("F", {"Wed-1"}),
            Course("G", {"Thu-1"}),
            Course("H", {"Thu-1"}),
        ]

    def test_both_algorithms_return_the_same_feasible_sets(self):
        exhaustive = exhaustive_search(self.courses, required_count=3)
        backtracking = backtracking_search(self.courses, required_count=3)

        self.assertIsInstance(exhaustive, SearchResult)
        self.assertIsInstance(backtracking, SearchResult)
        self.assertEqual(set(exhaustive.solutions), set(backtracking.solutions))
        self.assertEqual(exhaustive.feasible_count, len(exhaustive.solutions))
        self.assertTrue(exhaustive.completed)
        self.assertTrue(backtracking.completed)

    def test_backtracking_prunes_conflicts_before_visiting_complete_candidates(self):
        exhaustive = exhaustive_search(self.courses, required_count=3)
        backtracking = backtracking_search(self.courses, required_count=3)

        self.assertEqual(exhaustive.feasible_count, 32)
        self.assertLess(backtracking.nodes, exhaustive.nodes)

    def test_zero_time_limit_reports_incomplete_search(self):
        for search in (exhaustive_search, backtracking_search):
            with self.subTest(search=search.__name__):
                result = search(self.courses, required_count=3, timeout_seconds=0)

                self.assertFalse(result.completed)
                self.assertEqual(result.feasible_count, 0)
                self.assertGreaterEqual(result.elapsed_seconds, 0)

    def test_invalid_course_ids_and_search_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            exhaustive_search(
                [Course("same", {"Mon-1"}), Course("same", {"Tue-1"})],
                required_count=1,
            )
        with self.assertRaises(ValueError):
            backtracking_search(self.courses, required_count=9)
        with self.assertRaises(ValueError):
            exhaustive_search(self.courses, required_count=3, timeout_seconds=-1)

    def test_benchmark_cases_cover_eight_twelve_and_sixteen_candidates(self):
        for candidate_count in (8, 12, 16):
            with self.subTest(candidate_count=candidate_count):
                courses, required_count = build_benchmark_case(candidate_count)
                self.assertEqual(len(courses), candidate_count)
                self.assertEqual(required_count, 4)

                exhaustive = exhaustive_search(courses, required_count)
                backtracking = backtracking_search(courses, required_count)

                self.assertTrue(exhaustive.completed)
                self.assertTrue(backtracking.completed)
                self.assertEqual(set(exhaustive.solutions), set(backtracking.solutions))
                self.assertLess(backtracking.nodes, exhaustive.nodes)

    def test_cli_prints_markdown_benchmark_results(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main([]), 0)

        report = output.getvalue()
        self.assertIn("| 候選課程數 | 選課門數 | 演算法 | 搜尋節點數 | 執行秒數 | 可行解數 | 狀態 | 解集合 |", report)
        self.assertEqual(report.count("| 完成 | 一致 |"), 6)


if __name__ == "__main__":
    unittest.main()
