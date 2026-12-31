from evaluation.acceptance_evaluator import (
    AcceptanceCase,
    AcceptanceSuite
)

from benchmarks.models import (
    BenchmarkTask,
    Difficulty
)


def make_task(
    task_id: str,
    difficulty: Difficulty,
    function: str,
    requirements: str,
    development_cases: list,
    held_out_cases: list
) -> BenchmarkTask:

    objective = f"""
Implement a Python function named {function}
in solution.py.

Requirements:

{requirements.strip()}

Use Python 3.12-compatible syntax and only the
Python standard library.

Do not require interactive user input.

Create meaningful unittest tests in
tests/test_solution.py.

Run the developer tests, inspect their results,
and correct implementation defects where appropriate.

Summarize the implementation, tests, assumptions,
and remaining limitations.
""".strip()

    def make_suite(
        suffix: str,
        cases: list
    ) -> AcceptanceSuite:

        return AcceptanceSuite(
            task_id=f"{task_id}_{suffix}",
            module="solution",
            function=function,
            cases=[
                AcceptanceCase(
                    id=f"{suffix}_{index:02d}",
                    args=list(args),
                    expected=expected
                )
                for index, (args, expected)
                in enumerate(cases, start=1)
            ]
        )

    return BenchmarkTask(
        task_id=task_id,
        difficulty=difficulty,
        objective=objective,
        development_suite=make_suite(
            "development",
            development_cases
        ),
        held_out_suite=make_suite(
            "held_out",
            held_out_cases
        )
    )


