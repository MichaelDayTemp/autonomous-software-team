# Step 2.7 - Phase 2 Complete: Single-Agent Integration Testing and Evaluation
2026-12-30

## Objective

Establish a reproducible experimental framework for evaluating the autonomous backend developer across diverse programming objectives, repeated trials, and alternative development configurations.

The primary purpose of this milestone is to establish a quantitative single-agent baseline for future comparisons between different AI software engineering organizational structures.

## Implementation

Introduced a dedicated `benchmarks/` package containing:

| File | Responsibility |
|---|---|
| models.py | Validated benchmark task, condition, trial, and summary models |
| task_catalog.py | Programming objectives and acceptance fixtures |
| runner.py | Trial scheduling, isolated development, and held-out evaluation |
| statistics.py | Aggregate experimental measurements |
| run_benchmark.py | Command-line experiment configuration, execution, and reporting |

The benchmark includes nine programming tasks:

| Difficulty | Programming Tasks |
|---|---|
| Easy | Prime checking, whitespace normalization, array rotation |
| Medium | Interval merging, run-length encoding, bracket validation |
| Hard | Shortest graph path, topological ordering, edit distance |

Each programming task contains six development acceptance cases and six independent held-out acceptance cases.

The catalog contains 108 acceptance fixtures in total.

## Engineering Decisions

### Independent Development and Held-Out Evaluation

Development acceptance criteria participate in autonomous development and repair decisions.

Held-out acceptance cases are evaluated only after development concludes. Their results are never returned to the developer or used to initiate additional repair.

This separation allows the system to distinguish development-time correctness from generalization to previously unevaluated inputs.

### Experimental Isolation

Each trial receives a fresh workspace, usage tracker, task budget, developer instance, Docker executor, and development controller.

Generated implementations and development state are not reused between trials.

### Controlled Configuration Comparison

Two development configurations were evaluated:

- Single attempt: one permitted outer development attempt.
- Autonomous repair: up to four permitted outer development attempts.

Both configurations use identical programming objectives, agent instructions, tool permissions, acceptance fixtures, and initial cumulative resource ceilings.

The maximum number of outer development attempts is the primary manipulated variable.

Both configurations retain the developer's ability to inspect, test, and correct implementations within an individual agent run.

### Reproducible Trial Scheduling

Benchmark trials are shuffled using a configurable random seed.

Experiment manifests preserve the planned schedule, programming objectives, acceptance fixtures, repository revision, model configuration, and resource limits.

This enables reconstruction of the experimental procedure, although individual LLM responses and external service latency remain nondeterministic.

### Separate Evaluation Resources

Held-out evaluation receives a separate execution budget.

The existing Docker executor is preserved during the transition from development to evaluation to maintain sandbox configuration and fail-closed execution state.

Workspace fingerprints are checked before and after held-out evaluation.

### Resource Accounting

The benchmarking infrastructure records:

- API request counts.
- Input and output token consumption.
- Estimated API expenditure.
- Sandbox execution counts.
- Development and evaluation duration.
- Outer repair attempts.
- Acceptance outcomes.
- Termination reasons.

Experiment-wide estimated expenditure thresholds supplement the existing per-task resource budgets.

### Experiment Persistence

Individual trial reports are persisted as trials conclude.

Each experiment produces a manifest, aggregate JSON summary, CSV measurements, individual development histories, and retained generated source files.

Completed trial reports remain available when experiments terminate prematurely.

## Automated Testing

All deterministic benchmark tests, full-stack Docker integration tests, and existing regression tests passed successfully.

| Test Category | Tests Added |
|---|---:|
| Benchmark catalog and scheduling | 16 |
| Statistical analysis | 14 |
| Benchmark runner | 12 |
| Full-stack Docker integration | 3 |
| Total | 45 |

The full-stack integration tests verify:

- Successful autonomous implementation and independent evaluation.
- Detection and repair of an incorrect initial implementation.
- Detection of hard-coded implementations that pass development acceptance but fail held-out evaluation.

The regression suite uses mocked model responses and does not require live API requests.

## Preliminary Experiments and Infrastructure Failures

Several preliminary experiments terminated before all scheduled trials were completed.

| Experiment | Scheduled | Recorded | Successful | Termination |
|---|---:|---:|---:|---|
| Hard-task pilot | 18 | 4 | 3 | RateLimitError |
| Initial full benchmark | 54 | 1 | 0 | RateLimitError |
| Subsequent full benchmark | 54 | 51 | 50 | Docker cleanup verification failure |
| Subsequent full benchmark | 54 | 12 | 11 | APITimeoutError |
| Final full benchmark | 54 | 54 | 54 | Completed |

