import argparse

from core.api_retry import APIRetryPolicy

from orchestration.recovery import RecoveryPolicy

from evaluation.acceptance_evaluator import (
    AcceptanceSuite
)

from demos.collaborative_development_demo import (
    main as run_development_demo
)


RECORD_OBJECTIVE = """
Implement parse_totals(lines) in solution.py.

The input is a list of strings representing records.

Each valid record has the format:

    name:integer

Requirements:

- Each valid record must contain exactly one colon.
- Strip surrounding whitespace from the name and value.
- Names must not be empty.
- Names are case-sensitive.
- Integers may contain an optional leading plus or minus.
- Integer digits must be ASCII decimal digits.
- Ignore malformed records.
- Aggregate integer values by name using addition.
- Return a dictionary mapping names to their totals.
- Preserve the input list.
- Use only the Python standard library.

Organize record parsing and validation into a separate
record_utils.py module imported by solution.py.

Create meaningful automated unit tests.
"""


def build_record_suite():

    return AcceptanceSuite.model_validate({
        "task_id": "parse_totals_reliability",
        "module": "solution",
        "function": "parse_totals",
        "cases": [
            {
                "id": "empty",
                "args": [[]],
                "expected": {}
            },
            {
                "id": "duplicates",
                "args": [[
                    "apple:2",
                    "banana:3",
                    "apple:5"
                ]],
                "expected": {
                    "apple": 7,
                    "banana": 3
                }
            },
            {
                "id": "whitespace_and_signs",
                "args": [[
                    " Alice : +5 ",
                    "Alice:-2",
                    " Bob: 0 "
                ]],
                "expected": {
                    "Alice": 3,
                    "Bob": 0
                }
            },
            {
                "id": "invalid_records",
                "args": [[
                    "invalid",
                    ":4",
                    "a:2:3",
                    "b:1.5",
                    "c:abc",
                    "valid:6"
                ]],
                "expected": {
                    "valid": 6
                }
            },
            {
                "id": "case_sensitive_names",
                "args": [[
                    "A:3",
                    "a:7",
                    "A:-3"
                ]],
                "expected": {
                    "A": 0,
                    "a": 7
                }
            },
            {
                "id": "integer_validation",
                "args": [[
                    "a:1_000",
                    "b:--2",
                    "c:+",
                    "d:003",
                    "e:-12"
                ]],
                "expected": {
                    "d": 3,
                    "e": -12
                }
            }
        ]
    })


GRAPH_OBJECTIVE = """
Implement topological_order(nodes, edges) in solution.py.

nodes is a list of unique strings.

edges is a list of pairs [u, v], meaning that u must
appear before v in the resulting ordering.

All edge endpoints belong to nodes.

Requirements:

- Return a valid topological ordering containing every
  node exactly once.
- Include isolated nodes.
- When several valid orderings exist, return the
  lexicographically smallest ordering.
- Treat duplicate edges as one dependency.
- Return an empty list if the graph contains any cycle.
- Do not modify either input.
- Use only the Python standard library.

Place graph construction and dependency bookkeeping in a
separate graph_utils.py module imported by solution.py.

Create meaningful automated unit tests.
"""


def build_graph_suite():

    return AcceptanceSuite.model_validate({
        "task_id": "topological_order_reliability",
        "module": "solution",
        "function": "topological_order",
        "cases": [
            {
                "id": "empty",
                "args": [
                    [],
                    []
                ],
                "expected": []
            },
            {
                "id": "isolated_nodes",
                "args": [
                    ["z", "a", "m"],
                    []
                ],
                "expected": [
                    "a", "m", "z"
                ]
            },
            {
                "id": "fork",
                "args": [
                    ["c", "b", "a"],
                    [
                        ["a", "c"],
                        ["a", "b"]
                    ]
                ],
                "expected": [
                    "a", "b", "c"
                ]
            },
            {
                "id": "duplicate_edges",
                "args": [
                    ["a", "b", "c"],
                    [
                        ["b", "a"],
                        ["b", "a"]
                    ]
                ],
                "expected": [
                    "b", "a", "c"
                ]
            },
            {
                "id": "cycle",
                "args": [
                    ["a", "b", "c"],
                    [
                        ["a", "b"],
                        ["b", "a"]
                    ]
                ],
                "expected": []
            },
            {
                "id": "diamond",
                "args": [
                    ["d", "c", "b", "a"],
                    [
                        ["a", "b"],
                        ["a", "c"],
                        ["b", "d"],
                        ["c", "d"]
                    ]
                ],
                "expected": [
                    "a", "b", "c", "d"
                ]
            }
        ]
    })


TASKS = {
    "records": (
        RECORD_OBJECTIVE,
        build_record_suite
    ),

    "graph": (
        GRAPH_OBJECTIVE,
        build_graph_suite
    )
}


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Run controlled collaborative "
            "development reliability trials."
        )
    )

    parser.add_argument(
        "task",
        choices=TASKS.keys()
    )

    parser.add_argument(
        "--inject-incomplete",
        action="store_true",
        help=(
            "Inject one synthetic incomplete review "
            "before normal reviewer execution."
        )
    )

    args = parser.parse_args()

    objective, suite_factory = TASKS[
        args.task
    ]

    recovery_policy = RecoveryPolicy(
        api_retry=APIRetryPolicy(
            max_retries=2,
            initial_delay_seconds=0.5,
            max_delay_seconds=8
        ),
        max_review_retries=2
    )

    return run_development_demo(
        objective=objective,
        suite_factory=suite_factory,
        recovery_policy=recovery_policy,
        inject_incomplete=args.inject_incomplete,
        directory_prefix=(
            f"reliability_{args.task}_"
        )
    )


if __name__ == "__main__":

    raise SystemExit(main())