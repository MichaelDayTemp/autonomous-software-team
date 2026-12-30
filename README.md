# Autonomous Software Team

[![Python Tests](https://github.com/MichaelDayTemp/autonomous-software-team/actions/workflows/tests.yml/badge.svg)](https://github.com/MichaelDayTemp/autonomous-software-team/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.14-blue)
![Docker](https://img.shields.io/badge/Docker-Python%203.12-2496ED)
![License](https://img.shields.io/badge/License-MIT-green)

An experimental AI software engineering framework designed to coordinate specialized LLM-powered agents that transform natural language requirements into implemented, tested, reviewed, and eventually deployed software.

The project emphasizes modular architecture, deterministic tool execution, controlled agent permissions, isolated code execution, independent correctness evaluation, and measurable engineering outcomes.

## Overview

The long-term objective is to build an autonomous software engineering team composed of six specialized agents:

| Agent | Responsibility | Status |
|---|---|---|
| Product Manager | Requirements analysis, task decomposition, ticket generation and management | Operational |
| Architect | System architecture, API design, and technical specifications | Planned |
| Backend Developer | Backend implementation, unit testing, and debugging | Operational |
| Frontend Developer | User interface implementation | Planned (optional initially) |
| QA Tester | Independent test generation, execution, and defect identification | Planned |
| Code Reviewer | Code quality, correctness, and implementation review | Planned |

The current system includes a stateful product manager and reusable infrastructure for filesystem manipulation, restricted Python execution, automated testing, and independent acceptance evaluation. These development tools have been implemented as infrastructure but are not yet integrated into an operational backend developer agent.

## Development Status

**Phase 1 — Multi-Agent Software Development Team**  
**Current milestone: Step 2 — Single Autonomous Coding Agent**

| Step | Milestone | Status |
|---|---|---|
| 1.1 | LLM API setup and authentication | Implemented |
| 1.2 | System instructions and inference | Implemented |
| 1.3 | Token and API cost accounting | Implemented |
| 1.4 | Structured outputs and Pydantic validation | Implemented |
| 1.5 | Conversation state and memory management | Implemented |
| 1.6 | Tool calling and external function execution | Implemented |
| 2.1 | Shared agent infrastructure | Implemented |
| 2.2 | Filesystem tools and workspace isolation | Implemented |
| 2.3 | Restricted Docker execution | Implemented |
| 2.4 | Automated testing and independent acceptance evaluation | Implemencted |
| Refactor | Domain-specific Python packages | Implemented |
| 2.5 | Backend developer agent | Implemented |
| 2.6 | Autonomous coding and error recovery | Implemented |
| 2.7 | Single-agent benchmarking and evaluation | Next |
| Future | Multi-agent orchestration and deployment | Planned |

Multi-agent collaboration, autonomous end-to-end implementation, external Jira integration, and automated deployment are not yet implemented.

## Current Capabilities

### Requirements and Project State

- OpenAI Responses API integration with specialized product manager instructions.
- Structured requirements generation and validation using Pydantic.
- Functional requirements with unique identifiers, priorities, and acceptance criteria.
- Iterative requirements refinement, versioned snapshots, and non-destructive rollback.
- JSON-based project state persistence and requirement change detection.
- Local ticket creation, retrieval, assignment, and status management.
- Duplicate ticket prevention and requirement-to-ticket traceability.
- Identification of tickets affected by changes in requirements.

### Shared Agent Infrastructure

- Configurable agents with immutable role definitions, instructions, and execution limits.
- Reusable, bounded LLM tool-calling loop using the raw OpenAI Responses API.
- Generic tool registration, schema validation, dispatch, and structured results.
- Agent-specific tool allowlists and role-level and run-level write authorization.
- Session-level and per-agent token accounting with model-specific estimated API costs.
- Composable ticket, filesystem, execution, and testing tool registries.

### Workspace Management

- Task-specific workspaces with controlled file creation, reading, listing, and replacement.
- Relative path validation, containment checks, and rejection of symbolic links, hard links, and special filesystem objects.
- Configurable limits on file size, total workspace size, entry count, path length, and nesting depth.
- UTF-8 text support, logical storage accounting, and temporary-file-based atomic replacement.
- Validated workspace snapshots for isolated execution.

### Restricted Python Execution

- Disposable Docker containers using a dedicated non-root Python image.
- Read-only execution snapshots rather than writable mounts of live workspaces.
- Read-only root filesystem, disabled external networking, dropped Linux capabilities, and no-new-privileges policy.
- Configurable CPU, memory, process, temporary storage, runtime, and captured-output limits.
- Structured execution results containing exit status, stdout, stderr, and elapsed duration.
- Explicit container cleanup and fail-closed behavior when cleanup cannot be confirmed.

### Automated Testing and Independent Evaluation

- Sandboxed `unittest` discovery and execution using temporary application-generated harnesses.
- Structured test counts and diagnostics for assertion failures, exceptions, skipped tests, and discovery errors.
- Rejection of empty test suites, malformed reports, and contradictory exit statuses.
- Independent function-level acceptance suites with JSON-compatible inputs and expected outputs.
- Host-side comparison of actual and expected results, with acceptance fixtures kept outside agent workspaces.
- Consistent source snapshots and separate containers across acceptance cases.
- Deterministic unit tests, mocked external dependencies, and real Docker integration tests.

### Backend Developer Agent

The system supports a specialized backend developer
agent capable of interpreting natural-language
programming objectives and interacting with an
isolated Python development environment.

- Role-specific developer instructions.
- Least-privilege tool authorization.
- Integrated filesystem, execution, and testing tools.
- Bounded multi-step agent execution.
- Automated source code and unit test generation.
- Sandboxed program and test execution.
- Independent host-controlled acceptance evaluation.
- Agent-specific token and cost accounting.
- Mock-based integration and authorization tests.

### Autonomous Development and Error Recovery

The system includes a deterministic development
controller that manages a specialized backend developer
agent through bounded implementation, independent
evaluation, and repair attempts.

Capabilities include:

- Independent acceptance-based task completion.
- Bounded autonomous implementation and repair.
- Cumulative API request and sandbox execution limits.
- Estimated expenditure and elapsed-time thresholds.
- Shared execution infrastructure and fail-closed
  infrastructure failure handling.
- Deterministic workspace fingerprinting.
- Repeated unsuccessful workspace detection.
- Structured development history and termination reasons.
- Persistent JSON task reports and performance metrics.

Cost and duration thresholds are checked between
operations and do not represent strict billing or
wall-clock guarantees.

## Architecture

```mermaid
flowchart TD
    U[User objective] --> CLI[Terminal interface]
    CLI --> PM[Product manager]
    PM --> API[OpenAI Responses API]
    PM --> STATE[Versioned project state]
    CLI --> AG[Configured agent]
    AG --> AR[Shared agent runner]
    AR <--> API
    API --> USAGE[Usage tracker]
    AR <--> REG[Scoped tool registry]
    REG --> TICKET[Ticket tools]
    TICKET --> TM[Ticket manager]
    STATE --> TICKET
    REG -. Future developer integration .-> FS[Filesystem tools]
    REG -. Future developer integration .-> EX[Execution tools]
    REG -. Future developer integration .-> TEST[Testing tools]
    FS --> WM[Workspace manager]
    EX --> DX[Docker executor]
    TEST --> TE[Test executor]
    TE --> DX
    WM --> SNAP[Validated execution snapshot]
    SNAP --> DX
    DX --> BOX[Disposable restricted container]
    AE[Trusted acceptance evaluator] --> DX
    FIX[Independent acceptance fixtures] --> AE
    DX --> AE
```

Solid lines represent implemented component relationships; dotted lines represent planned integration of the coding tools into a specialized developer agent. The filesystem, execution, and testing subsystems can already be exercised independently through deterministic demonstrations.

### Execution and Evaluation Model

The LLM proposes actions. Trusted Python components validate arguments, enforce permissions, manage resources, and execute authorized operations. Generated programs run inside disposable containers rather than directly on the host.

The system distinguishes three separate outcomes:

| Outcome | Meaning |
|---|---|
| Tool success | A registered operation was performed successfully |
| Execution success | A program completed with exit code zero |
| Evaluation success | The implementation satisfied the selected independent acceptance cases |

Developer-generated tests provide diagnostic feedback. Independent acceptance evaluation provides an additional correctness signal and remains under trusted application control.

## Project Structure

```text
autonomous-software-team/
├── main.py
├── agents/
│   ├── __init__.py
│   ├── agent.py
│   ├── agent_config.py
│   ├── agent_profiles.py
│   └── agent_runner.py
├── core/
│   ├── __init__.py
│   ├── schemas.py
│   ├── conversation_state.py
│   ├── storage.py
│   ├── ticket_manager.py
│   └── usage_tracker.py
├── tools/
│   ├── __init__.py
│   ├── tool_registry.py
│   ├── ticket_tools.py
│   ├── filesystem_tools.py
│   ├── execution_tools.py
│   └── testing_tools.py
├── sandbox/
│   ├── __init__.py
│   ├── workspace_manager.py
│   └── docker_executor.py
├── evaluation/
│   ├── __init__.py
│   ├── test_executor.py
│   └── acceptance_evaluator.py
├── demos/
│   ├── __init__.py
│   ├── workspace_demo.py
│   ├── execution_demo.py
│   └── testing_demo.py
├── acceptance_suites/
│   └── calculator.json
├── docker/
│   └── Dockerfile
├── tests/
├── development_log/
├── workspaces/                 # Generated locally; ignored by Git
├── .github/workflows/tests.yml
├── .env.example
├── .gitignore
├── requirements.txt
├── LICENSE
└── README.md
```

| Package | Responsibility |
|---|---|
| `agents` | Agent configuration, role profiles, and LLM execution |
| `core` | Data contracts, project state, tickets, storage, and usage accounting |
| `tools` | Tool schemas, registration, dispatch, and authorization |
| `sandbox` | Workspace management and restricted Docker execution |
| `evaluation` | Automated testing and independent acceptance evaluation |
| `demos` | Deterministic demonstrations of individual subsystems |
| `tests` | Regression, security, unit, and integration tests |

## Installation

### Prerequisites

- Python 3.14 (host framework and CI environment)
- Git
- Docker Desktop on macOS or a compatible local Docker Engine on Linux
- An OpenAI API key and supported model for live product manager interactions

The Docker execution image uses Python 3.12. Generated applications should be compatible with this version. The subprocess capture implementation targets POSIX environments (macOS and Linux).

### Python Environment

```bash
git clone https://github.com/MichaelDayTemp/autonomous-software-team.git
cd autonomous-software-team

python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### API Configuration

```bash
cp .env.example .env
```

Configure `.env` using a model supported by your account and by the project's usage tracker:

```dotenv
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=your_supported_model
```

Never commit API keys or other credentials. Live API access is required only for LLM-powered interactions, not for deterministic demonstrations or automated tests.

### Docker Setup

Start Docker Desktop or your local Docker Engine, then build the sandbox image from the repository root:

```bash
docker info
docker build -t autonomous-python-sandbox:1.0 docker/
```

The execution engine expects the image to be available locally and does not automatically pull images during generated-code execution.

## Usage

Run all commands from the repository root with the virtual environment activated.

### Backend Developer Demonstration

Start Docker and build the sandbox image if necessary.

```bash
docker build -t autonomous-python-sandbox:1.0 docker/
```

Run the backend developer demonstration:

```bash
python -m demos.backend_developer_demo
```

The demonstration assigns a Python programming
objective to the backend developer and independently
evaluates the generated implementation.

Generated workspaces are retained locally for
inspection. This demonstration incurs API costs.

Automatic acceptance-driven repair is not yet
implemented.


### Autonomous Development Demonstration

Ensure Docker Desktop is running and the sandbox image
has been built.

```bash
docker build -t autonomous-python-sandbox:1.0 docker/
```

Execute the autonomous development demonstration:

```bash
python -m demos.autonomous_development_demo
```

The controller assigns a programming objective to the
backend developer, independently evaluates the generated
implementation, and initiates repair attempts when
necessary.

Development terminates when acceptance passes or a
defined resource or failure condition is reached.

Generated source files and structured development
reports are retained under workspaces/.

The demonstration incurs API costs.

### Product Manager

```bash
python main.py
```

Example interaction (illustrative):

```text
Describe or modify your application:
Create a homework tracker for college students.

Requirements version: 1

Describe or modify your application:
Add assignment deadlines and reminder functionality.

Requirements version: 2
```

The product manager generates structured requirements, maintains revision history, and records estimated API expenditure.

### Terminal Commands

| Command | Description |
|---|---|
| `show` | Display the current requirements |
| `history` | Display requirements revision history |
| `rollback VERSION` | Restore an earlier revision as a new version |
| `save` | Save project state |
| `load` | Restore saved project state |
| `reset` | Clear current in-memory project state |
| `tickets` | Display local development tickets |
| `task OBJECTIVE` | Run a tool-enabled product manager objective |
| `exit` | Terminate the application |

Example ticket objective:

```text
task Create a development ticket for FR-001.
```

Use an existing functional requirement identifier and approve state-changing operations when prompted. Ticket management is currently local and simulated, not connected to Jira.

### Deterministic Demonstrations

```bash
# Controlled file operations
python -m demos.workspace_demo

# Restricted Python execution (requires Docker)
python -m demos.execution_demo

# Unit testing and independent evaluation (requires Docker)
python -m demos.testing_demo
```

These demonstrations do not require LLM API calls.

The testing demonstration illustrates why developer-generated tests alone are insufficient:

| Implementation | Developer tests | Independent acceptance cases |
|---|---:|---:|
| Incorrect addition function using subtraction | 1/1 | 1/5 |
| Corrected addition function | 1/1 | 5/5 |

These are the expected outcomes of the demonstration fixtures, not benchmark results from an autonomous agent.

## Testing and Continuous Integration

The project uses Python's `unittest` framework, mocked external dependencies, temporary workspaces, fault injection, and Docker integration tests.

### Standard Test Suite

```bash
python -m unittest discover -s tests -v
```

Docker integration tests are skipped by default. No live OpenAI API calls are required.

### Docker Integration Tests

```bash
RUN_DOCKER_TESTS=1 python -m unittest discover -s tests -p 'test_*integration.py' -v
```

### Complete Regression Suite

```bash
RUN_DOCKER_TESTS=1 python -m unittest discover -s tests -v
```

### Test Inventory

| Component | Tests |
|---|---:|
| Usage accounting | 7 |
| Data schema validation | 11 |
| Conversation state | 14 |
| Ticket management | 13 |
| Ticket tool registry | 8 |
| Agent runner | 4 |
| Generic tool registry | 6 |
| Agent abstraction | 5 |
| Workspace management | 25 |
| Filesystem tools | 9 |
| Docker executor and harness regression | 17 |
| Execution tools | 5 |
| Docker execution integration | 8 |
| Structured test executor | 12 |
| Testing tools | 5 |
| Independent acceptance evaluator | 12 |
| Testing integration | 9 |
| **Total expected tests** | **170** |

The target inventory consists of 153 deterministic tests and 17 Docker integration tests. All 17 Docker integration tests passed in the latest reported local run; full regression verification is pending resolution and retesting of package-import issues.

GitHub Actions is configured to test Python application logic and Docker integration in separate jobs, including sandbox image construction and container cleanup verification. See the [Actions dashboard](https://github.com/MichaelDayTemp/autonomous-software-team/actions) for current CI results.

## Security Model and Limitations

This project uses defense in depth rather than relying on model instructions to enforce security. Its current execution environment is intended for controlled educational workloads, not arbitrary malicious-code execution in production.

| Boundary | Current safeguards |
|---|---|
| Agent authorization | Explicit tool allowlists and write approval |
| Filesystem | Validated relative paths, link rejection, workspace quotas |
| Execution | Disposable non-root containers, read-only snapshots, restricted networking and privileges |
| Resources | Per-run CPU, memory, process, runtime, temporary storage, and output limits |
| Evaluation | Host-controlled expected outputs and independent source snapshots |

Known limitations:

- Docker isolation is not equivalent to a hardened malicious-code sandbox; kernel and runtime vulnerabilities remain possible.
- Workspace validation assumes a controlled single-manager environment without hostile concurrent host filesystem modifications.
- Execution limits are per run; cumulative agent-session budgets and persistent recovery remain future work.
- Container images are version-tagged rather than pinned by digest.
- Persistent runtime-generated artifacts and arbitrary dependency installation are not supported.
- Developer test reports can be influenced by generated code running in the same interpreter and are not tamper-proof.
- Acceptance testing currently supports simple function-level tasks and strict JSON equality. Public fixtures are not secret, and finite test suites do not prove universal correctness.
- Multi-agent coordination, autonomous debugging, and production deployment are not yet implemented.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core framework and application logic |
| OpenAI Responses API | Model inference and function calling |
| Pydantic | Structured data contracts and validation |
| python-dotenv | Local environment configuration |
| pathlib / subprocess / selectors | Filesystem and process management |
| Docker | Restricted execution environments |
| unittest / unittest.mock | Deterministic tests and integration testing |
| JSON | Project persistence, tool results, and acceptance fixtures |
| Git / GitHub Actions | Version control and continuous integration |

The project currently uses custom agent execution and tool registration abstractions rather than a high-level agent SDK, providing direct control over execution behavior and an opportunity to study the underlying engineering mechanisms.

## Roadmap

### Step 2 — Single Autonomous Coding Agent

- [x] Shared agent infrastructure
- [x] Controlled filesystem tools
- [x] Restricted Docker execution
- [x] Automated testing and independent acceptance evaluation
- [ ] Specialized backend developer agent
- [ ] Iterative implementation, debugging, and failure recovery
- [ ] Cumulative execution and financial safeguards
- [ ] Reproducible single-agent benchmark

### Future Multi-Agent Development

- Specialized architect, QA, code reviewer, and optional frontend agents.
- Structured task delegation, dependency management, and inter-agent communication.
- Coordination of requirements, architecture, implementation, testing, and review artifacts.
- External project management integration and controlled deployment workflows.
- Evaluation of correctness, reliability, latency, cost, and coordination overhead.

## Research Direction

The longer-term research question motivating this project is:

> If a software engineering organization were designed from scratch with AI agents rather than human employees, would traditional human organizational structures still be optimal?

The initial engineering milestone establishes a working single-agent baseline. Subsequent experiments may compare alternative organizational structures, communication protocols, role specialization, and orchestration strategies using consistent acceptance suites and resource accounting.

No comparative research findings or autonomous-agent benchmark results are claimed at this stage.

## Development Documentation

Engineering decisions, implementation progress, testing results, and known limitations are recorded in the [development log](development_log/). GitHub issues and milestones track planned work, and changes are developed through feature branches and pull requests.

## Author

Michael Day — Carnegie Mellon University, School of Computer Science.

Independent software engineering and agentic AI project.

## License

This project is licensed under the [MIT License](LICENSE).
