from collections import deque


def is_admissible(graph, heuristic):
    """Return True if the heuristic never overestimates the true distance
    to the goal (the highest-numbered node) in an undirected, unweighted
    graph given as an adjacency list; False otherwise."""

    pass # Remote this line


if __name__ == "__main__":
    TEST_CASES = [
        (
            "Problem example 1 (admissible)",
            {0: [1, 2], 1: [0, 3], 2: [0, 3], 3: [1, 2, 4], 4: [3, 5], 5: [4]},
            {0: 3, 1: 2, 2: 2, 3: 2, 4: 1, 5: 0},
            True,
        ),
        (
            "Problem example 2 (not admissible)",
            {0: [1, 2], 1: [0, 3], 2: [0, 3], 3: [1, 2, 4], 4: [3, 5], 5: [4]},
            {0: 4, 1: 3, 2: 3, 3: 3, 4: 1, 5: 0},
            False,
        )
    ]


    def check_case(func, graph, heuristic, expected):
        """Run func on one case. Returns (passed, actual_output)."""
        actual = func(graph, heuristic)
        return actual == expected, actual


    def run_tests(func):
        """Run func against every hard-coded case, print a report, and
        return True if all cases pass."""
        passed_count = 0
        for name, graph, heuristic, expected in TEST_CASES:
            ok, actual = check_case(func, graph, heuristic, expected)
            status = "PASS" if ok else "FAIL"
            print(f"[{status}] {name}: expected {expected}, got {actual}")
            passed_count += ok
        total = len(TEST_CASES)
        print(f"\n{passed_count}/{total} tests passed")
        return passed_count == total
    run_tests(is_admissible)