All 64 fully evaluated implementations from the four incomplete preliminary experiments passed their held-out acceptance suites.

### API Rate-Limit Failures

The initial experiments encountered OpenAI API RateLimitError exceptions before independent acceptance evaluation could be completed.

Additional API credits were purchased before subsequent benchmark execution. Later experiments progressed substantially further without the original rate-limit failures.

The precise distinction between temporary rate limiting and insufficient quota was not independently established.

### Docker Cleanup Verification Failure

One experiment recorded 51 of 54 scheduled trials before the Docker executor could not confirm removal of an execution container.

The executor terminated the affected trial, and the benchmark stopped rather than continuing under uncertain infrastructure conditions.

This demonstrated the intended fail-closed behavior during a live workload.

The error did not establish that the container remained active, only that its removal could not be confirmed.

### API Timeout

Another experiment terminated during its twelfth trial after an API request exceeded the configured timeout.

The affected trial lasted approximately 63.24 seconds and terminated before sandbox execution or independent acceptance evaluation.

System sleep was identified as a possible contributing factor, although the exact cause of the timeout was not established.

### Operational Resolution

A subsequent full benchmark completed successfully without introducing additional API retry mechanisms, Docker cleanup retry mechanisms, or automatic experiment resumption.

The incomplete experiments were retained as preliminary reliability observations rather than combined with the final balanced experimental dataset.

## Final Experimental Configuration

| Parameter | Configuration |
|---|---|
| Programming tasks | 9 |
| Difficulty categories | 3 |
| Development configurations | 2 |
| Repetitions per task and configuration | 3 |
| Scheduled trials | 54 |
| Development acceptance cases per trial | 6 |
| Held-out acceptance cases per trial | 6 |
| Scheduling seed | 42 |
| Experiment estimated expenditure threshold | $2.00 |

All 54 scheduled trials completed successfully.

## Experimental Results

### Configuration Comparison

| Metric | Single Attempt | Autonomous Repair |
|---|---:|---:|
| Recorded trials | 27 | 27 |
| Successful trials | 27 | 27 |
| Development success rate | 100% | 100% |
| Held-out task success rate | 100% | 100% |
| Held-out acceptance cases passed | 162/162 | 162/162 |
| Evaluation coverage | 100% | 100% |
| Mean duration | 12.1225s | 11.8386s |
| Median duration | 10.9631s | 11.1153s |
| Mean development duration | 11.0516s | 10.7695s |
| Mean evaluation duration | 1.0707s | 1.0690s |
| Mean API requests | 5.3333 | 5.1852 |
| Mean input tokens | 8385.00 | 7879.26 |
| Mean output tokens | 1022.44 | 992.70 |
| Mean sandbox executions | 13.1481 | 13.0370 |
| Mean estimated API cost | $0.0013497 | $0.0012843 |
| Total estimated API cost | $0.0364425 | $0.0346755 |
| Outer repair attempts | 0 | 0 |
| Infrastructure errors | 0 | 0 |

### Performance by Difficulty

| Difficulty | Single Attempt Success | Autonomous Repair Success | Single Attempt Mean Duration | Autonomous Repair Mean Duration |
|---|---:|---:|---:|---:|
| Easy | 9/9 | 9/9 | 10.87s | 10.77s |
| Medium | 9/9 | 9/9 | 12.31s | 11.57s |
| Hard | 9/9 | 9/9 | 13.18s | 13.17s |

| Difficulty | Single Attempt Mean Cost | Autonomous Repair Mean Cost |
|---|---:|---:|
| Easy | $0.001164 | $0.001088 |
| Medium | $0.001424 | $0.001290 |
| Hard | $0.001461 | $0.001475 |

### Performance by Programming Task

| Task | Single Attempt Success | Autonomous Repair Success | Single Attempt Mean Duration | Autonomous Repair Mean Duration |
|---|---:|---:|---:|---:|
| Prime checker | 3/3 | 3/3 | 10.76s | 11.10s |
| Normalize whitespace | 3/3 | 3/3 | 11.25s | 10.92s |
| Rotate array | 3/3 | 3/3 | 10.61s | 10.30s |
| Merge intervals | 3/3 | 3/3 | 15.63s | 13.89s |
| Run-length encoding | 3/3 | 3/3 | 10.89s | 10.49s |
| Valid parentheses | 3/3 | 3/3 | 10.41s | 10.34s |
| Shortest graph path | 3/3 | 3/3 | 10.97s | 12.41s |
| Topological ordering | 3/3 | 3/3 | 17.17s | 15.94s |
| Edit distance | 3/3 | 3/3 | 11.41s | 11.16s |