def build_task_catalog() -> list[BenchmarkTask]:

    return [

        # ------------------------------------------
        # EASY TASKS
        # ------------------------------------------

        make_task(
            task_id="prime_checker",

            difficulty="easy",

            function="is_prime",

            requirements="""
Given an integer n, return a Boolean indicating
whether n is prime.

Integers less than 2 are not prime.
""",

            development_cases=[
                ([-3], False),
                ([0], False),
                ([1], False),
                ([2], True),
                ([17], True),
                ([21], False)
            ],

            held_out_cases=[
                ([-100], False),
                ([3], True),
                ([49], False),
                ([97], True),
                ([221], False),
                ([997], True)
            ]
        ),

        make_task(
            task_id="normalize_whitespace",

            difficulty="easy",

            function="normalize_whitespace",

            requirements="""
Given a string, remove leading and trailing
whitespace and replace every consecutive sequence
of whitespace characters with a single ASCII space.

Treat whitespace according to Python's standard
string whitespace semantics.

Preserve the original non-whitespace characters
and their order.
""",

            development_cases=[
                ([""], ""),
                (["hello"], "hello"),
                (["  hello  "], "hello"),
                (["a  b"], "a b"),
                (["a\tb"], "a b"),
                ([" \n\t "], "")
            ],

            held_out_cases=[
                ([" a\n\nb\t c "], "a b c"),
                (["Hello,   world!"], "Hello, world!"),
                (["a\r\nb"], "a b"),
                (["\tword\t"], "word"),
                (["a\u00a0b"], "a b"),
                ([" A  B  C "], "A B C")
            ]
        ),

        make_task(
            task_id="rotate_array",

            difficulty="easy",

            function="rotate_array",

            requirements="""
Given a list of integers values and an integer k,
return a new list obtained by rotating values
to the right by k positions.

Negative k values represent rotation to the left.

Support rotations larger than the list length.

Return an empty list when values is empty.

Do not modify the original list.
""",

            development_cases=[
                (([], 2), []),
                (([1], 10), [1]),
                (([1, 2, 3], 1), [3, 1, 2]),
                (([1, 2, 3], 0), [1, 2, 3]),
                (([1, 2, 3], -1), [2, 3, 1]),
                (([1, 2, 3], 4), [3, 1, 2])
            ],

            held_out_cases=[
                (([], -9), []),
                (([4, 5], 2), [4, 5]),
                (([1, 2, 3, 4], 2), [3, 4, 1, 2]),
                (([1, 2, 3, 4], -5), [2, 3, 4, 1]),
                (([7, 7, 8], 1), [8, 7, 7]),
                (([1, 2, 3], 100), [3, 1, 2])
            ]
        ),

        # ------------------------------------------
        # MEDIUM TASKS
        # ------------------------------------------

        make_task(
            task_id="merge_intervals",

            difficulty="medium",

            function="merge_intervals",

            requirements="""
Given a list of closed integer intervals,
where every interval is [start, end] and
start <= end, merge all overlapping intervals.

Intervals sharing an endpoint must be merged.

Intervals separated by a gap must not be merged.

Return the merged intervals sorted by start.

Input intervals may be unsorted, duplicated,
nested, or empty.
""",

            development_cases=[
                (([],), []),
                (([[1, 3]],), [[1, 3]]),
                (([[1, 3], [2, 5]],), [[1, 5]]),
                (([[1, 2], [4, 5]],), [[1, 2], [4, 5]]),
                (([[3, 5], [1, 3]],), [[1, 5]]),
                (([[1, 10], [2, 3]],), [[1, 10]])
            ],

            held_out_cases=[
                (([[1, 2], [2, 3], [3, 4]],), [[1, 4]]),
                (([[5, 7], [1, 2]],), [[1, 2], [5, 7]]),
                (([[2, 2], [2, 2]],), [[2, 2]]),
                (([[-5, -2], [-3, 0]],), [[-5, 0]]),
                (
                    ([[1, 4], [6, 9], [3, 7]],),
                    [[1, 9]]
                ),
                (
                    ([[1, 1], [2, 2]],),
                    [[1, 1], [2, 2]]
                )
            ]
        ),

        make_task(
            task_id="run_length_encoding",

            difficulty="medium",

            function="run_length_encode",

            requirements="""
Given a string, return a list of pairs
[character, count] describing consecutive runs
of identical characters.

Preserve the order of runs.

The count must be a positive integer.

Return an empty list for the empty string.

Treat uppercase and lowercase characters
as distinct.
""",

            development_cases=[
                ([""], []),
                (["a"], [["a", 1]]),
                (["aaa"], [["a", 3]]),
                (["ab"], [["a", 1], ["b", 1]]),
                (["aabb"], [["a", 2], ["b", 2]]),
                (
                    ["aba"],
                    [["a", 1], ["b", 1], ["a", 1]]
                )
            ],

            held_out_cases=[
                (["AAaa"], [["A", 2], ["a", 2]]),
                (["11122"], [["1", 3], ["2", 2]]),
                (["   "], [[" ", 3]]),
                (["ééa"], [["é", 2], ["a", 1]]),
                (["z" * 20], [["z", 20]]),
                (
                    ["abbcccaa"],
                    [
                        ["a", 1],
                        ["b", 2],
                        ["c", 3],
                        ["a", 2]
                    ]
                )
            ]
        ),

        make_task(
            task_id="valid_parentheses",

            difficulty="medium",

            function="valid_parentheses",

            requirements="""
Given a string containing only the characters
(), [], and {}, return whether all brackets
are correctly balanced and nested.

Every opening bracket must have a closing
bracket of the same type.

Brackets must close in the correct order.

The empty string is valid.
""",

            development_cases=[
                ([""], True),
                (["()"], True),
                (["([])"], True),
                (["([)]"], False),
                (["("], False),
                (["]"], False)
            ],

            held_out_cases=[
                (["{}[]()"], True),
                (["{[()()]}"], True),
                (["((()))"], True),
                (["(()"], False),
                (["())("], False),
                (["{[(])}"], False)
            ]
        ),

        # ------------------------------------------
        # HARD TASKS
        # ------------------------------------------

        make_task(
            task_id="shortest_graph_path",

            difficulty="hard",

            function="shortest_path",

            requirements="""
Given a directed, unweighted graph represented
as a dictionary mapping string node names to
lists of neighboring node names, return the
minimum number of edges required to travel
from start to target.

The function accepts graph, start, and target
in that order.

Return -1 if the target cannot be reached.

Return 0 if start equals target and that node
exists in the graph.

Return -1 if either endpoint is absent.

All neighbors are valid graph nodes.

The graph may contain cycles and self-loops.
""",

            development_cases=[
                (({"a": []}, "a", "a"), 0),

                (
                    ({"a": ["b"], "b": []}, "a", "b"),
                    1
                ),

                (
                    ({"a": ["b"], "b": []}, "b", "a"),
                    -1
                ),

                (
                    (
                        {
                            "a": ["b"],
                            "b": ["c"],
                            "c": []
                        },
                        "a",
                        "c"
                    ),
                    2
                ),

                (({}, "a", "a"), -1),

                (
                    (
                        {"a": ["b"], "b": ["a"]},
                        "a",
                        "b"
                    ),
                    1
                )
            ],

            held_out_cases=[
                (
                    (
                        {
                            "a": ["b", "c"],
                            "b": ["d"],
                            "c": ["d"],
                            "d": []
                        },
                        "a",
                        "d"
                    ),
                    2
                ),

                (
                    (
                        {
                            "a": ["a", "b"],
                            "b": ["c"],
                            "c": ["a"]
                        },
                        "a",
                        "c"
                    ),
                    2
                ),

                (
                    (
                        {
                            "a": ["b"],
                            "b": ["a"],
                            "c": []
                        },
                        "a",
                        "c"
                    ),
                    -1
                ),

                (({"x": []}, "x", "y"), -1),

                (
                    (
                        {
                            "a": ["b", "d"],
                            "b": ["c"],
                            "c": ["d"],
                            "d": []
                        },
                        "a",
                        "d"
                    ),
                    1
                ),

                (
                    (
                        {"a": ["a"]},
                        "a",
                        "a"
                    ),
                    0
                )
            ]
        ),

        make_task(
            task_id="topological_order",

            difficulty="hard",

            function="topological_order",

            requirements="""
Given a directed graph represented as a dictionary
mapping string node names to lists of outgoing
neighbor nodes, return its lexicographically
smallest valid topological ordering.

Every edge u -> v means u must appear before v.

Whenever multiple nodes are eligible to appear
next, select the lexicographically smallest node.

Return an empty list if the graph contains
a directed cycle.

Return an empty list for an empty graph.

Every neighbor is present as a graph node.
Neighbor lists contain no duplicate nodes.
""",

            development_cases=[
                (({},), []),

                (({"a": []},), ["a"]),

                (
                    ({"b": [], "a": []},),
                    ["a", "b"]
                ),

                (
                    ({"b": ["a"], "a": []},),
                    ["b", "a"]
                ),

                (
                    ({"a": ["b"], "b": ["a"]},),
                    []
                ),

                (
                    (
                        {
                            "a": ["c"],
                            "b": ["c"],
                            "c": []
                        },
                    ),
                    ["a", "b", "c"]
                )
            ],

            held_out_cases=[
                (
                    (
                        {
                            "z": ["a"],
                            "a": [],
                            "b": []
                        },
                    ),
                    ["b", "z", "a"]
                ),

                (({"a": ["a"]},), []),

                (
                    (
                        {
                            "a": ["c"],
                            "b": ["d"],
                            "c": [],
                            "d": []
                        },
                    ),
                    ["a", "b", "c", "d"]
                ),

                (
                    (
                        {
                            "c": ["b"],
                            "b": ["a"],
                            "a": []
                        },
                    ),
                    ["c", "b", "a"]
                ),

                (
                    (
                        {
                            "a": [],
                            "b": ["c"],
                            "c": ["b"]
                        },
                    ),
                    []
                ),

                (
                    (
                        {
                            "d": [],
                            "c": [],
                            "b": [],
                            "a": []
                        },
                    ),
                    ["a", "b", "c", "d"]
                )
            ]
        ),

        make_task(
            task_id="edit_distance",

            difficulty="hard",

            function="edit_distance",

            requirements="""
Given two strings a and b, return the minimum
number of single-character insertions, deletions,
and substitutions required to transform a into b.

Every operation has cost 1.

Do not treat transposition of adjacent
characters as a single operation.

Character comparisons are case-sensitive.

Support empty strings and Unicode characters.
""",

            development_cases=[
                (("", ""), 0),
                (("", "abc"), 3),
                (("abc", ""), 3),
                (("abc", "abc"), 0),
                (("cat", "cut"), 1),
                (("kitten", "sitting"), 3)
            ],

            held_out_cases=[
                (("flaw", "lawn"), 2),
                (("ab", "ba"), 2),
                (("Saturday", "Sunday"), 3),
                (("a", "A"), 1),
                (("é", "e"), 1),
                (("aaaa", "aa"), 2)
            ]
        )
    ]