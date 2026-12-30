![Python Tests](https://github.com/MichaelDayTemp/autonomous-software-team/actions/workflows/tests.yml/badge.svg)
# Autonomous Software Team

An experimental multi-agent software engineering system designed to coordinate specialized LLM-powered agents in the development, testing, and review of software applications from natural language requirements.

## Overview

The project investigates how specialized AI agents can collaborate to perform responsibilities traditionally distributed across human software engineering teams.

The intended system consists of six specialized roles:

| Agent | Responsibility |
|---|---|
| Product Manager | Requirements analysis, task decomposition, and ticket generation |
| Architect | System architecture and API design |
| Backend Developer | Backend implementation |
| Frontend Developer | User interface implementation |
| QA Tester | Test generation, execution, and defect identification |
| Code Reviewer | Implementation review and quality assessment |

The long-term objective is to build an autonomous development workflow that transforms natural language application descriptions into functioning, tested software.

## Development Status

**Phase 1 — Multi-Agent Software Development Team**

Currently developing the foundational LLM infrastructure and product manager component. Multi-agent orchestration and autonomous software implementation have not yet been implemented.

| Milestone | Status |
|---|---|
| LLM API communication | Complete |
| Tool calling and execution | Complete |
| Shared agent infrastructure | Complete |
| Filesystem tools and workspace isolation | Complete |
| Safe code execution | Complete |
| Automated test execution | Complete |
| Autonomous backend developer | Planned |
| Autonomous coding and error recovery | Planned |
| Single-Agent Evaluation | Planned |

## Current Capabilities

- Programmatic communication through the OpenAI Responses API.
- Specialized product manager instructions.
- Structured software requirements generation using Pydantic.
- Nested functional requirements with identifiers, priorities, and acceptance criteria.
- Custom schema and application-level validation.
- Iterative requirements refinement.
- Versioned requirements snapshots.
- Non-destructive rollback.
- Persistent project state through JSON serialization.
- Functional requirement change detection.
- Session-level and per-agent token accounting.
- Model-specific API cost estimation.
- Automated unit testing.
- Schema-validated LLM function calling.
- Controlled tool registration and dispatch.
- Local development ticket creation, retrieval, assignment, and status management.
- Bounded multi-step agent execution.
- Explicit authorization for write operations.
- Duplicate ticket prevention.
- Requirement-to-ticket traceability and change impact detection.
- Deterministic and mock-based automated testing.

### Shared Agent Infrastructure

The system supports configurable agents built on a
reusable execution engine.

- Immutable agent configurations
- Generic tool registration and dispatch
- Agent-specific tool allowlists
- Role-level and execution-level write authorization
- Shared token and cost accounting
- Domain-independent agent execution
- Mock-based infrastructure regression testing

### Workspace Management and Filesystem Tools

The system provides controlled filesystem access for
future specialized coding agents.

- Independent task-specific workspaces
- Relative path validation and containment checks
- Symbolic link and hard-link rejection
- Controlled file reading, listing, and writing
- Configurable file size and workspace resource limits
- UTF-8 text file support
- Temporary-file-based atomic replacement
- Agent-specific filesystem tool authorization
- Automated security and reliability testing

Workspace restrictions are enforced at the application
level. Generated code execution requires additional
process-level sandboxing.


### Sandboxed Python Execution

The system supports restricted execution of
workspace Python programs using Docker.

- Dedicated non-root Python execution image
- Independent read-only workspace snapshots
- Disposable execution containers
- Disabled external networking
- Configurable CPU, memory, and process limits
- Bounded execution time and output capture
- Structured execution results
- Explicit container cleanup
- Agent-specific execution authorization
- Mock-based unit tests
- Docker integration tests

The current execution environment is intended
for controlled educational workloads and is
not a production-grade malicious-code sandbox.

### Automated Testing and Independent Evaluation

The system supports structured automated testing
of generated Python applications.

- Sandboxed unittest execution
- Trusted temporary test harnesses
- Structured test counts and failure diagnostics
- Detection of empty and incomplete test suites
- Independent acceptance test fixtures
- Host-side correctness evaluation
- Consistent source snapshots across test cases
- Agent-specific test execution authorization
- Mock-based unit tests and Docker integration tests

Developer-generated tests provide development
feedback, while independent acceptance tests
provide an additional correctness signal.

## Current Architecture

```mermaid
flowchart TD
    U[User Objective] --> CLI[Terminal Interface]

    CLI --> PM[Product Manager]
    PM --> LLM[OpenAI Responses API]
    LLM --> V[Pydantic Validation]
    V --> S[Conversation State]
    S --> P[Persistent Requirements JSON]

    CLI --> AR[Agent Runner]
    S --> AR
    AR --> LLM
    LLM --> AR

    AR --> TR[Tool Registry]
    TR --> TM[Ticket Manager]
    TM --> TR
    TR --> AR

    S --> TR

    LLM --> UT[Usage Tracker]
```


The implementation separates LLM interaction, data validation, project state, and resource accounting into independent components.

## Project Structure

```text
autonomous-software-team/
├── main.py
├── schemas.py
├── usage_tracker.py
├── conversation_state.py
├── storage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   └── devlog.md
└── tests/
    ├── test_usage_tracker.py
    ├── test_schemas.py
    └── test_conversation_state.py
```

| Module | Responsibility |
|---|---|
| main.py | Product manager logic and terminal interface |
| schemas.py | Structured data contracts and validation |
| usage_tracker.py | Resource accounting and estimated API costs |
| conversation_state.py | Project state, revision management, and change detection |
| storage.py | Serialization and storage of individual artifacts |
| tests/ | Automated unit tests |

## Installation

Clone the repository and configure the Python environment.

```bash
git clone https://github.com/MichaelDayTemp/autonomous-software-team.git
cd autonomous-software-team

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

Create a local configuration file.

```bash
cp .env.example .env
```

Configure the following environment variables in `.env`:

```dotenv
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=gpt-6-luna
```

API credentials must not be committed to version control.

## Usage

Run the application:

```bash
python main.py
```

Example interaction:

```text
Describe or modify your application:
Create a homework tracker for college students.

Requirements version: 1

Describe or modify your application:
Add Google Calendar integration.

Requirements version: 2
```

The product manager generates structured requirements, maintains project state, and reports estimated API usage.

### Available Commands

| Command | Description |
|---|---|
| show | Display current requirements |
| history | Display requirements revision history |
| rollback VERSION | Restore an earlier revision as a new version |
| save | Save project state |
| load | Restore saved project state |
| reset | Clear current in-memory project state |
| exit | Terminate the program |

## Testing

Run the automated test suite:

```bash
python -m unittest discover -s tests -v
```

Current test suite:

| Component | Tests |
|---|---:|
| Resource accounting | 7 |
| Schema validation | 11 |
| Conversation state management | 14 |
| **Total** | **32** |

The unit tests validate deterministic application logic and do not require live API requests.

### Docker Setup

Install and start Docker Desktop or a supported
local Docker Engine.

Build the execution image:

    docker build -t autonomous-python-sandbox:1.0 docker/

Run the execution demonstration:

    python execution_demo.py

Run standard automated tests:

    python -m unittest discover -s tests -v

Run all tests, including Docker integration:

    RUN_DOCKER_TESTS=1 python -m unittest discover -s tests -v

## Technology Stack

- Python
- OpenAI Responses API
- Pydantic
- Python unittest
- JSON-based persistence
- Git and GitHub

## Future Directions

- Controlled tool execution and ticket generation.
- Specialized software engineering agents.
- Task assignment and inter-agent communication.
- Dependency-aware workflow orchestration.
- Automated code generation and testing.
- Budget-aware execution.
- Evaluation of software quality, execution reliability, latency, and API expenditure.
- Comparison of alternative AI software engineering organizational structures.

## Development Documentation

See the [Development Log](docs/devlog.md) for architectural decisions, implementation challenges, technical progress, and experimental observations.