### Aggregate Results

| Metric | Result |
|---|---:|
| Completed trials | 54/54 |
| Successful implementations | 54/54 |
| Held-out acceptance cases passed | 324/324 |
| Development acceptance cases passed | 324/324 |
| Combined acceptance case evaluations passed | 648/648 |
| API requests | 284 |
| Input tokens | 439,135 |
| Output tokens | 54,409 |
| Combined tokens | 493,544 |
| Sandbox executions | 707 |
| Mean API requests per task | 5.26 |
| Mean sandbox executions per task | 13.09 |
| Mean end-to-end duration | 11.98s |
| Summed trial duration | Approximately 647 seconds |
| Total estimated API expenditure | $0.071118 |
| Mean estimated cost per successful task | $0.001317 |
| Outer repair attempts | 0 |

## Experimental Analysis

### Correctness

Both development configurations achieved 100% development and held-out task success.

All nine programming objectives were successfully implemented across all three repetitions under both configurations.

These results demonstrate successful autonomous implementation and independent evaluation for the current benchmark catalog.

They do not establish correctness for arbitrary inputs or general software engineering competence.

### Autonomous Repair Effectiveness

No completed trial required an additional outer development attempt.

Consequently, the experiment did not provide opportunities to measure recovery from failed initial development acceptance.

The recovery rate is undefined rather than zero because no completed trial failed its initial acceptance evaluation.

The observed results suggest a ceiling effect within the current benchmark.

Although acceptance-driven repair functionality is verified through deterministic integration tests, its practical benefit on live programming tasks remains unmeasured.

### Resource Efficiency

The autonomous-repair configuration exhibited approximately 2.34% lower mean latency and 4.85% lower mean estimated expenditure than the single-attempt configuration.

These differences cannot be attributed to outer-loop repair because no such repair was performed.

Instead, they reflect observed variation across separate stochastic development trials and execution conditions.

### Task Complexity

Hard-category tasks generally required more time and tokens than easy-category tasks.

Topological ordering exhibited the highest mean execution duration under both configurations.

However, the current difficulty classifications remain approximate. The results demonstrate variation in resource consumption but do not establish empirically calibrated task difficulty.

### Infrastructure Reliability

The final experiment completed without infrastructure or agent errors.

However, earlier experiments demonstrated that API limits, API timeouts, and Docker cleanup verification failures remain meaningful operational risks.

A successful final experiment does not establish that these failure modes have been eliminated.

### Research Implications

The single-agent baseline demonstrates that a generalist backend developer can reliably solve the current function-level programming benchmark when external infrastructure remains operational.

Future organizational comparisons should therefore introduce more demanding objectives involving:

- Multi-file applications.
- Existing codebases.
- Interdependent software components.
- Architectural decisions.
- Regression preservation.
- Integration-level acceptance criteria.

Such objectives may provide greater opportunities to measure the benefits and overhead of specialized agents, autonomous repair, and multi-agent collaboration.

## Limitations

- The benchmark contains only nine function-level programming tasks.
- Held-out fixtures are operationally excluded from development but are not guaranteed confidential or free from training-data contamination.
- Exact-output acceptance evaluation does not verify every nonfunctional requirement.
- The experiment contains a limited number of repeated trials.
- Repeated executions of the same objective are not necessarily statistically independent.
- The benchmark does not currently include application-level software engineering tasks.
- API expenditure is estimated from recorded token usage rather than independently reconciled against billing records.
- Resource thresholds do not provide strict billing or wall-clock guarantees.
- Temporary API failures are not automatically retried through a budget-aware retry mechanism.
- Docker cleanup verification failures can terminate experiments.
- Interrupted experiments cannot automatically resume from their previous progress.
- Benchmark execution remains sequential.
- Docker isolation is intended for controlled educational workloads rather than unrestricted hostile-code execution.

## Milestone Completion

Phase 2 is complete.

The system now supports reusable agent execution infrastructure, isolated workspaces, restricted software execution, autonomous implementation, developer-generated testing, independent acceptance evaluation, bounded development recovery, cumulative resource accounting, and reproducible experimental benchmarking.

## Next Steps

Introduce additional specialized software engineering agents, including architectural design, quality assurance, and code review roles.

Develop communication protocols, task dependencies, shared artifacts, and multi-agent coordination mechanisms.

Use the established single-agent benchmarking infrastructure as the foundation for future comparisons between alternative AI software engineering organizational structures.

Infrastructure reliability improvements, including bounded API retries, Docker cleanup recovery, and resumable experimentation, remain potential future extensions.