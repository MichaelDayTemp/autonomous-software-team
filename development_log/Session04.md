## Step 2.1 — Refactor Shared Agent Infrastructure
2026-12-29

### Objective

Prepare the existing product manager infrastructure for the implementation of additional specialized agents by separating agent configuration, execution logic, and domain-specific tools.

### Implementation

- Extracted generic tool registration, validation, authorization, and dispatch into a reusable ToolRegistry.
- Refactored ticket-specific tools into TicketToolRegistry.
- Introduced immutable AgentConfig objects.
- Implemented a reusable Agent abstraction.
- Introduced agent-specific tool allowlists.
- Combined role-level and execution-level write authorization.
- Migrated the existing product manager ticket workflow to the new architecture.
- Preserved the existing bounded execution loop and token accounting infrastructure.

### Engineering Decisions

The raw OpenAI Responses API and existing AgentRunner were retained to preserve control over agent execution and avoid replacing tested infrastructure prematurely.

Composition and configuration were preferred over creating separate execution-engine subclasses for each specialized agent.

The existing ticket registry interface was retained through a backward-compatibility alias.

### Testing

- Baseline automated tests: [actual result]
- New automated tests: [actual result out of 11]
- Total passing tests: [actual result]
- Manual regression tests: [actual result]
- Additional API expenditure: [actual result, if measured]

### Limitations

The system currently supports generic tool registration and agent-specific tool restrictions, but does not yet provide filesystem isolation or safe execution of generated code.

Only the product manager has been integrated as an operational specialized agent.

### Next Steps

Implement controlled filesystem tools and isolated workspaces for the future backend developer agent in Step 2.2.