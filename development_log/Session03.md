## Entry 006 — Controlled Tool Calling and Agent Execution

**Development stage:** Step 1.6 — Tool Calling and External Function Execution

### Objective

Extend the product manager from an LLM-powered requirements generation component into a tool-enabled agent capable of performing controlled external actions.

### Implementation

- Introduced a structured Ticket data model.
- Implemented a simulated ticket-management system in `ticket_manager.py`.
- Implemented Pydantic tool argument schemas and a reusable registry in `tools.py`.
- Implemented bounded multi-step execution in `agents.agent_runner.py`.
- Integrated model-generated function calls and structured tool results.
- Introduced explicit authorization for write operations.
- Implemented duplicate ticket prevention and status updates.
- Established traceability between functional requirements and development tickets.
- Implemented requirement-to-ticket change impact detection.
- Preserved existing session-level and per-agent resource accounting.

### Engineering Decisions

Separated deterministic business logic from probabilistic model-based decision-making.

Adopted an explicit tool registry rather than allowing arbitrary function execution. Tool arguments are validated before execution, and application-specific constraints are enforced independently of model instructions.

Used local structured application state for project memory and API response chaining for short-lived tool execution workflows.

Introduced bounded execution to prevent uncontrolled tool loops and excessive resource consumption.

Generated ticket identifiers programmatically to provide deterministic identifier management.

Used dependency injection to allow agent execution to be tested with simulated API responses.

### Tool-Calling Evaluation

| Experiment | Result | Observations |
|---|---|---|
| Basic ticket creation | TBD | |
| Multi-step ticket assignment | TBD | |
| Read-only tool access | TBD | |
| Invalid requirement reference | TBD | |
| Duplicate prevention | TBD | |
| Unauthorized write | TBD | |
| Invalid agent assignment | TBD | |
| Execution limit enforcement | TBD | |

### Testing

- Existing unit tests: 32
- New ticket management tests: 13
- New tool registry tests: 8
- New agent runner tests: 4
- Total tests passed: 32

Introduced mock-based testing to validate agent execution without live API requests.

### Implementation Challenges

Initial unit testing produced 17 errors across the ticket manager and tool registry components, while the remaining 40 tests passed.

The errors originated from two issues:

- Incorrect placement of duplicate ticket validation, causing newly created tickets to be identified as duplicates of themselves.
- Incorrect method placement within the ToolRegistry class, preventing access to the execute method.

The duplicate detection logic was moved before ticket creation, and the registry's method structure was corrected.

This debugging process also demonstrated a limitation of mock-based testing: the agent runner tests passed despite failures in the actual tool registry because they used simulated dependencies.

Final test result: [Insert actual result after rerunning tests.]

### Current Limitations

- Ticket management remains local and simulated.
- Ticket assignments do not yet initiate independent agent execution.
- Tool workflows do not automatically undo previously completed actions after failures.
- Duplicate prevention currently relies on requirement IDs and normalized titles.
- Tool execution does not yet enforce a comprehensive financial budget.
- Persistent ticket storage and concurrent execution remain future extensions.

### Next Steps

Begin implementing additional specialized software engineering agents and define their responsibilities, data contracts, tools, and interaction workflows.
