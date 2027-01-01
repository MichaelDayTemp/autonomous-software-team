# Autonomous Software Team

An experimental multi-agent software engineering platform designed to investigate how autonomous AI agents can collaborate to design, implement, test, and review software systems.

![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![Docker](https://img.shields.io/badge/Execution-Docker-blue)
![OpenAI](https://img.shields.io/badge/LLM-OpenAI-green)
![Development](https://img.shields.io/badge/Status-Active_Development-orange)
![Benchmark](https://img.shields.io/badge/Benchmark-54%2F54_Passed-brightgreen)

## Table of Contents

- Project Overview
- Current Development Status
- Experimental Results
- System Architecture
- Core Features
- Repository Structure
- Installation and Setup
- Running the System
- Running Benchmarks
- Testing
- Security and Resource Management
- Development Roadmap
- Current Limitations
- Development Logs

## Project Overview

Autonomous Software Team explores the development of AI-native software engineering organizations in which specialized autonomous agents collaborate to build software from natural-language requirements.

The project investigates a broader research question:

> If we were to design a software engineering organization from scratch, knowing that every employee was an AI, would we organize it the same way as a human company?

The initial engineering objective is to establish a functional, reliable, and measurable autonomous software development platform before investigating alternative organizational structures.

The intended system consists of several specialized agents:

| Agent | Responsibility | Status |
|---|---|---|
| Product Manager | Requirements analysis, task decomposition, and ticket generation | Implemented |
| Architect | System design, API specifications, and architectural decisions | Planned |
| Backend Developer | Autonomous implementation, testing, and debugging | Implemented |
| QA Tester | Independent testing and defect identification | Planned |
| Code Reviewer | Code quality, correctness, and maintainability review | Implemented (read-only workspace inspection) |
| Frontend Developer | User interface implementation | Optional |

Rather than relying on a pre-existing multi-agent orchestration framework, the project implements its own agent execution, tool authorization, workspace management, sandboxing, resource accounting, and orchestration infrastructure.

This approach provides greater control over experimental variables and organizational design decisions.

## Current Development Status

**Phase 1, Step 3: In Progress (3.3 Complete)**

The project currently provides a functional product manager agent and an autonomous backend developer capable of:

- Interpreting natural-language programming objectives.
- Inspecting and modifying isolated workspaces.
- Generating Python implementations and automated unit tests.
- Executing generated software inside restricted Docker containers.
- Independently evaluating implementation correctness.
- Initiating bounded autonomous repair attempts.
- Enforcing cumulative execution and expenditure thresholds.
- Recording structured development histories.
- Conducting reproducible experimental benchmarks.

As of 3.3, The independent code reviewer now supports autonomous
workspace inspection through restricted filesystem tools.

The reviewer independently retrieves implementation
files and developer-generated tests while operating
without modification or execution permissions.

Workspace-based approval requires successful file
inspection, and actual tool execution activity is
recorded by the shared agent infrastructure.

Automatic developer–reviewer communication and
collaborative revision remain under development.




## Experimental Results

### Single-Agent Development Benchmark

The autonomous backend developer was evaluated across nine programming objectives, three difficulty categories, two development configurations, and three repetitions per task and configuration.

The final experiment successfully completed all 54 scheduled trials.

| Metric | Result |
|---|---:|
| Successful development trials | 54/54 |
| Held-out task success rate | 100% |
| Held-out acceptance cases passed | 324/324 |
| Development acceptance cases passed | 324/324 |
| Combined acceptance case evaluations passed | 648/648 |
| API requests | 284 |
| Input tokens | 439,135 |
| Output tokens | 54,409 |
| Total recorded tokens | 493,544 |
| Sandbox executions | 707 |
| Mean end-to-end task duration | 11.98 seconds |
| Mean estimated API cost per task | $0.001317 |
| Total estimated API expenditure | $0.071118 |
| Infrastructure errors in final experiment | 0 |

### Experimental Configuration Comparison

Two development configurations were evaluated:

- **Single Attempt:** One permitted outer development attempt.
- **Autonomous Repair:** Up to four permitted outer development attempts.

Both configurations use the same underlying developer agent, tool permissions, programming objectives, acceptance criteria, and initial cumulative resource ceilings.

| Metric | Single Attempt | Autonomous Repair |
|---|---:|---:|
| Successful trials | 27/27 | 27/27 |
| Held-out task success rate | 100% | 100% |
| Held-out acceptance cases passed | 162/162 | 162/162 |
| Evaluation coverage | 100% | 100% |
| Mean task duration | 12.12s | 11.84s |
| Median task duration | 10.96s | 11.12s |
| Mean estimated API cost | $0.001350 | $0.001284 |
| Mean API requests | 5.33 | 5.19 |
| Mean input tokens | 8,385 | 7,879 |
| Mean output tokens | 1,022 | 993 |
| Mean sandbox executions | 13.15 | 13.04 |
| Outer repair attempts | 0 | 0 |

### Benchmark Task Catalog

| Programming Task | Difficulty | Successful Trials |
|---|---|---:|
| Prime checking | Easy | 6/6 |
| Whitespace normalization | Easy | 6/6 |
| Array rotation | Easy | 6/6 |
| Interval merging | Medium | 6/6 |
| Run-length encoding | Medium | 6/6 |
| Bracket validation | Medium | 6/6 |
| Shortest graph path | Hard | 6/6 |
| Topological ordering | Hard | 6/6 |
| Edit distance | Hard | 6/6 |

### Performance by Difficulty

| Difficulty | Successful Trials | Mean Task Duration | Mean Estimated API Cost |
|---|---:|---:|---:|
| Easy | 18/18 | 10.82s | $0.001126 |
| Medium | 18/18 | 11.94s | $0.001357 |
| Hard | 18/18 | 13.18s | $0.001468 |

### Experimental Findings

Both development configurations achieved complete success across the current programming benchmark.

No additional outer-loop repair attempts were required during the completed experiment. This suggests a ceiling effect within the current function-level task catalog.

Consequently, the experiment establishes a functional single-agent baseline but does not establish whether autonomous repair provides a measurable performance advantage on more demanding programming objectives.

Preliminary experiments also exposed several external infrastructure limitations, including API rate-limit errors, API timeouts, and Docker container cleanup verification failures.

The completed experiment succeeded without additional retry or recovery infrastructure. These failure modes remain relevant operational limitations.

Future experiments will introduce more demanding, application-level software engineering tasks to investigate whether agent specialization and collaboration provide measurable benefits.

Detailed experimental methodology, preliminary failures, and per-task measurements are documented in [Development Log 2.7](development_log/2.7-single-agent-evaluation.md).

## System Architecture

### High-Level Architecture

```mermaid
flowchart TD
    U[Human User] --> PM[Product Manager Agent]
    PM --> R[Structured Product Requirements]
    R --> TM[Ticket Manager]

    U --> DC[Development Controller]
    DC --> BD[Backend Developer Agent]

    PM --> AR[Shared Agent Runner]
    BD --> AR

    AR --> API[OpenAI Responses API]
    AR --> TR[Restricted Tool Registry]

    TR --> TM
    TR --> WM[Workspace Manager]
    TR --> DE[Docker Executor]
    TR --> TE[Test Executor]

    TE --> DE
    DC --> AE[Acceptance Evaluator]
    AE --> DE

    AE -->|Repair permitted| DC
    AE -->|Acceptance passed| DR[Development Result]

    AR --> UT[Usage Tracker]
    DC --> TB[Task Budget]
```

The product manager and autonomous backend developer currently operate through separate workflows. Automatic ticket-driven collaboration between these agents is a future milestone.

### Autonomous Development Workflow

```mermaid
flowchart TD
    A[Natural-Language Objective] --> B[Initialize Workspace and Budget]
    B --> C[Backend Developer]
    C --> D[Inspect and Modify Source Files]
    D --> E[Generate and Execute Unit Tests]
    E --> F[Independent Acceptance Evaluation]

    F --> G{Acceptance Passed?}

    G -->|Yes| H[Successful Development Result]
    G -->|No| I{Repair Permitted?}

    I -->|Yes| J[Generate Repair Objective]
    J --> C

    I -->|No| K[Terminate with Structured Failure]

    H --> L[Record Development History]
    K --> L
```

### Benchmarking Architecture

```mermaid
flowchart TD
    A[Benchmark Task Catalog] --> B[Seeded Trial Scheduler]

    B --> C[Single Attempt Configuration]
    B --> D[Autonomous Repair Configuration]

    C --> E[Isolated Development Trial]
    D --> E

    E --> F[Development Acceptance]
    F -->|Repair permitted| E
    F -->|Development terminates| G[Freeze Final Implementation]

    G --> H[Independent Held-Out Evaluation]
    H --> I[Individual Trial Report]

    I --> J[Statistical Aggregation]
    J --> K[JSON Summary]
    J --> L[CSV Export]
```

Held-out acceptance results are never returned to the developer or used to initiate further repair.

## Core Features

### 1. LLM Integration

- OpenAI Responses API integration.
- Reusable model inference infrastructure.
- Configurable agent instructions and roles.
- Structured outputs using Pydantic.
- External function calling and tool execution.
- Token usage and estimated expenditure accounting.
- Bounded agent execution loops.

### 2. Product Management

The product manager agent translates natural-language product objectives into structured requirements and development tickets.

Capabilities include:

- Structured product requirements.
- Development task decomposition.
- Validated ticket generation.
- Deterministic ticket management.
- Conversation state persistence.
- Versioned state snapshots.
- Revision comparison and rollback.

### 3. Shared Agent Infrastructure

Specialized agents are built using reusable infrastructure rather than independent implementations of LLM execution logic.

Key components include:

| Component | Responsibility |
|---|---|
| AgentConfig | Agent identity, instructions, permissions, and execution limits |
| Agent | Reusable role-based agent abstraction |
| AgentRunner | Bounded inference and tool-execution loop |
| ToolRegistry | Tool registration, validation, authorization, and execution |
| UsageTracker | Token consumption and estimated expenditure accounting |

Agent-specific tool allowlists and request-level write authorization enforce access restrictions independently of model instructions.

### 4. Workspace Management

Each autonomous development task operates within a controlled filesystem workspace.

Workspace capabilities include:

- Relative-path validation.
- Path traversal prevention.
- Absolute-path rejection.
- Symbolic-link and hard-link restrictions.
- File type validation.
- UTF-8 content validation.
- File and workspace size restrictions.
- Directory depth and entry limits.
- Atomic file writes.
- Workspace snapshots and integrity fingerprints.

The workspace manager provides controlled filesystem access without granting agents unrestricted access to the host filesystem.

### 5. Restricted Software Execution

Generated Python software executes inside disposable Docker containers rather than directly on the host operating system.

Execution restrictions include:

- Non-root container execution.
- Disabled external networking.
- Read-only root filesystem.
- Read-only workspace snapshots.
- Restricted Linux capabilities.
- No-new-privileges enforcement.
- CPU and memory restrictions.
- Process count restrictions.
- Bounded temporary storage.
- Execution duration thresholds.
- Bounded standard output and error capture.
- Explicit container cleanup and verification.

If container cleanup cannot be confirmed, the executor enters a fail-closed state and terminates affected development operations.

### 6. Automated Testing and Independent Acceptance

The system distinguishes three layers of software evaluation.

| Evaluation Layer | Purpose |
|---|---|
| Developer-generated unit tests | Implementation diagnostics and debugging |
| Independent development acceptance | Task completion decisions and repair feedback |
| Independent held-out acceptance | Final experimental correctness measurement |

Developer-generated unit tests are not treated as sufficient evidence of task correctness.

Independent acceptance fixtures and expected outputs remain outside the developer's assigned workspace.

Acceptance testing supports structured execution results, host-side expected-output comparisons, and independently evaluated function-level requirements.

### 7. Autonomous Backend Development

The backend developer agent can independently:

- Interpret programming objectives.
- Inspect workspace contents.
- Generate and modify Python source code.
- Generate automated unit tests.
- Execute implementations within the restricted sandbox.
- Inspect test results.
- Diagnose implementation defects.
- Modify implementations in response to failures.
- Report development outcomes and limitations.

Available developer tools include:

| Tool | Responsibility |
|---|---|
| list_files | Inspect workspace contents |
| read_file | Read authorized workspace files |
| write_file | Create or modify authorized workspace files |
| run_python | Execute Python software within the restricted sandbox |
| run_tests | Execute developer-generated unit tests |

Independent acceptance evaluation is controlled by trusted host infrastructure rather than exposed as an unrestricted developer tool.

### 8. Autonomous Development Orchestration

A deterministic development controller manages the complete development lifecycle.

Capabilities include:

- Bounded development attempts.
- Independent acceptance evaluation.
- Acceptance-driven repair objectives.
- Cumulative API request accounting.
- Estimated expenditure thresholds.
- Cumulative sandbox execution limits.
- Development duration thresholds.
- Repeated-state detection.
- Workspace integrity verification.
- Structured development histories.
- Deterministic termination policies.

Possible development outcomes include:

- Successful development.
- Maximum development attempts reached.
- Resource budget exhausted.
- Development stalled.
- Agent execution error.
- Infrastructure error.

Task completion is determined by independent acceptance results rather than the developer agent's self-reported success.

### 9. Reproducible Experimental Benchmarking

The benchmarking infrastructure evaluates autonomous software development across repeated programming tasks and alternative development configurations.

Capabilities include:

- Validated benchmark task definitions.
- Nonoverlapping development and held-out acceptance inputs.
- Reproducible randomized trial scheduling.
- Isolated per-trial workspaces and development infrastructure.
- Controlled configuration comparisons.
- Separate post-development evaluation budgets.
- Independent held-out acceptance evaluation.
- Experiment-wide estimated expenditure thresholds.
- Structured trial histories.
- Aggregate statistical analysis.
- JSON and CSV report generation.
- Experimental configuration and repository revision tracking.


### 10. Structured Code Review Infrastructure

The framework provides validated communication contracts
for future independent code review and developer–reviewer
collaboration.

Implemented functionality includes:

- Structured review decisions and severity levels.
- Categorized, actionable review findings.
- Blocking and advisory defect classification.
- Semantic consistency validation.
- Revision-specific review records using SHA-256
  workspace digests.
- JSON serialization and schema generation.
- Deterministic validation tests.

Review approval remains separate from trusted independent
acceptance evaluation.

The independent reviewer agent and collaborative revision
controller are currently under development.

Recorded metrics include correctness, evaluation coverage, recovery effectiveness, latency, token consumption, API expenditure, sandbox executions, and termination reasons.


### 11. Independent Code Reviewer Agent

The code reviewer provides independent reasoning-based
assessment of software implementations.

Implemented capabilities include:

- Specialized code review instructions and responsibilities.
- Structured LLM response generation.
- Local structural and semantic response validation.
- Identification of blocking defects and advisory findings.
- Explicit incomplete review decisions.
- Deterministic handling of missing implementation evidence.
- Safe rejection of malformed review outputs.
- Agent-specific token usage and API expenditure tracking.
- Compatibility with shared resource budgets.

The reviewer currently evaluates implementation evidence
provided by the host program and operates without
filesystem or execution permissions.

Review approval does not replace independent acceptance
evaluation.

The independent code reviewer can autonomously inspect
software implementations within an assigned workspace.

Implemented capabilities include:

- Autonomous file and directory discovery.
- Restricted source code retrieval.
- Developer-generated test inspection.
- Agent-specific tool allowlists.
- Read-only reviewer permissions.
- Invocation-specific tool execution histories.
- Deterministic minimum inspection requirements
  for review approval.
- Bounded multi-turn reviewer execution.
- Shared resource accounting.

The reviewer cannot modify implementation files,
execute generated software, or access trusted acceptance
data stored outside its assigned workspace.

Both standalone evidence-based review and autonomous
workspace-based review are supported.

### Reviewer Authorization

The code reviewer operates under a least-privilege
authorization policy.

| Tool | Backend Developer | Code Reviewer |
|---|---|---|
| list_files | Allowed | Allowed |
| read_file | Allowed | Allowed |
| write_file | Allowed | Denied |
| run_python | Allowed | Denied |
| run_tests | Allowed | Denied |

Reviewer tool access is enforced by the host-controlled
tool registry and agent configuration.

Existing filesystem restrictions prevent unauthorized
path traversal and access through prohibited filesystem
links.

Trusted acceptance suites remain outside agent workspaces.

Reviewer approval requires successful file inspection
and does not override trusted independent acceptance
evaluation.

## Repository Structure

```text
autonomous-software-team/
│
├── agents/
│   ├── agent.py
│   ├── agent_config.py
│   ├── agent_profiles.py
│   ├── agent_runner.py
│   ├── backend_developer.py
|   └── code_reviewer.py  
│
├── core/
│   ├── conversation_state.py
│   ├── schemas.py
│   ├── storage.py
│   ├── ticket_manager.py
|   ├── review_schemas.py
│   └── usage_tracker.py
|     
│
├── tools/
│   ├── tool_registry.py
│   ├── ticket_tools.py
│   ├── filesystem_tools.py
│   ├── execution_tools.py
│   └── testing_tools.py
│
├── sandbox/
│   ├── workspace_manager.py
│   └── docker_executor.py
│
├── evaluation/
│   ├── test_executor.py
│   └── acceptance_evaluator.py
│
├── orchestration/
│   ├── budget.py
│   ├── development_models.py
|   ├── review_models.py
│   └── development_controller.py
│
├── benchmarks/
│   ├── models.py
│   ├── task_catalog.py
│   ├── runner.py
│   ├── statistics.py
│   └── run_benchmark.py
│
├── acceptance_suites/
│   └── prime_checker.json
│
├── demos/
│   ├── workspace_demo.py
│   ├── execution_demo.py
│   ├── testing_demo.py
|   ├── code_reviewer_demo.py
|   ├── workspace_reviewer_demo.py
│   ├── backend_developer_demo.py
│   └── autonomous_development_demo.py
│
├── docker/
│   └── Dockerfile
│
├── tests/
│
├── development_log/
│
├── workspaces/
│
├── .github/
│   └── workflows/
│       └── tests.yml
│
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

### Package Responsibilities

| Package | Responsibility |
|---|---|
| agents/ | Agent roles and shared inference infrastructure |
| core/ | State management, schemas, persistence, and resource accounting |
| tools/ | Tool definitions, authorization, and execution |
| sandbox/ | Controlled filesystem access and restricted software execution |
| evaluation/ | Automated testing and independent acceptance evaluation |
| orchestration/ | Development lifecycle management and resource budgets |
| benchmarks/ | Experimental scheduling, evaluation, and statistical analysis |
| demos/ | Standalone infrastructure and agent demonstrations |
| tests/ | Automated unit and integration tests |
| development_log/ | Engineering decisions, milestones, and experimental results |

Package initialization files are omitted from the directory tree for readability.

## Technologies

| Technology | Purpose |
|---|---|
| Python | Primary implementation language |
| OpenAI Responses API | LLM inference and function calling |
| Pydantic | Structured data and schema validation |
| Docker | Restricted software execution |
| unittest | Automated software testing |
| python-dotenv | Environment variable configuration |
| JSON | Structured persistence and experimental reports |
| CSV | Experimental data export |
| Git | Version control |
| GitHub Actions | Continuous integration |

The project intentionally avoids external multi-agent orchestration frameworks to retain direct control over agent behavior, permissions, resource allocation, and experimental architecture.

## Installation and Setup

### Prerequisites

- Python 3.12 or later.
- Git.
- Docker Desktop or a compatible Docker environment.
- An OpenAI API key with sufficient API credits.
- Internet access for LLM inference.

### 1. Clone the Repository

```bash
git clone https://github.com/MichaelDayTemp/autonomous-software-team.git

cd autonomous-software-team
```

### 2. Create a Virtual Environment

```bash
python3 -m venv .venv

source .venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a local environment configuration:

```bash
cp .env.example .env
```

Configure the required variables:

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=your_supported_model_here
```

The configured model must be supported by the project's usage tracker.

Never commit API credentials or the local `.env` file to version control.

### 5. Build the Restricted Execution Image

Ensure Docker is running:

```bash
docker info
```

Build the execution image:

```bash
docker build -t autonomous-python-sandbox:1.0 docker/
```

Verify the image:

```bash
docker image inspect autonomous-python-sandbox:1.0
```

## Running the System

### Product Manager

Run the product management application:

```bash
python main.py
```

### Workspace Management Demonstration

```bash
python -m demos.workspace_demo
```

Demonstrates controlled file creation, reading, modification, workspace inspection, and filesystem restrictions.

### Restricted Execution Demonstration

```bash
python -m demos.execution_demo
```

Demonstrates restricted Python execution within disposable Docker containers.

### Automated Testing Demonstration

```bash
python -m demos.testing_demo
```

Demonstrates automated unit testing and independent acceptance evaluation.

### Backend Developer Demonstration

```bash
python -m demos.backend_developer_demo
```

Demonstrates autonomous implementation and testing of a Python programming objective.

### Autonomous Development Demonstration

```bash
python -m demos.autonomous_development_demo
```

### Autonomous Workspace Reviewer Demonstration

```bash
python -m demos.workspace_reviewer_demo
```

Demonstrates autonomous code review through restricted
workspace inspection tools.

The demonstration evaluates defective and corrected
implementations, verifies actual source file retrieval,
records reviewer tool activity, and checks that workspace
file paths and contents remain unchanged.

Live demonstrations incur OpenAI API charges.


## Running Benchmarks

The benchmarking command-line interface supports configurable tasks, difficulty categories, experimental conditions, repetition counts, scheduling seeds, and estimated expenditure thresholds.

### Preview an Experiment

```bash
python -m benchmarks.run_benchmark --dry-run
```

Dry-run mode displays the planned experimental schedule without executing model requests or Docker workloads.

### Run a Single Programming Task

```bash
python -m benchmarks.run_benchmark \
    --task prime_checker \
    --condition single_attempt \
    --repetitions 1
```

### Compare Both Development Configurations

```bash
python -m benchmarks.run_benchmark \
    --task prime_checker \
    --condition both \
    --repetitions 3
```

This schedules six development trials.

### Run a Difficulty-Specific Benchmark

```bash
python -m benchmarks.run_benchmark \
    --difficulty hard \
    --repetitions 3 \
    --max-experiment-cost 1.00
```

This schedules eighteen development trials across the three hard-category programming objectives.

### Run the Complete Benchmark

```bash
python -m benchmarks.run_benchmark \
    --repetitions 3 \
    --seed 42 \
    --max-experiment-cost 2.00
```

This schedules 54 trials across nine programming tasks, two experimental configurations, and three repetitions.

### Prevent System Sleep on macOS

For long-running experiments on macOS, idle system sleep can be prevented using:

```bash
caffeinate -i python -m benchmarks.run_benchmark \
    --repetitions 3 \
    --seed 42 \
    --max-experiment-cost 2.00
```

This is recommended when conducting extended benchmark experiments on a laptop.

### Command-Line Arguments

| Argument | Purpose |
|---|---|
| --task | Select a specific programming task |
| --difficulty | Select easy, medium, or hard tasks |
| --condition | Select single_attempt, autonomous_repair, or both |
| --repetitions | Number of trials per task and configuration |
| --seed | Randomized trial scheduling seed |
| --max-experiment-cost | Estimated experiment expenditure threshold |
| --dry-run | Preview the experiment without executing it |

### Benchmark Artifacts

Generated experiment artifacts are retained under:

```text
workspaces/benchmarks/
```

Example experiment structure:

```text
experiment_<id>/
│
├── manifest.json
├── summary.json
├── trials.csv
│
├── prime_checker__single_attempt__r001/
│   ├── trial_result.json
│   └── source/
│       ├── solution.py
│       └── tests/
│
├── prime_checker__autonomous_repair__r001/
│   ├── trial_result.json
│   └── source/
│
└── ...
```

| Artifact | Purpose |
|---|---|
| manifest.json | Experimental configuration, fixtures, and planned schedule |
| summary.json | Aggregate experimental statistics |
| trials.csv | Tabular experimental measurements |
| trial_result.json | Individual development and evaluation history |
| source/ | Generated implementations and developer tests |

Completed trial reports remain available when an experiment terminates prematurely.

Automatic resumption of interrupted experiments is not currently implemented.

## Testing

The project includes deterministic unit tests, mocked agent execution tests, real Docker integration tests, and full-stack autonomous development and benchmarking integration tests.

All automated regression and Docker-enabled integration tests pass.

### Standard Regression Suite

```bash
python -m unittest discover -s tests -v
```

### Complete Docker-Enabled Regression Suite

```bash
RUN_DOCKER_TESTS=1 \
python -m unittest discover -s tests -v
```

### Docker Integration Tests

```bash
RUN_DOCKER_TESTS=1 \
python -m unittest discover \
    -s tests \
    -p "test_*integration.py" \
    -v
```

### Benchmark-Specific Tests

```bash
RUN_DOCKER_TESTS=1 \
python -m unittest discover \
    -s tests \
    -p "test_benchmark*.py" \
    -v
```

The benchmarking milestone introduces 45 additional automated test methods.

| Benchmark Test Category | Test Methods |
|---|---:|
| Task catalog and scheduling | 16 |
| Statistical analysis | 14 |
| Benchmark runner | 12 |
| Full-stack Docker integration | 3 |
| Total | 45 |

Full-stack integration tests verify successful autonomous development, independent acceptance-driven repair, held-out evaluation, and detection of implementations that satisfy development acceptance without generalizing.

Automated regression tests use mocked LLM responses and do not require live OpenAI API requests.

Live experimental evaluation is performed separately through the benchmarking command-line interface.

### Continuous Integration

GitHub Actions provides automated regression testing for repository changes.

The continuous integration workflow verifies deterministic application behavior and Docker-enabled execution infrastructure.

## Security and Resource Management

The system follows a defense-in-depth approach to autonomous software execution.

### Tool Authorization

Agent permissions are enforced through:

- Agent-specific tool allowlists.
- Validated tool arguments.
- Request-level write authorization.
- Deterministic host-side permission checks.
- Restricted access to trusted evaluation infrastructure.

Model instructions supplement these restrictions but are not treated as the primary security mechanism.

### Execution Isolation

Generated software is executed exclusively through the restricted Docker execution environment.

Agent-generated source code, tool outputs, and test reports are treated as untrusted.

Trusted acceptance fixtures and experimental reports remain outside the developer's assigned workspace.

### Resource Management

The system provides bounded resource accounting across multiple execution levels:

```text
Individual Model Request
        ↓
Agent Execution Loop
        ↓
Development Task Budget
        ↓
Experiment Expenditure Threshold
```

Resource controls include:

- Maximum agent execution steps.
- Maximum development attempts.
- Cumulative API request limits.
- Estimated API expenditure thresholds.
- Cumulative sandbox execution limits.
- Development duration thresholds.
- Individual container execution restrictions.
- Bounded filesystem and execution output.

Estimated expenditure and duration thresholds are enforced at operation boundaries and do not constitute strict provider-level billing or wall-clock guarantees.

### Failure Handling

Infrastructure uncertainty is treated differently from ordinary implementation failure.

Incorrect implementations may initiate bounded repair attempts.

Infrastructure failures, including unconfirmed Docker container cleanup, terminate affected operations rather than allowing execution to continue under uncertain conditions.

The current system does not implement additional budget-aware API retries, Docker cleanup retry recovery, or automatic benchmark resumption.

## Development Roadmap

### Phase 1 — Multi-Agent Software Development Team

#### Step 1 — LLM and Agent Fundamentals

- [x] 1.1 — LLM API setup and authentication
- [x] 1.2 — System instructions and inference
- [x] 1.3 — Token usage and API cost accounting
- [x] 1.4 — Structured outputs and schema validation
- [x] 1.5 — Conversation state and memory management
- [x] 1.6 — Tool calling and external function execution

#### Step 2 — Single Autonomous Coding Agent

- [x] 2.1 — Shared agent infrastructure
- [x] 2.2 — Filesystem tools and workspace isolation
- [x] 2.3 — Restricted Docker code execution
- [x] 2.4 — Automated testing and independent acceptance
- [x] 2.5 — Backend developer agent
- [x] 2.6 — Autonomous coding and error recovery
- [x] 2.7 — Single-agent integration testing and evaluation

#### Step 3 — Multi-Agent Feedback Loop

- [x] 3.1 — Structured code review schemas and contracts
- [x] 3.2 — Independent code reviewer agent
- [x] 3.3 — Read-only reviewer tools and permissions
- [ ] 3.4 — Developer–reviewer communication
- [ ] 3.5 — Collaborative revision controller
- [ ] 3.6 — Multi-agent testing and failure recovery
- [ ] 3.7 — Comparative multi-agent benchmarking

#### Upcoming Milestones

- [ ] Architect agent
- [ ] QA tester agent
- [ ] Code reviewer agent
- [ ] Optional frontend developer agent
- [ ] Agent communication protocols
- [ ] Task dependency management
- [ ] Shared artifact management
- [ ] Multi-agent orchestration
- [ ] End-to-end autonomous application development
- [ ] Multi-agent system evaluation

### Future Research Directions

Following the development of a functional multi-agent software engineering system, the project will investigate alternative AI-native organizational structures.

Potential research directions include:

- Single-agent versus multi-agent development.
- Hierarchical versus decentralized coordination.
- Agent specialization versus generalist development.
- Organizational communication overhead.
- Task allocation and dependency management.
- Resource efficiency under constrained computational budgets.
- Parallel and distributed agent execution.
- Organizational structure and software correctness.
- The relationship between team complexity and task complexity.

Experimental comparisons will evaluate correctness, cost, latency, coordination overhead, recovery effectiveness, and reliability across increasingly demanding software engineering objectives.

### Future Infrastructure Improvements

- [ ] Budget-aware API retry mechanisms
- [ ] Bounded Docker cleanup recovery
- [ ] Resumable benchmark experiments
- [ ] Separate retry and infrastructure latency metrics
- [ ] Concurrent benchmark execution
- [ ] Application-level programming benchmarks
- [ ] Property-based acceptance evaluation
- [ ] Larger and private held-out acceptance suites

## Current Limitations

- Full multi-agent collaboration has not yet been implemented.
- The current developer primarily targets Python standard-library programming objectives.
- The initial benchmark consists of nine relatively small function-level tasks.
- Benchmark success does not establish general software engineering competence.
- Difficulty categories have not been empirically calibrated.
- Exact-output acceptance evaluation does not verify every nonfunctional requirement.
- Held-out fixtures are excluded from developer runtime feedback but are not guaranteed confidential or free from training-data contamination.
- Repeated trials of the same programming objective are not necessarily statistically independent.
- No outer-loop repair attempts were required in the completed benchmark, preventing direct measurement of live repair effectiveness.
- Model responses and external service latency remain nondeterministic.
- API rate-limit errors and timeouts may terminate development experiments.
- Docker cleanup verification failures require infrastructure inspection.
- Interrupted benchmark experiments cannot yet resume automatically.
- Benchmark execution is sequential.
- Estimated API expenditure is based on recorded token usage rather than independently reconciled provider billing.
- Resource thresholds are not strict billing or wall-clock guarantees.
- Workspace restrictions assume a controlled host environment.
- Docker isolation is intended for controlled educational workloads and is not a production-grade hostile-code execution sandbox.
- The reviewer performs read-only static inspection
  and cannot independently execute tests.
- Minimum inspection requirements do not guarantee
  comprehensive review coverage.
- Revision-specific review integrity is not yet enforced
  through collaborative orchestration.
- Developer–reviewer communication and revision
  workflows are not yet automated.
- Independent code review has not yet been comparatively
  benchmarked against single-agent development.

## Development Logs

Development progress, engineering decisions, implementation trade-offs, testing results, and experimental observations are documented in the development_log directory.

Each development milestone records:

- Objectives and learning goals.
- Implemented infrastructure.
- Architectural decisions.
- Automated testing results.
- Experimental measurements.
- Observed failures and limitations.
- Subsequent development priorities.

The most recent completed milestone is:

[Phase 1 — Step 3.3: Read-Only Reviewer Tools and Permissions](development_log/Session13.md)

## Project Philosophy

The project prioritizes:

- Understanding fundamental agent infrastructure before introducing abstraction frameworks.
- Deterministic engineering controls over prompt-only enforcement.
- Explicit separation between agent behavior and trusted orchestration.
- Independent software correctness evaluation.
- Controlled resource consumption.
- Reproducible experimental procedures.
- Incremental development with automated regression testing.
- Transparent documentation of failures and limitations.
- Quantitative evaluation before architectural conclusions.

The ultimate goal is not simply to construct a team of AI agents, but to establish an experimental platform for understanding how autonomous software engineering organizations should be designed.

## Author

Michael Day

Carnegie Mellon University — School of Computer Science

[GitHub](https://github.com/MichaelDayTemp)

---

**Current milestone:** Phase 1, Step 3 In Progress (3.1 completed)

**Single-agent benchmark:** 54/54 successful trials · 324/324 held-out acceptance cases · $0.071118 estimated API expenditure

**Next milestone:** Specialized agents and multi-agent collaboration